"""Shared transaction boundaries, value validation and double-entry posting."""
import hashlib
import json
import re
from decimal import ROUND_HALF_UP, Decimal, localcontext
from uuid import UUID
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone

from apps.business.models import Business

from .models import Account, Journal, JournalLine, OutboxEvent, PostingAudit, PostingRequest

ZERO = Decimal("0.00")
CENT = Decimal("0.01")
MAX_MONEY = Decimal("999999999999999999.99")
MAX_QUANTITY = Decimal("999999999999.999999")
ACCOUNTS = {
    "refund_payable": ("Approved customer refunds payable", "liability"),
    "inventory_gain": ("Inventory count gains", "income"),
    "stock_loss": ("Documented stock losses", "expense"),
    "supplier_receivable": ("Supplier credits awaiting refund", "asset"),
    "purchase_return_variance": ("Difference between stock carrying value and supplier credit", "expense"),
    "inventory": ("Inventory at carrying value", "asset"),
    "clearing": ("Employee-reported collections awaiting verification", "asset"),
    "unapplied_receipts": ("Independently received funds awaiting allocation", "liability"),
    "receivable": ("Customer receivables", "asset"),
    "payable": ("Supplier payables", "liability"),
    "reimbursement": ("Employee reimbursements payable", "liability"),
    "opening_equity": ("Opening equity", "equity"),
    "revenue": ("Sales revenue", "income"),
    "cogs": ("Cost of goods sold", "expense"),
    "operating_expense": ("Operating expenses", "expense"),
    "selling_expense": ("Selling and distribution expenses", "expense"),
    "finance_expense": ("Finance expenses", "expense"),
    "tax_expense": ("Recorded income tax expense", "expense"),
    "capital_asset": ("Capital assets at cost", "asset"),
    "drawings": ("Owner drawings", "equity"),
    "cash": ("Verified cash on hand", "asset"),
    "bank": ("Verified bank deposits", "asset"),
    "mobile_money": ("Verified mobile money", "asset"),
    "card": ("Verified card settlements", "asset"),
    "tax": ("Taxes collected", "liability"),
}


class PostingError(Exception):
    def __init__(self, detail, status=400):
        self.detail = detail
        self.status = status
        super().__init__(detail)


def fields(data, required, optional=()):
    if not isinstance(data, dict):
        raise PostingError("A JSON object is required.")
    if set(data) - set(required) - set(optional):
        raise PostingError("The request contains an unsupported field.")
    if set(required) - set(data):
        raise PostingError("A required field is missing.")


def value(raw, name, scale, integer_digits, allow_zero=False):
    if not isinstance(raw, str) or len(raw) > integer_digits + scale + 1:
        raise PostingError(f"{name} must be a decimal string within the supported range.")
    pattern = rf"[0-9]{{1,{integer_digits}}}"
    if scale:
        pattern += rf"(?:\.[0-9]{{1,{scale}}})?"
    if not re.fullmatch(pattern, raw, re.ASCII):
        raise PostingError(f"Invalid {name} or decimal precision.")
    result = Decimal(raw)
    if not allow_zero and result == 0:
        raise PostingError(f"{name} must be greater than zero.")
    return result


def money(raw, name, allow_zero=False):
    return value(raw, name, 2, 18, allow_zero)


def cash_round(amount):
    if amount < 0 or amount > MAX_MONEY:
        raise PostingError("Calculated money amount exceeds the supported range.")
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def line_amount(price, qty):
    with localcontext() as context:
        context.prec = 64
        total = cash_round(price * qty)
    if not total:
        raise PostingError("Sale line rounds to zero at currency precision.")
    return total


def retained_revenue(item, quantity):
    with localcontext() as context:
        context.prec = 64
        return cash_round(item.total * quantity / item.quantity if item.discount else item.price * quantity)


def cost_of_sale(product, qty):
    if not product.tracks_stock:
        return ZERO
    if qty > product.available:
        raise PostingError("Insufficient available stock.", 409)
    if qty == product.available:
        return product.carrying_value
    with localcontext() as context:
        context.prec = 64
        return cash_round(product.carrying_value * qty / product.available)


def identifier(raw, name):
    try:
        return UUID(str(raw))
    except (TypeError, ValueError, AttributeError) as error:
        raise PostingError(f"A valid {name} UUID is required.") from error


def validate_stock_capacity(product):
    if product.available > MAX_QUANTITY:
        raise PostingError("Stock balance exceeds the supported quantity.")
    if product.tank_capacity is not None and product.available > product.tank_capacity:
        raise PostingError("Stock would exceed the configured tank capacity.", 409)


def label(raw, name, length, optional=False):
    if not isinstance(raw, str) or len(raw) > length or (not optional and not raw.strip()):
        raise PostingError(f"Invalid {name}.")
    return raw.strip()


def day(business, now=None):
    return (now or timezone.now()).astimezone(ZoneInfo(business.timezone)).date()


def event_fields(member):
    now = timezone.now()
    return {"actor": member, "business": member.business, "created_at": now, "business_date": day(member.business, now)}


def log_event(context, action, record_id):
    from apps.notifications.services import deliver_in_app

    PostingAudit.objects.create(**context, action=action, target=record_id)
    event, fresh = OutboxEvent.objects.get_or_create(business=context["business"], action=action, target=record_id,
        defaults={name: context[name] for name in ("actor", "created_at", "business_date")})
    if fresh:
        deliver_in_app(event)


@transaction.atomic
def execute(member, key, operation, payload, action):
    """Serialize the small-business posting stream, including same-key first use."""
    key = identifier(key, "idempotency key")
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    member.business = Business.objects.select_for_update().get(pk=member.business_id)
    context = event_fields(member)
    previous = PostingRequest.objects.filter(business=member.business, actor=member, key=key).first()
    if previous:
        if previous.digest != digest or previous.operation != operation:
            raise PostingError("This identifier was already used for a different request.", 409)
        if operation == "sale" and member.role == "employee" and previous.business_date != context["business_date"]:
            raise PostingError("Confirmation is outside your current business day.", 404)
        return previous.result_id, False
    record_id = action(context, payload)
    PostingRequest.objects.create(**context, key=key, operation=operation, digest=digest, result_id=record_id)
    log_event(context, operation, record_id)
    return record_id, True


def post(context, source, source_id, lines):
    """Positive entries are debits; negative entries are credits."""
    from apps.reports.controls import assert_open
    assert_open(context["business"], [context["business_date"]])
    entries = [(code, delta) for code, delta in lines if delta]
    if len(entries) < 2 or sum(delta for _, delta in entries) != 0:
        raise PostingError("Journal does not balance.")
    journal = Journal.objects.create(**context, source=source, source_id=source_id)
    rows = []
    for control, delta in entries:
        if isinstance(control, Account):
            if control.business_id != context["business"].pk:
                raise PostingError("Money account is outside this business.")
            account = control
        else:
            name, category = ACCOUNTS[control]
            account, _ = Account.objects.get_or_create(
                business=context["business"], code=control, defaults={"name": name, "category": category},
            )
        rows.append(JournalLine(
            business=context["business"], journal=journal, account=account,
            debit=max(ZERO, delta), credit=max(ZERO, -delta),
        ))
    JournalLine.objects.bulk_create(rows)
    journal.sealed = True
    journal.save(update_fields=["sealed"])
    return journal
