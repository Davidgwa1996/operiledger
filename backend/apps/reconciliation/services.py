from django.db.models import F, Q, Sum
from django.utils.dateparse import parse_date

from apps.accounts.access import can
from apps.ledger.models import Account, JournalLine, ReportedPayment
from apps.ledger.posting import ZERO, PostingError, fields, identifier, label, money, post

from .models import (
    CashCount,
    MatchReversal,
    MoneyAccount,
    MoneyTransfer,
    ReceiptMatch,
    SettlementTiming,
    VerifiedReceipt,
)

METHODS = {"cash", "bank", "mobile_money", "card"}


def lookup(model, business, raw, name):
    result = model.objects.filter(pk=identifier(raw, name), business=business).first()
    if result is None:
        raise PostingError(f"{name.capitalize()} unavailable.", 404)
    return result


def date_value(raw):
    if not isinstance(raw, str) or len(raw) != 10:
        raise PostingError("Enter a valid ISO date.")
    try:
        parsed = parse_date(raw)
    except ValueError:
        parsed = None
    if parsed is None or parsed.isoformat() != raw:
        raise PostingError("Enter a valid ISO date.")
    return parsed


def balance(account):
    totals = JournalLine.objects.filter(account_id=account.ledger_account_id, journal__sealed=True).aggregate(
        debit=Sum("debit"), credit=Sum("credit"),
    )
    return (totals["debit"] or ZERO) - (totals["credit"] or ZERO)


def funding_control(context, method, selected_id=None):
    if selected_id is None:
        return method
    account = lookup(MoneyAccount, context["business"], selected_id, "money account")
    if account.method != method:
        raise PostingError("Money account and payment method differ.")
    return account.ledger_account


def account_create(context, payload):
    fields(payload, ["name", "method", "opening_balance"])
    name = label(payload["name"], "name", 100)
    method = label(payload["method"], "method", 20)
    if method not in METHODS:
        raise PostingError("Select an account method.")
    opening = money(payload["opening_balance"], "opening balance", allow_zero=True)
    business = context["business"]
    if MoneyAccount.objects.filter(business=business, name=name).exists():
        raise PostingError("Money account name already exists.", 409)
    default = not MoneyAccount.objects.filter(business=business, method=method).exists()
    account = MoneyAccount(**context, name=name, method=method, default=default, opening_balance=opening)
    code = method if default else "money_" + account.id.hex
    control, _ = Account.objects.get_or_create(
        business=business, code=code, defaults={"name": name, "category": "asset"},
    )
    account.ledger_account = control
    account.save(force_insert=True)
    if opening:
        post(context, "money_opening", account.id, [(control, opening), ("opening_equity", -opening)])
    return account.id


def create_receipt(context, payload, row=None):
    fields(payload, ["account_id", "reference", "amount", "observed_date"], ["fee"])
    account = lookup(MoneyAccount, context["business"], payload["account_id"], "account")
    reference = label(payload["reference"], "reference", 100)
    gross = money(payload["amount"], "amount")
    fee = money(payload.get("fee", "0"), "fee", allow_zero=True)
    if fee >= gross:
        raise PostingError("Receipt fee must be smaller than the gross receipt.")
    observed = date_value(payload["observed_date"])
    if observed > context["business_date"]:
        raise PostingError("Future receipts cannot be verified.")
    from apps.reports.controls import assert_open
    assert_open(context["business"], [observed])
    if VerifiedReceipt.objects.filter(account=account, reference=reference).exists():
        raise PostingError("This receipt reference was already verified for this account.", 409)
    receipt = VerifiedReceipt.objects.create(**context, account=account, reference=reference, gross=gross,
                                             fee=fee, observed_date=observed, statement_row=row)
    post(context, "verified_receipt", receipt.pk, [
        (account.ledger_account, gross - fee), ("operating_expense", fee), ("unapplied_receipts", -gross),
    ])
    return receipt.pk


def matched(target):
    return target.matches.filter(reversal__isnull=True).aggregate(amount=Sum("amount", default=ZERO))["amount"]


def reported_amount(payment):
    adjustments = payment.quantity_corrections.aggregate(v=Sum("revenue_reduction"))["v"] or ZERO
    return payment.amount - adjustments


def origin(payment):
    return payment.sale if payment.sale_id else payment.repayment


def effective_payment(payment):
    if payment.sale_id and hasattr(payment.sale, "void_record"):
        raise PostingError("A voided sale cannot be settled.", 409)
    change = getattr(payment, "tender_change", None)
    return (change.method, change.reference) if change else (payment.method, payment.reference)


def defer_settlement(context, payload):
    fields(payload, ["payment_id", "due_date", "reason"])
    payment = lookup(ReportedPayment, context["business"], payload["payment_id"], "payment")
    due_date = date_value(payload["due_date"])
    method, _ = effective_payment(payment)
    if method == "cash" or not 0 < (due_date - context["business_date"]).days <= 30:
        raise PostingError("Choose a non-cash settlement due within the next thirty days.")
    if reported_amount(payment) <= matched(payment) or SettlementTiming.objects.filter(payment=payment).exists():
        raise PostingError("Only an outstanding payment without a recorded timing difference can be deferred.", 409)
    return SettlementTiming.objects.create(**context, payment=payment, due_date=due_date,
                                          reason=label(payload["reason"], "reason", 240)).pk


