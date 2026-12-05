from django.db.models import Sum
from django.http import JsonResponse

from apps.accounts.access import require
from apps.ledger.models import JournalLine
from apps.ledger.posting import ZERO, day
from apps.ledger.views import api, mutation, page
from apps.reports.management import obligations

from .models import Supplier, SupplierPayment, SupplierReturn
from .supplier_returns import receive_refund, return_stock
from .suppliers import create_invoice, create_supplier, pay_supplier


@api(["GET", "POST"])
def suppliers(request):
    member = require(request, "inventory")
    if request.method == "POST":
        pk, fresh = mutation(request, member, "supplier", create_supplier)
        return JsonResponse({"id":str(pk)},status=201 if fresh else 200)
    rows,next_offset = page(request,Supplier.objects.filter(business=member.business).order_by("name","id"))
    return JsonResponse({"suppliers":[{"id":r.pk,"name":r.name} for r in rows],"next_offset":next_offset})


@api(["GET", "POST"])
def invoices(request):
    member = require(request, "reconcile", recent=request.method=="POST")
    if request.method == "POST":
        pk, fresh = mutation(request, member, "supplier_invoice", create_invoice)
        return JsonResponse({"id":str(pk)},status=201 if fresh else 200)
    today = day(member.business)
    all_invoices = obligations(member.business, today, suppliers=True)
    scope = all_invoices.select_related("supplier").order_by("due_date","id")
    if supplier := request.GET.get("supplier"):
        from apps.ledger.posting import identifier
        scope = scope.filter(supplier_id=identifier(supplier,"supplier"))
    rows, next_offset = page(request,scope)
    def render(invoice):
        outstanding = invoice.outstanding
        late = max(0,(today-invoice.due_date).days) if outstanding else 0
        return {"id":invoice.pk, "supplier":invoice.supplier.name, "reference":invoice.reference,
                "source_id":invoice.stock_receipt_id or invoice.expense_id,
                "source":"purchase" if invoice.stock_receipt_id else "expense", "issued_date":invoice.issued_date,
                "due_date":invoice.due_date,"principal":invoice.principal,"outstanding":outstanding,"days_overdue":late}
    totals=JournalLine.objects.filter(business=member.business, account__code="payable").aggregate(cr=Sum("credit"),dr=Sum("debit"))
    assigned = all_invoices.aggregate(value=Sum("outstanding", default=ZERO))["value"]
    control=(totals["cr"] or ZERO)-(totals["dr"] or ZERO)
    return JsonResponse({"invoices":[render(r) for r in rows],"next_offset":next_offset,
                         "business_payables":control,"assigned_to_suppliers":assigned,
                         "unassigned_payables":control-assigned})


@api(["GET", "POST"])
def supplier_returns(request):
    member = require(request, "reconcile", recent=request.method=="POST")
    if request.method == "POST":
        pk, fresh = mutation(request, member, "supplier_return", return_stock)
        return JsonResponse({"id":str(pk)}, status=201 if fresh else 200)
    records = SupplierReturn.objects.filter(business=member.business).select_related("invoice__supplier","adjustment").annotate(
        refunded=Sum("refunds__amount",default=ZERO)).order_by("-created_at", "pk")
    rows, following = page(request, records)
    return JsonResponse({"returns":[{
        "id":r.pk,"supplier":r.invoice.supplier.name,"invoice":r.invoice.reference,"reference":r.reference,
        "business_date":r.business_date,"quantity":-r.adjustment.quantity_delta,"reason":r.adjustment.reason,
        "credit":r.credit,"payable_offset":r.offset,"refund_due":r.credit-r.offset-r.refunded,
    } for r in rows],"next_offset":following})


@api(["POST"])
def supplier_refunds(request):
    member = require(request, "reconcile", recent=True)
    pk, fresh = mutation(request, member, "supplier_refund", receive_refund)
    return JsonResponse({"id":str(pk)}, status=201 if fresh else 200)


@api(["GET","POST"])
def supplier_payments(request):
    member=require(request,"reconcile",recent=request.method=="POST")
    if request.method=="POST":
        pk,fresh=mutation(request,member,"supplier_payment",pay_supplier)
        return JsonResponse({"id":str(pk)},status=201 if fresh else 200)
    rows,next_offset=page(request,SupplierPayment.objects.filter(business=member.business).order_by("-created_at","id"))
    return JsonResponse({"payments":[{"id":r.pk,"invoice_id":r.invoice_id,"account_id":r.account_id,"reference":r.reference,
                                     "amount":r.amount,"date":r.business_date} for r in rows],"next_offset":next_offset})
