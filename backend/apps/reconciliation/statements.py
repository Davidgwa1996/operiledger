import csv
import hashlib
import io

from cryptography.fernet import Fernet
from django.conf import settings

from apps.ledger.posting import ZERO, PostingError, fields, label, money

from .models import MoneyAccount, StatementConfirmation, StatementImport, StatementRow, VerifiedReceipt
from .services import create_receipt, date_value, lookup


def parse_rows(text, mapping, currency):
    if not isinstance(text, str) or not text or len(text.encode("utf-8")) > 131072 or "\x00" in text:
        raise PostingError("CSV must contain at most 128 KiB of UTF-8 text.")
    fields(mapping, ["date", "reference", "amount"], ["fee", "currency"])
    if not all(isinstance(col, str) and col for col in mapping.values()):
        raise PostingError("Select a CSV header for each mapped column.")
    try:
        reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff"), newline=""), strict=True)
        header = reader.fieldnames or []
        if len(header) != len(set(header)) or len(header) > 32 or not set(mapping.values()) <= set(header):
            raise PostingError("Mapped headers must exist and headers must be unique.")
        rows = []
        for ordinal, raw in enumerate(reader, 1):
            if ordinal > 500 or None in raw or any(v is None for v in raw.values()):
                raise PostingError("CSV requires at most 500 rows with consistent columns.")
            if "currency" in mapping and raw[mapping["currency"]].strip().upper() != currency:
                raise PostingError(f"Currency differs from the account on row {ordinal}.")
            amount_text = raw[mapping["amount"]].strip()
            negative = amount_text.startswith("-")
            amount = money(amount_text[1:] if negative else amount_text, "statement amount")
            fee = money(raw[mapping["fee"]].strip() or "0", "fee", True) if "fee" in mapping else ZERO
            if fee >= amount or negative and fee:
                raise PostingError(f"Invalid fee on row {ordinal}.")
            rows.append({"ordinal": ordinal, "reference": label(raw[mapping["reference"]], "reference", 100),
                         "observed_date": date_value(raw[mapping["date"]].strip()),
                         "amount": -amount if negative else amount, "fee": fee})
    except (csv.Error, UnicodeError) as exc:
        raise PostingError("Invalid CSV format.") from exc
    if not rows:
        raise PostingError("The statement has no rows.")
    return rows


def preview(context, data):
    fields(data, ["account_id", "csv", "mapping"])
    account = lookup(MoneyAccount, context["business"], data["account_id"], "account")
    parse_rows(data["csv"], data["mapping"], context["business"].currency)
    digest = hashlib.sha256(data["csv"].encode()).hexdigest()
    previous = StatementImport.objects.filter(account=account, content_digest=digest).first()
    if previous:
        if previous.mapping != data["mapping"]:
            raise PostingError("The same file has a different column mapping.", 409)
        return previous.id
    record = StatementImport.objects.create(**context, account=account, content_digest=digest,
        encrypted_csv=Fernet(settings.FIELD_ENCRYPTION_KEY).encrypt(data["csv"].encode()), mapping=data["mapping"])
    return record.id


def original_csv(batch):
    return Fernet(settings.FIELD_ENCRYPTION_KEY).decrypt(bytes(batch.encrypted_csv)).decode()


def inspect_batch(batch):
    text = original_csv(batch)
    rows = parse_rows(text, batch.mapping, batch.business.currency)
    references = [row["reference"] for row in rows]
    existing = {row.reference: (row.observed_date, row.amount, row.fee) for row in
                StatementRow.objects.filter(account=batch.account, reference__in=references)}
    receipts = {r.reference: (r.observed_date, r.gross, r.fee) for r in
                VerifiedReceipt.objects.filter(account=batch.account, reference__in=references)}
    for row in rows:
        ref = row["reference"]
        values = row["observed_date"], row["amount"], row["fee"]
        prior = existing.get(ref)
        if (prior and prior != values) or (ref in receipts and receipts[ref] != values):
            status = "conflict"
        elif prior:
            status = "duplicate"
        else:
            status = "existing_receipt" if ref in receipts else "new"
        row["status"] = status
        existing[ref] = values
    return rows


def confirm(context, data):
    fields(data, ["import_id"])
    batch = lookup(StatementImport, context["business"], data["import_id"], "import")
    existing = StatementConfirmation.objects.filter(batch=batch).first()
    if existing:
        return existing.pk
    rows = inspect_batch(batch)
    if any(row["status"] == "conflict" or row["observed_date"] > context["business_date"] for row in rows):
        raise PostingError("Review conflicts or future-dated entries before confirming.", 409)
    from apps.reports.controls import assert_open
    assert_open(context["business"], {row["observed_date"] for row in rows if row["status"] != "duplicate"})
    for row in rows:
        status = row.pop("status")
        if status == "duplicate":
            continue
        entry = StatementRow.objects.create(business=batch.business, batch=batch, account=batch.account, **row)
        if entry.amount > 0 and status == "new":
            create_receipt(context, {"account_id": str(batch.account_id), "reference": entry.reference,
                "observed_date": entry.observed_date.isoformat(), "amount": str(entry.amount), "fee": str(entry.fee)}, row=entry)
    return StatementConfirmation.objects.create(**context, batch=batch).pk
