import csv

from django.apps import apps
from django.db.models import F, Sum
from django.db.models.functions import Round
from django.http import HttpResponse, JsonResponse
from django.urls import path
from django.utils import timezone

from apps.accounts.access import require
from apps.ledger.posting import PostingError
from apps.ledger.views import api, mutation, page

from . import controls
from .insights import indicators
from .management import ageing, management_summary
from .models import ClosedPeriod, StockCycle
from .statements import dates, statement

# Every field is selected here on the server. Reports are available to authorised financial roles.
REGISTER = {
    "sales": ("ledger.Sale", "business_date", "id business_date created_at actor__user__name total cogs"),
    "sale-items": ("ledger.SaleItem", "sale__business_date", "sale_id name unit quantity price total cogs"),
    "stock-movements": ("ledger.Movement", "business_date", "id business_date product__sku product__unit reason quantity_delta value_delta"),
    "purchases": ("ledger.StockReceipt", "business_date", "id business_date reference product__name quantity purchase_cost landed_cost"),
    "acquisition-costs": ("expenses.LandedCharge", "receipt__business_date", "receipt_id description amount"),
    "expenses": ("expenses.Expense", "incurred", "id incurred category__name description treatment funding amount period_start period_end"),
    "claims": ("expenses.Claim", "incurred", "id incurred actor__user__name category__name description amount source"),
    "reimbursements": ("expenses.Reimbursement", "business_date", "id business_date expense_id account amount reference"),
    "collections": ("reconciliation.VerifiedReceipt", "observed_date", "id observed_date account__name reference gross fee"),
    "receipt-matches": ("reconciliation.ReceiptMatch", "business_date", "id business_date receipt_id payment_id amount"),
    "allocation-reversals": ("reconciliation.MatchReversal", "business_date", "id business_date match_id match__amount actor_id reason"),
    "cash-counts": ("reconciliation.CashCount", "business_date", "id business_date account__name reference expected physical"),
    "transfers": ("reconciliation.MoneyTransfer", "business_date", "id business_date source__name destination__name amount reference"),
    "credit": ("ledger.CreditObligation", "sale__business_date", "id sale_id customer__name due_date principal"),
    "corrections": ("ledger.QuantityCorrection", "business_date", "id business_date item_id corrected_quantity quantity_restored revenue_reduction cost_restored reason"),
    "cycles": ("reports.StockCycle", "business_date", "id business_date name product__sku opening_quantity opening_value active"),
    "allocations": ("reports.Allocation", "business_date", "id business_date expense_id cycle_id amount method explanation numerator denominator"),
    "investigations": ("investigations.Investigation", "business_date", "id business_date assignee__user__name question status priority due_date"),
    "audit": ("ledger.PostingAudit", "business_date", "id created_at actor__user__name action target"),
    "journals": ("ledger.JournalLine", "journal__business_date", "journal_id journal__business_date journal__source journal__source_id account__code debit credit"),
    "supplier-invoices": ("reconciliation.SupplierInvoice", "issued_date", "id supplier__name reference issued_date due_date principal"),
    "supplier-payments": ("reconciliation.SupplierPayment", "business_date", "id business_date invoice__reference account__name reference amount"),
    "supplier-returns": ("reconciliation.SupplierReturn", "business_date", "id business_date invoice__reference reference adjustment__quantity_delta adjustment__value_delta credit offset"),
    "supplier-refunds": ("reconciliation.SupplierRefund", "business_date", "id business_date returned__reference account__name reference amount"),
    "stock-adjustments": ("ledger.StockAdjustment", "business_date", "id business_date product__sku kind reason quantity_delta value_delta"),
    "returns": ("returns.SaleReturn", "business_date", "id business_date item__sale_id quantity amount credit_offset cost disposition reason"),
    "refunds": ("returns.Refund", "business_date", "id business_date returned_id account__name reference amount"),
    "sale-voids": ("returns.SaleVoid", "business_date", "id business_date sale_id replacement_id kind reason"),
    "tender-changes": ("returns.TenderChange", "business_date", "id business_date payment_id method reference reason"),
    "statement-rows": ("reconciliation.StatementRow", "observed_date", "id observed_date account__name reference amount fee"),
}

STATEMENT_REGISTERS = {"profit-loss": "profit_loss", "balance-sheet": "balance_sheet",
                       "trial-balance": "trial_balance", "cash-flow": "cash_movements"}

