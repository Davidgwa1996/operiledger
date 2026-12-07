import json
from functools import wraps

from django.db import transaction
from django.db.models import Count, Prefetch, Sum
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods

from apps.accounts.access import can, require
from apps.catalog.services import change_price, create_product, product_data
from apps.inventory.services import receive
from apps.sales.corrections import correct_quantity, correction_data
from apps.sales.services import sale_data, sell

from .models import Journal, PostingRequest, PriceChange, Product, QuantityCorrection, Sale, SaleItem, StockReceipt
from .posting import ZERO, PostingError, day, execute


def api(methods):
    def decorate(view):
        @wraps(view)
        @require_http_methods(methods)
        def response(request, **kwargs):
            try:
                with transaction.atomic():
                    return view(request, **kwargs)
            except PostingError as error:
                return JsonResponse({"detail": error.detail}, status=error.status)
        return response
    return decorate


def body(request):
    if request.content_type != "application/json":
        raise PostingError("Use application/json for this request.", 415)
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeDecodeError, RecursionError) as error:
        raise PostingError("Invalid JSON.") from error
    if not isinstance(data, dict):
        raise PostingError("A JSON object is required.")
    return data


def mutation(request, member, operation, action, payload=None):
    return execute(member, request.headers.get("Idempotency-Key"), operation,
                   body(request) if payload is None else payload, action)


def page(request, queryset):
    try:
        offset = int(request.GET.get("offset", "0"))
        limit = int(request.GET.get("limit", "100"))
    except ValueError as error:
        raise PostingError("Invalid pagination.") from error
    if not 0 <= offset <= 1_000_000 or not 1 <= limit <= 100:
        raise PostingError("Invalid pagination.")
    batch = list(queryset[offset:offset + limit + 1])
    return batch[:limit], offset + limit if len(batch) > limit else None


@api(["GET", "POST"])
def products(request):
    member = require(request, permission="inventory" if request.method == "POST" else None)
    if request.method == "GET":
        archived = request.GET.get("archived") == "1"
        if archived and not can(member, "inventory"):
            raise PostingError("Inventory management permission is required.", 403)
        qs = Product.objects.filter(business=member.business, active=not archived).order_by("name", "id")
        if search := request.GET.get("q"):
            qs = qs.filter(name__icontains=search[:120]) | qs.filter(sku__icontains=search[:64]) | qs.filter(barcode=search[:64])
        rows, next_offset = page(request, qs)
        return JsonResponse({"products": [product_data(p, include_cost=can(member, "inventory")) for p in rows], "next_offset": next_offset})
    pk, new = mutation(request, member, "product", create_product)
    return JsonResponse(product_data(Product.objects.get(pk=pk, business=member.business), include_cost=True), status=201 if new else 200)


@api(["POST"])
def prices(request):
    member = require(request, permission="inventory")
    pk, new = mutation(request, member, "price", change_price)
    price = PriceChange.objects.get(pk=pk, business=member.business)
    return JsonResponse({"id": str(pk), "product_id": str(price.product_id), "price": format(price.price, "f"),
                         "price_version": price.version}, status=201 if new else 200)


@api(["GET", "POST"])
def receipts(request):
    member = require(request, permission="inventory")
    if request.method == "GET":
        from apps.investigations.models import Evidence
        receipts = StockReceipt.objects.filter(business=member.business).select_related("product").prefetch_related(
            Prefetch("evidence", queryset=Evidence.objects.only("id", "receipt_id").order_by("created_at", "pk"))
        ).order_by("-business_date", "-created_at", "pk")
        rows, following = page(request, receipts)
        return JsonResponse({"receipts": [{
            "id": row.pk, "reference": row.reference, "business_date": row.business_date,
            "product": row.product.name, "unit": row.product.unit, "quantity": row.quantity,
            "purchase_cost": row.purchase_cost, "purchase_discount": row.purchase_discount, "landed_charges": row.landed_cost,
            "evidence_ids": [item.pk for item in row.evidence.all()],
        } for row in rows], "next_offset": following})
    pk, new = mutation(request, member, "stock_receipt", receive)
    receipt = StockReceipt.objects.get(pk=pk, business=member.business)
    return JsonResponse({"id": str(pk), "quantity": format(receipt.quantity, "f"),
                         "value": format(receipt.purchase_cost + receipt.landed_cost, "f")}, status=201 if new else 200)


@api(["POST", "GET"])
def sales(request):
    member = require(request, permission="sales")
    if request.method == "GET":
        qs = visible_sales(member).select_related("void_record", "credit").prefetch_related(
            "items", "payments__tender_change",
        ).order_by("-created_at", "id")
        rows, next_offset = page(request, qs)
        return JsonResponse({"sales": [sale_data(s, include_profit=can(member, "reports")) for s in rows], "next_offset": next_offset})
    pk, new = mutation(request, member, "sale", sell)
    return JsonResponse(sale_data(Sale.objects.get(pk=pk, business=member.business, actor=member), include_profit=can(member, "reports")), status=201 if new else 200)


def visible_sales(member):
    qs = Sale.objects.filter(business=member.business)
    if not can(member, "reports"):
        qs = qs.filter(actor=member, business_date=day(member.business))
    return qs


@api(["GET"])
def sale_status(request, key):
    member = require(request, permission="sales")
    record = PostingRequest.objects.filter(business=member.business, actor=member, operation="sale", key=key).first()
    sale = visible_sales(member).filter(pk=record.result_id).first() if record else None
    if sale is None:
        raise PostingError("No confirmed sale in your authorised scope.", 404)
    return JsonResponse(sale_data(sale, include_profit=can(member, "reports")))


