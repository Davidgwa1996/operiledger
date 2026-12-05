from django.db.models import Sum
from django.http import JsonResponse
from django.urls import path

from apps.accounts.access import require
from apps.ledger.posting import ZERO
from apps.ledger.views import api, mutation, page

from .amendments import change_tender, void_sale
from .models import Refund, SaleReturn, SaleVoid, TenderChange
from .services import accept_return, issue_refund


@api(["GET", "POST"])
def returns(request):
    member = require(request, "corrections", recent=request.method == "POST")
    if request.method == "POST":
        pk, new = mutation(request, member, "sale_return", accept_return)
        return JsonResponse({"id": str(pk)}, status=201 if new else 200)
    rows, following = page(request, SaleReturn.objects.filter(business=member.business).select_related(
        "item",
    ).annotate(refunded=Sum("refunds__amount")).order_by("-created_at", "id"))
    return JsonResponse({"returns": [
        {"id": row.id, "sale_id": row.item.sale_id, "product_id": row.item.product_id, "quantity": row.quantity,
         "disposition": row.disposition, "reason": row.reason, "amount": row.amount, "cost": row.cost,
         "credit_offset":row.credit_offset, "outstanding": row.amount-row.credit_offset-(row.refunded or ZERO), "business_date": row.business_date} for row in rows
    ], "next_offset": following})


@api(["GET", "POST"])
def refunds(request):
    member = require(request, "corrections", recent=request.method == "POST")
    if request.method == "POST":
        pk, new = mutation(request, member, "refund", issue_refund)
        return JsonResponse({"id": str(pk)}, status=201 if new else 200)
    rows, following = page(request, Refund.objects.filter(business=member.business).order_by("-created_at", "id"))
    return JsonResponse({"refunds": [{"id": row.id, "return_id": row.returned_id, "account_id": row.account_id,
                         "amount": row.amount, "reference": row.reference, "business_date": row.business_date}
                        for row in rows], "next_offset": following})


urlpatterns = [path("returns/", returns), path("refunds/", refunds)]


@api(["GET", "POST"])
def voids(request):
    member = require(request, "corrections", recent=request.method == "POST")
    qs = SaleVoid.objects.filter(business=member.business)
    if request.method == "POST":
        pk, new = mutation(request, member, "sale_void", void_sale)
        row = qs.get(pk=pk)
        return JsonResponse({"id": row.id, "sale_id": row.sale_id, "replacement_id": row.replacement_id}, status=201 if new else 200)
    rows, following = page(request, qs.order_by("-created_at", "id").values("id", "sale_id", "replacement_id", "kind", "reason", "business_date"))
    return JsonResponse({"voids": rows, "next_offset": following})


@api(["GET", "POST"])
def tenders(request):
    member = require(request, "corrections", recent=request.method == "POST")
    qs = TenderChange.objects.filter(business=member.business)
    if request.method == "POST":
        pk, new = mutation(request, member, "tender_change", change_tender)
        return JsonResponse({"id": pk}, status=201 if new else 200)
    rows, following = page(request, qs.order_by("-created_at", "id").values("id", "payment_id", "method", "reference", "reason", "business_date"))
    return JsonResponse({"changes": rows, "next_offset": following})


urlpatterns += [path("sale-voids/", voids), path("tender-changes/", tenders)]