def safe_cell(value):
    if isinstance(value, str) and (value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@"))):
        return "'" + value
    return value


def csv_response(business, title, start, end, columns, rows):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="operiledger-{title}-{end.isoformat()}.csv"'
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow(["Business", safe_cell(business.name), "Currency", business.currency])
    writer.writerow(["From", start, "To", end, "Generated UTC", timezone.now().isoformat()])
    writer.writerow(["Basis", "Posted management records; sale payments are reported until independently verified."])
    writer.writerow(columns)
    for row in rows:
        writer.writerow([safe_cell(row[c]) for c in columns])
    return response


@api(["GET"])
def summary(request):
    member = require(request, "reports")
    start, end = dates(request.GET, member.business)
    data = statement(member.business, start, end)
    data["insights"] = indicators(member.business, start, end, data["profit_loss"])
    data["management"] = management_summary(member, start, end, data["trial_balance"])
    data["registers"] = sorted([*REGISTER, *STATEMENT_REGISTERS, "valuation", "employee-sales", "product-sales",
                                "payables", "receivable-ageing", "supplier-ageing", "purchase-prices"])
    data["generated_at"] = timezone.now()
    return JsonResponse(data)


def rows_for(business, kind, start, end):
    if kind in STATEMENT_REGISTERS:
        values = statement(business, start, end)[STATEMENT_REGISTERS[kind]]
        if isinstance(values, dict):
            return ["measure", "value"], [{"measure": key, "value": value} for key, value in values.items()]
        return ["code", "name", "category", "debit", "credit", "balance"], values
    if kind == "valuation":
        model = apps.get_model("ledger", "Movement")
        qs = model.objects.filter(business=business, business_date__lte=end).values("product__sku", "product__unit").annotate(
            quantity=Sum("quantity_delta"), carrying_value=Sum("value_delta")).order_by("product__sku")
        return ["product__sku", "product__unit", "quantity", "carrying_value"], qs
    if kind in ("employee-sales", "product-sales"):
        by = ["sale__actor__user__name", "sale__actor_id"] if kind == "employee-sales" else ["product__sku", "unit"]
        qs = apps.get_model("ledger", "SaleItem").objects.filter(
            business=business, sale__business_date__range=(start, end),
        ).exclude(sale__void_record__business_date__lte=end)
        qs = qs.values(*by).annotate(gross_sales=Sum(F("total")+F("discount")), discounts=Sum("discount"), original_cost=Sum("cogs")).order_by(*by)
        return [*by, "gross_sales", "discounts", "original_cost"], qs
    if kind == "payables":
        qs = apps.get_model("ledger", "JournalLine").objects.filter(business=business, journal__business_date__lte=end,
            account__code__in=["payable","reimbursement"]).values("account__code").annotate(
                debits=Sum("debit"), credits=Sum("credit")).order_by("account__code")
        return ["account__code", "debits", "credits"], qs
    if kind in ("receivable-ageing", "supplier-ageing"):
        return ageing(business, end, suppliers=kind == "supplier-ageing")
    if kind == "purchase-prices":
        columns = ["product__name", "product__unit", "reference", "business_date", "quantity", "purchase_discount", "net_unit_price", "landed_unit_cost"]
        receipts = apps.get_model("ledger", "StockReceipt").objects.filter(business=business, business_date__range=(start, end))
        rows = receipts.annotate(
            net_unit_price=Round(F("purchase_cost") / F("quantity"), 6),
            landed_unit_cost=Round((F("purchase_cost") + F("landed_cost")) / F("quantity"), 6),
        ).order_by("business_date", "pk").values(*columns)
        return columns, rows
    definition = REGISTER.get(kind)
    if definition is None:
        raise PostingError("Unknown report.", 404)
    table, date_field, fields = definition
    columns = fields.split()
    qs = apps.get_model(table).objects.filter(business=business, **{date_field+"__range": (start, end)})
    return columns, qs.order_by(date_field, "pk").values(*columns)


@api(["GET"])
def records(request, kind):
    member = require(request, "reports")
    start, end = dates(request.GET, member.business)
    as_csv = request.GET.get("format") == "csv"
    if as_csv:
        require(request, "exports", recent=True)
    columns, qs = rows_for(member.business, kind, start, end)
    if as_csv:
        if isinstance(qs, list):
            return csv_response(member.business, kind, start, end, columns, qs)
        if qs.count() > 50000:
            raise PostingError("Choose a smaller period for this export.")
        return csv_response(member.business, kind, start, end, columns, qs.iterator(chunk_size=500))
    rows, following = page(request, qs)
    return JsonResponse({"kind": kind, "start": start, "end": end, "columns": columns, "rows": rows, "next_offset": following})


@api(["GET", "POST"])
def periods(request):
    member = require(request, "periods", recent=request.method == "POST")
    if request.method == "POST":
        pk, fresh = mutation(request, member, "close_period", controls.close_period)
        return JsonResponse({"id": pk}, status=201 if fresh else 200)
    start, end = dates(request.GET, member.business)
    previous = ClosedPeriod.objects.filter(business=member.business).select_related("reopening").order_by("-end", "-created_at")
    rows, following = page(request, previous)
    return JsonResponse({"warnings": controls.close_warnings(member.business, start, end),
        "periods": [{"id": r.pk, "start": r.start, "end": r.end, "reason": r.note,
                     "closed": not hasattr(r, "reopening"), "snapshot": r.statement} for r in rows], "next_offset": following})


@api(["POST"])
def reopen(request):
    member = require(request, "periods", recent=True)
    pk, fresh = mutation(request, member, "reopen_period", controls.reopen)
    return JsonResponse({"id": pk}, status=201 if fresh else 200)


@api(["GET", "POST"])
def cycles(request):
    member = require(request, "cycles")
    if request.method == "POST":
        pk, fresh = mutation(request, member, "open_cycle", controls.open_cycle)
        return JsonResponse({"id": pk}, status=201 if fresh else 200)
    qs = StockCycle.objects.filter(business=member.business).select_related("closure", "product").order_by("-created_at")
    rows, following = page(request, qs)
    return JsonResponse({"cycles": [{"id": r.pk, "name": r.name, "product": r.product.name,
        "active": r.active, "start": r.business_date, "end": None if r.active else r.closure.business_date,
        "summary": controls.cycle_summary(r)} for r in rows], "next_offset": following})


@api(["POST"])
def close_cycle(request):
    member = require(request, "cycles", recent=True)
    pk, fresh = mutation(request, member, "close_cycle", controls.close_cycle)
    return JsonResponse({"id": pk}, status=201 if fresh else 200)


@api(["POST"])
def allocations(request):
    member = require(request, "cycles")
    require(request, "expenses")
    pk, fresh = mutation(request, member, "allocate_expense", controls.allocate)
    return JsonResponse({"id": pk}, status=201 if fresh else 200)


urlpatterns = [path("reports/", summary), path("reports/records/<slug:kind>/", records),
               path("periods/", periods), path("periods/reopen/", reopen), path("cycles/", cycles),
               path("cycles/close/", close_cycle), path("allocations/", allocations)]
