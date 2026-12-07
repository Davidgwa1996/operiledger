from django.http import JsonResponse
from django.urls import path

from apps.accounts.access import can, require
from apps.catalog.services import product_data, update_product
from apps.catalog.units import conversion, unit
from apps.ledger.models import Observation, PostingAudit, Product, PurchaseBatch, StockAdjustment, Unit, UnitConversion
from apps.ledger.views import api, mutation, page

from .controls import adjust, observe, receive_batch


@api(["GET", "POST"])
def units(request):
    member = require(request, "inventory" if request.method == "POST" else None)
    qs = Unit.objects.filter(business=member.business)
    if request.method == "POST":
        pk, new = mutation(request, member, "unit", unit)
        return JsonResponse(qs.values("id", "name", "symbol", "dimension").get(pk=pk), status=201 if new else 200)
    rows, next_offset = page(request, qs.values("id", "name", "symbol", "dimension").order_by("name", "id"))
    return JsonResponse({"units": rows, "next_offset": next_offset})


@api(["GET", "POST"])
def conversions(request):
    member = require(request, "inventory" if request.method == "POST" else None)
    if request.method == "POST":
        pk, new = mutation(request, member, "unit_conversion", conversion)
        return JsonResponse({"id": str(pk)}, status=201 if new else 200)
    qs = UnitConversion.objects.filter(business=member.business).order_by("id")
    rows, following = page(request, qs)
    return JsonResponse({"conversions": [{"id": r.pk, "from_id": r.source_id, "to_id": r.destination_id,
                         "factor": r.factor} for r in rows], "next_offset": following})


@api(["POST"])
def catalog_update(request):
    member = require(request, "inventory")
    pk, new = mutation(request, member, "catalog_update", update_product)
    record = PostingAudit.objects.get(business=member.business, pk=pk)
    return JsonResponse(product_data(Product.objects.get(pk=record.target, business=member.business), include_cost=True), status=201 if new else 200)


@api(["GET", "POST"])
def observations(request):
    member = require(request, "observations")
    if request.method == "POST":
        pk, new = mutation(request, member, "stock_observation", observe)
        return JsonResponse({"id": str(pk)}, status=201 if new else 200)
    qs = Observation.objects.filter(business=member.business)
    if not can(member, "inventory"):
        qs = qs.filter(actor=member)
    rows, following = page(request, qs.order_by("-created_at", "id").values("id", "product_id", "counted", "book_quantity", "note", "business_date"))
    return JsonResponse({"observations": rows, "next_offset": following})


@api(["GET", "POST"])
def adjustments(request):
    member = require(request, "inventory", recent=request.method == "POST")
    if request.method == "POST":
        pk, new = mutation(request, member, "stock_adjustment", adjust)
        return JsonResponse({"id": str(pk)}, status=201 if new else 200)
    rows, following = page(request, StockAdjustment.objects.filter(business=member.business).order_by("-created_at", "id").values(
        "id", "product_id", "kind", "reason", "quantity_delta", "value_delta", "business_date"))
    return JsonResponse({"adjustments": rows, "next_offset": following})


@api(["POST"])
def batches(request):
    member = require(request, "inventory")
    pk, new = mutation(request, member, "purchase_batch", receive_batch)
    batch = PurchaseBatch.objects.get(business=member.business, pk=pk)
    return JsonResponse({"id": pk, "allocation_method": batch.allocation_method, "shared_cost": batch.shared_cost,
                        "receipts": list(batch.receipts.order_by("product_id").values("id", "product_id", "purchase_cost", "landed_cost"))},
                        status=201 if new else 200)


urlpatterns = [
    path("units/", units), path("unit-conversions/", conversions), path("catalog/update/", catalog_update),
    path("stock-observations/", observations), path("stock-adjustments/", adjustments), path("purchase-batches/", batches),
]
