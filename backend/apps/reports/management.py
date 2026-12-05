from datetime import timedelta

from django.db.models import Case, CharField, F, OuterRef, Q, Subquery, Sum, Value, When
from django.db.models.functions import Coalesce

from apps.accounts.access import can
from apps.expenses.models import Claim
from apps.investigations.models import Investigation
from apps.ledger.models import CreditObligation, SaleItem
from apps.ledger.posting import ZERO, day
from apps.reconciliation.models import CashCount, SupplierInvoice, SupplierReturn
from apps.reconciliation.queries import collection_totals, period_payments, period_receipts
from apps.returns.models import SaleReturn

from .statements import days_before


def obligations(business, end, *, suppliers):
    if suppliers:
        records = SupplierInvoice.objects.filter(business=business, business_date__lte=end, issued_date__lte=end)
        payments = "payments"
    else:
        records = CreditObligation.objects.filter(business=business, business_date__lte=end)
        payments = "repayments"
    records = records.annotate(
        paid=Sum(payments + "__amount", filter=Q(**{payments + "__business_date__lte": end}), default=ZERO),
    )
    if suppliers:
        credits = SupplierReturn.objects.filter(invoice_id=OuterRef("pk"), business_date__lte=end).order_by().values(
            "invoice_id").annotate(amount=Sum("offset")).values("amount")
    else:
        credits = SaleReturn.objects.filter(item__sale_id=OuterRef("sale_id"), business_date__lte=end).order_by().values(
            "item__sale_id").annotate(amount=Sum("credit_offset")).values("amount")
    return records.annotate(credits_applied=Coalesce(Subquery(credits), Value(ZERO))).annotate(
        outstanding=F("principal")-F("paid")-F("credits_applied"))


def ageing(business, end, suppliers):
    counterparty = "supplier__name" if suppliers else "customer__name"
    columns = ["id", counterparty, "due_date", "principal", "paid", "credits_applied", "outstanding", "age_band"]
    rows = obligations(business, end, suppliers=suppliers).annotate(age_band=Case(
        When(outstanding=0, then=Value("Settled")),
        When(due_date__gte=end, then=Value("Current")),
        When(due_date__gte=days_before(end, 30), then=Value("1–30 days overdue")),
        When(due_date__gte=days_before(end, 60), then=Value("31–60 days overdue")),
        When(due_date__gte=days_before(end, 90), then=Value("61–90 days overdue")),
        default=Value("Over 90 days overdue"), output_field=CharField(),
    )).order_by("due_date", "pk").values(*columns)
    return columns, rows


def management_summary(member, start, end, trial_balance):
    business = member.business
    balances = {row["code"]: row["balance"] for row in trial_balance}
    invoices = obligations(business, end, suppliers=True)
    sales = SaleItem.objects.filter(business=business, sale__business_date__range=(start, end)).exclude(
        sale__void_record__business_date__lte=end)
    result = {
        "gross_sales": sales.aggregate(value=Sum(F("total")+F("discount"), default=ZERO))["value"],
        "inventory_value": balances.get("inventory", ZERO),
        "customer_receivables": balances.get("receivable", ZERO),
        "supplier_payables": invoices.aggregate(value=Sum("outstanding", default=ZERO))["value"],
        "total_payables": -balances.get("payable", ZERO),
        "employee_reimbursements": -balances.get("reimbursement", ZERO),
    }
    if can(member, "approve_expenses"):
        result["pending_claims"] = Claim.objects.filter(
            business=business, expense__isnull=True, existing_link__isnull=True).exclude(decisions__status="rejected").count()
    if can(member, "investigations"):
        result["unresolved_investigations"] = Investigation.objects.filter(business=business).exclude(
            status__in=["closed", "resolved"]).count()
    if can(member, "reconcile"):
        today = day(business)
        result["upcoming_obligations"] = obligations(business, today, suppliers=True).filter(
            outstanding__gt=0, due_date__range=(today, today + timedelta(days=30))).count()
        result["collections"] = collection_totals(
            period_payments(business, start, end), period_receipts(business, start, end), end)
        result["last_cash_count"] = CashCount.objects.filter(business=business, business_date__range=(start, end)).order_by(
            "-created_at", "-pk").values("business_date", "account__name", variance=F("physical") - F("expected")).first()
    return result
