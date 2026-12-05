import json
from decimal import Decimal

from django.core.serializers.json import DjangoJSONEncoder
from django.db.models import F, Q, Sum

from apps.expenses.models import Claim, Expense
from apps.expenses.services import get
from apps.ledger.models import Movement, Product, SaleItem
from apps.ledger.posting import ZERO, PostingError, cash_round, fields, label, money, value

from .cycle_payments import collection_summary
from .models import Allocation, ClosedPeriod, CycleClose, ReopenedPeriod, StockCycle
from .statements import dates, statement


def json_values(data):
    return json.loads(json.dumps(data, cls=DjangoJSONEncoder))


def assert_open(business, effective_dates):
    closed = ClosedPeriod.objects.filter(business=business, reopening__isnull=True)
    for d in set(effective_dates):
        if closed.filter(start__lte=d, end__gte=d).exists():
            raise PostingError(f"The financial period containing {d} is closed.", 409)


def close_warnings(business, start, end):
    from apps.expenses.models import ExpenseDraft
    from apps.investigations.models import Investigation
    from apps.ledger.models import Observation, StockReceipt
    from apps.reconciliation.models import CashCount, Shift, ShiftClose
    from apps.reconciliation.queries import period_payments, period_receipts
    receipts = period_receipts(business, start, end)
    pending = period_payments(business, start, end).filter(unmatched__gt=0).exclude(
        timing__due_date__gt=end, timing__business_date__lte=end)
    claims = Claim.objects.filter(business=business, incurred__range=(start, end), expense__isnull=True, existing_link__isnull=True).exclude(decisions__status="rejected")
    liabilities = Expense.objects.filter(Q(funding="reimbursement")|Q(existing_link__employee_liability=True),
            business=business, incurred__range=(start, end)).annotate(paid=Sum("reimbursements__amount"))
    scope = {"business":business, "business_date__range":(start,end)}
    shifts = Shift.objects.filter(**scope).filter(Q(shiftclose__isnull=True) | Q(shiftsignoff__isnull=True))
    differences = Observation.objects.filter(**scope, stockadjustment__isnull=True).exclude(counted=F("book_quantity"))
    return {"claims_awaiting_posting": claims.count(),
        "unmatched_receipts": receipts.filter(applied__lt=F("gross")).count(),
        "unverified_payments": pending.count(),
        "unposted_expense_drafts": ExpenseDraft.objects.filter(business=business, due_date__range=(start,end), review__isnull=True).count(),
        "missing_purchase_costs": StockReceipt.objects.filter(**scope, purchase_cost__lte=0).count(),
        "inventory_discrepancies": differences.count(),
        "cash_count_variances": CashCount.objects.filter(**scope).exclude(physical=F("expected")).count(),
        "unsigned_shifts": shifts.count(),
        "unsigned_shift_variances": ShiftClose.objects.filter(**scope, shift__shiftsignoff__isnull=True).exclude(physical=F("expected")).count(),
        "unresolved_investigations": Investigation.objects.filter(business=business, business_date__lte=end).exclude(status__in=["resolved","closed"]).count(),
        "reimbursements_outstanding": sum((e.paid or ZERO) < e.amount for e in liabilities)}


def close_period(context, data):
    fields(data, ["start", "end", "reason"], ["override"])
    business = context["business"]
    start, end = dates(data, business)
    if end > context["business_date"] or ClosedPeriod.objects.filter(business=business, reopening__isnull=True,
                                                                      start__lte=end, end__gte=start).exists():
        raise PostingError("Closure overlaps a locked period or includes future dates.", 409)
    warnings = close_warnings(business, start, end)
    if any(warnings.values()) and data.get("override") is not True:
        raise PostingError("Review outstanding items and authorise an override to close.", 409)
    return ClosedPeriod.objects.create(**context, start=start, end=end, note=label(data["reason"], "reason", 350),
        warnings=warnings, statement=json_values(statement(business, start, end))).pk


def reopen(context, data):
    fields(data, ["period_id", "reason"])
    period = get(context, ClosedPeriod, data["period_id"])
    if hasattr(period, "reopening"):
        raise PostingError("Period is already open.", 409)
    return ReopenedPeriod.objects.create(**context, period=period, reason=label(data["reason"], "reason", 350)).pk


def open_cycle(context, data):
    fields(data, ["product_id", "name"])
    product = get(context, Product, data["product_id"])
    if not product.tracks_stock or StockCycle.objects.filter(product=product, active=True).exists():
        raise PostingError("The product must track stock and have no active cycle.", 409)
    return StockCycle.objects.create(**context, product=product, name=label(data["name"], "cycle name", 120),
                                    opening_quantity=product.available, opening_value=product.carrying_value).pk