@api(["GET"])
def dashboard(request):
    from apps.notifications.models import Notice
    from apps.returns.models import SaleReturn, SaleVoid

    member = require(request)
    today = day(member.business)
    qs = visible_sales(member).filter(business_date=today)
    totals = qs.aggregate(count=Count("pk"), revenue=Sum("total"), cogs=Sum("cogs"))
    products = Product.objects.filter(business=member.business, active=True).order_by("name", "id")
    adjustments = QuantityCorrection.objects.filter(business=member.business, business_date=today)
    returned = SaleReturn.objects.filter(business=member.business, business_date=today)
    voided = SaleVoid.objects.filter(business=member.business, business_date=today)
    if not can(member, "reports"):
        adjustments = adjustments.filter(item__sale__actor=member, item__sale__business_date=today)
        returned = returned.filter(item__sale__actor=member, item__sale__business_date=today)
        voided = voided.filter(sale__actor=member, sale__business_date=today)
    corrected = adjustments.aggregate(revenue=Sum("revenue_reduction"), cost=Sum("cost_restored"))
    return_totals = returned.aggregate(amount=Sum("amount"), cost=Sum("cost"))
    revenue = (totals["revenue"] or ZERO) - (corrected["revenue"] or ZERO) - (return_totals["amount"] or ZERO)
    void_totals = voided.aggregate(amount=Sum("sale__total"), cost=Sum("sale__cogs"))
    revenue -= void_totals["amount"] or ZERO
    recent = list(qs.order_by("-created_at", "id").values("id", "total", "created_at")[:20])
    additions = StockReceipt.objects.filter(business=member.business, business_date=today).values(
        "product_id", "product__name", "product__unit",
    ).annotate(quantity_received=Sum("quantity")).order_by("product__name", "product_id")
    quantities = SaleItem.objects.filter(business=member.business, sale__in=qs).values(
        "product_id", "name", "unit",
    ).annotate(quantity_sold=Sum("quantity")).order_by("name", "product_id")
    adjusted_quantities = {
        row["item__product_id"]: row["qty"] for row in adjustments.values("item__product_id").annotate(
            qty=Sum("quantity_restored"),
        )
    }
    for row in returned.values("item__product_id").annotate(qty=Sum("quantity")):
        product_id = row["item__product_id"]
        adjusted_quantities[product_id] = adjusted_quantities.get(product_id, ZERO) + row["qty"]
    for row in SaleItem.objects.filter(sale__void_record__in=voided).values("product_id").annotate(qty=Sum("quantity")):
        product_id = row["product_id"]
        adjusted_quantities[product_id] = adjusted_quantities.get(product_id, ZERO) + row["qty"]
    sales_by_product = {
        row["product_id"]: {"product_id": row["product_id"], "name": row["name"], "unit": row["unit"],
                            "quantity": row["quantity_sold"]} for row in quantities
    }
    for p in Product.objects.filter(business=member.business, id__in=adjusted_quantities):
        entry = sales_by_product.setdefault(p.id, {"product_id": p.id, "name": p.name, "unit": p.unit, "quantity": ZERO})
        entry["quantity"] -= adjusted_quantities[p.id]
    sales_count = max(0, totals["count"] - voided.filter(sale__in=qs).count())
    result = {
        "business_date": today, "currency": member.business.currency, "sales_count": sales_count,
        "unread_count": Notice.objects.filter(business=member.business, recipient=member, read_at__isnull=True).count(),
        "revenue": format(revenue, "f"), "recent_sales": recent,
        "products": [product_data(p, include_cost=can(member, "inventory")) for p in products[:100]],
        "additions_today": [
            {"product_id": row["product_id"], "name": row["product__name"], "unit": row["product__unit"],
             "quantity": format(row["quantity_received"], "f")} for row in additions
        ],
        "quantities_sold": list(sales_by_product.values()),
    }
    if can(member, "reports"):
        cogs = (totals["cogs"] or ZERO) - (corrected["cost"] or ZERO) - (return_totals["cost"] or ZERO) - (void_totals["cost"] or ZERO)
        result.update(cogs=format(cogs, "f"), gross_profit=format(revenue - cogs, "f"),
                      inventory_value=format(Product.objects.filter(business=member.business).aggregate(v=Sum("carrying_value"))["v"] or ZERO, "f"))
    return JsonResponse(result)


@api(["GET"])
def journals(request):
    member = require(request, permission="reports")
    qs = Journal.objects.filter(business=member.business, sealed=True).prefetch_related("lines__account").order_by("-created_at", "id")
    rows, next_offset = page(request, qs)
    return JsonResponse({"journals": [{
        "id": str(j.id), "source": j.source, "source_id": str(j.source_id), "business_date": j.business_date,
        "lines": [{"account": line.account.code, "debit": format(line.debit, "f"), "credit": format(line.credit, "f")}
                  for line in j.lines.all()],
    } for j in rows], "next_offset": next_offset})


@api(["POST", "GET"])
def corrections(request):
    member = require(request, permission="corrections", recent=request.method == "POST")
    qs = QuantityCorrection.objects.filter(business=member.business).select_related("item__sale")
    if request.method == "POST":
        pk, new = mutation(request, member, "quantity_correction", correct_quantity)
        return JsonResponse(correction_data(qs.get(pk=pk)), status=201 if new else 200)
    rows, next_offset = page(request, qs.order_by("-created_at", "id"))
    return JsonResponse({"corrections": [correction_data(row) for row in rows], "next_offset": next_offset})