def allocate(context, payload):
    fields(payload, ["payment_id", "receipt_id", "amount"])
    receipt = lookup(VerifiedReceipt, context["business"], payload["receipt_id"], "receipt")
    payment = lookup(ReportedPayment, context["business"], payload["payment_id"], "payment")
    reporter = origin(payment).actor_id
    if reporter in (context["actor"].pk, receipt.actor_id):
        raise PostingError("A separate authorised person must verify a reported payment.", 403)
    amount = money(payload["amount"], "amount")
    method, _ = effective_payment(payment)
    if receipt.account.method != method:
        raise PostingError("Receipt and payment methods must match.")
    if amount > min(receipt.gross - matched(receipt), reported_amount(payment) - matched(payment)):
        raise PostingError("Allocation exceeds the unmatched amount.", 409)
    previous = ReceiptMatch.objects.filter(receipt=receipt, payment=payment)
    if previous.filter(reversal__isnull=True).exists():
        raise PostingError("This receipt and payment were already linked.", 409)
    match = ReceiptMatch.objects.create(**context, receipt=receipt, payment=payment, amount=amount, revision=previous.count()+1)
    post(context, "receipt_match", match.pk, [("unapplied_receipts", amount), ("clearing", -amount)])
    return match.pk


def reverse_match(context, payload):
    if not all(can(context["actor"], permission) for permission in ("reconcile", "corrections")):
        raise PostingError("Reconciliation and correction permissions are required.", 403)
    fields(payload, ["match_id", "reason"])
    match = lookup(ReceiptMatch, context["business"], payload["match_id"], "receipt allocation")
    if hasattr(match, "reversal"):
        raise PostingError("This allocation was already reversed.", 409)
    if origin(match.payment).actor_id == context["actor"].pk:
        raise PostingError("A separate authorised person must correct a reported payment.", 403)
    from apps.returns.models import SaleReturn
    sale_id = match.payment.sale_id or match.payment.repayment.obligation.sale_id
    retained = ReceiptMatch.objects.filter(Q(payment__sale_id=sale_id) | Q(payment__repayment__obligation__sale_id=sale_id),
                                          reversal__isnull=True).exclude(pk=match.pk)
    verified = retained.aggregate(total=Sum("amount", default=ZERO))["total"]
    approved = SaleReturn.objects.filter(item__sale_id=sale_id).aggregate(total=Sum(F("amount")-F("credit_offset"), default=ZERO))["total"]
    if verified < approved:
        raise PostingError("This allocation supports an approved return. Retain sufficient verified receipts.", 409)
    reversal = MatchReversal.objects.create(**context, match=match, reason=label(payload["reason"], "reason", 240))
    post(context, "match_reversal", reversal.id, [("clearing", match.amount), ("unapplied_receipts", -match.amount)])
    return reversal.id


def transfer(context, payload):
    fields(payload, ["source_id", "destination_id", "amount", "reference"])
    source = lookup(MoneyAccount, context["business"], payload["source_id"], "source")
    destination = lookup(MoneyAccount, context["business"], payload["destination_id"], "destination")
    amount = money(payload["amount"], "amount")
    reference = label(payload["reference"], "reference", 100)
    if source == destination or amount > balance(source):
        raise PostingError("Choose different accounts with sufficient verified funds.")
    if MoneyTransfer.objects.filter(business=context["business"], reference=reference).exists():
        raise PostingError("Transfer reference already used.", 409)
    record = MoneyTransfer.objects.create(**context, source=source, destination=destination, amount=amount, reference=reference)
    post(context, "money_transfer", record.pk, [(destination.ledger_account, amount), (source.ledger_account, -amount)])
    return record.pk


def expected_cash(account):
    if account.method != "cash":
        raise PostingError("Choose a physical cash account.")
    # Legacy payment reports have only a method. Their expected collections belong to the default till.
    reports = ReportedPayment.objects.filter(business=account.business).exclude(
        sale__void_record__isnull=False,
    ).filter(Q(tender_change__method="cash") | Q(tender_change__isnull=True, method="cash"))
    pending = ZERO
    if account.default:
        total = reports.aggregate(v=Sum("amount"))["v"] or ZERO
        from apps.ledger.models import QuantityCorrection
        total -= QuantityCorrection.objects.filter(payment__in=reports).aggregate(v=Sum("revenue_reduction"))["v"] or ZERO
        allocated = ReceiptMatch.objects.filter(payment__in=reports, reversal__isnull=True).aggregate(v=Sum("amount", default=ZERO))["v"]
        pending = total - allocated
    # Unmatched verified receipts have not yet been associated with any reported collection.
    unmatched = VerifiedReceipt.objects.filter(account=account).aggregate(v=Sum("gross"))["v"] or ZERO
    unmatched -= ReceiptMatch.objects.filter(receipt__account=account, reversal__isnull=True).aggregate(v=Sum("amount", default=ZERO))["v"]
    return balance(account) + pending - unmatched


def count_cash(context, payload):
    fields(payload, ["account_id", "physical_amount", "reference"])
    account = lookup(MoneyAccount, context["business"], payload["account_id"], "account")
    count = CashCount.objects.create(**context, account=account, physical=money(payload["physical_amount"], "physical", True),
                                     expected=expected_cash(account), reference=label(payload["reference"], "reference", 100))
    return count.pk