def cycle_summary(cycle):
    from apps.reconciliation.models import SupplierReturn
    from apps.returns.models import SaleReturn

    if not cycle.active:
        return cycle.closure.summary
    product = cycle.product
    sales = SaleItem.objects.filter(product=product, sale__created_at__gte=cycle.created_at)
    voids = SaleItem.objects.filter(product=product, sale__void_record__created_at__gte=cycle.created_at).aggregate(
        revenue=Sum("total", default=ZERO), cost=Sum("cogs", default=ZERO), qty=Sum("quantity", default=ZERO))
    moves = Movement.objects.filter(product=product, created_at__gte=cycle.created_at)
    adjustments = moves.filter(correction__isnull=False).aggregate(revenue=Sum("correction__revenue_reduction"),
            cogs=Sum("correction__cost_restored"), restored=Sum("quantity_delta"))
    returns = SaleReturn.objects.filter(item__product=product, created_at__gte=cycle.created_at).aggregate(
        amount=Sum("amount"), returned_cost=Sum("cost"), qty=Sum("quantity"),
        damage=Sum("cost", filter=Q(disposition="damaged"), default=ZERO),
    )
    official = moves.filter(adjustment__kind__in=("gain", "loss", "damage", "leakage", "expiry")).aggregate(
        gain=Sum("value_delta", filter=Q(value_delta__gt=0)),
        loss=Sum("value_delta", filter=Q(value_delta__lt=0)),
    )
    amounts = sales.aggregate(revenue=Sum("total"), cogs=Sum("cogs"), qty=Sum("quantity"))
    received = moves.filter(receipt__isnull=False).aggregate(qty=Sum("quantity_delta"), value=Sum("value_delta"))
    revenue = (amounts["revenue"] or ZERO) - (adjustments["revenue"] or ZERO) - (returns["amount"] or ZERO) - voids["revenue"]
    cogs = (amounts["cogs"] or ZERO) - (adjustments["cogs"] or ZERO) - (returns["returned_cost"] or ZERO) - voids["cost"]
    losses = returns["damage"] - (official["loss"] or ZERO)
    supplier_returns = SupplierReturn.objects.filter(adjustment__product=product, created_at__gte=cycle.created_at).aggregate(
        quantity=Sum("adjustment__quantity_delta", default=ZERO), variance=Sum(-F("adjustment__value_delta")-F("credit"), default=ZERO))
    allocated = cycle.allocations.aggregate(total=Sum("amount"))["total"] or ZERO
    return json_values({"opening_quantity": cycle.opening_quantity, "opening_value": cycle.opening_value,
            "closing_quantity": product.available, "closing_value": product.carrying_value,
            "additions": received["qty"] or ZERO, "received_value": received["value"] or ZERO,
            "quantity_sold": (amounts["qty"] or ZERO) - (adjustments["restored"] or ZERO) - (returns["qty"] or ZERO) - voids["qty"],
            "net_revenue": revenue, "cogs": cogs,
            "inventory_gains":official["gain"] or ZERO,"inventory_losses":losses,
            "gross_profit": revenue-cogs, "allocated_expenses": allocated,
            "supplier_return_quantity":-supplier_returns["quantity"], "purchase_return_variance":supplier_returns["variance"],
            "operating_profit":revenue-cogs-allocated+(official["gain"] or ZERO)-losses-supplier_returns["variance"],
            **collection_summary(cycle)})


def close_cycle(context, data):
    fields(data, ["cycle_id", "note"])
    cycle = get(context, StockCycle, data["cycle_id"])
    if not cycle.active:
        raise PostingError("Cycle is already closed.", 409)
    row = CycleClose.objects.create(**context, cycle=cycle, quantity=cycle.product.available, value=cycle.product.carrying_value,
        summary=cycle_summary(cycle), note=label(data["note"], "closure note", 350))
    cycle.active = False
    cycle.save(update_fields=["active"])
    return row.pk


def allocate(context, data):
    fields(data, ["expense_id", "cycle_id", "method", "explanation"], ["amount", "numerator", "denominator"])
    expense = get(context, Expense, data["expense_id"])
    cycle = get(context, StockCycle, data["cycle_id"])
    revised = expense.reclassifications.order_by("-created_at", "-pk").values_list("category__treatment", flat=True).first()
    if not cycle.active or (revised or expense.treatment) not in {"operating_expense", "selling_expense"}:
        raise PostingError("Only operating costs can be allocated to an active cycle.", 409)
    if Allocation.objects.filter(cycle=cycle, expense=expense).exists():
        raise PostingError("This expense is already allocated to the cycle.", 409)
    used = expense.allocations.aggregate(total=Sum("amount"))["total"] or ZERO
    method = data["method"]
    numerator = denominator = None
    if method == "calendar_day":
        start = max(cycle.business_date, expense.period_start)
        end = min(context["business_date"], expense.period_end)
        numerator = Decimal(max(0, (end-start).days+1))
        denominator = Decimal((expense.period_end-expense.period_start).days+1)
    elif method in ("usage", "sales_value", "owner_defined"):
        numerator = value(data.get("numerator"), "basis numerator", 6, 18)
        denominator = value(data.get("denominator"), "basis denominator", 6, 18)
        if numerator > denominator:
            raise PostingError("The fraction cannot exceed one.")
    elif method != "direct":
        raise PostingError("Invalid allocation method.")
    amount = cash_round(expense.amount * numerator / denominator) if denominator else money(data.get("amount"), "direct amount")
    if amount <= 0 or amount > expense.amount - used:
        raise PostingError("Allocation exceeds the available expense or rounds to zero.", 409)
    return Allocation.objects.create(**context, cycle=cycle, expense=expense, amount=amount, method=method,
        explanation=label(data["explanation"], "explanation", 350), numerator=numerator, denominator=denominator).pk
