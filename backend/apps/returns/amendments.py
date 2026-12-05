from apps.ledger.models import (
    CreditObligation,
    Movement,
    Product,
    QuantityCorrection,
    ReportedPayment,
    Sale,
    StockAdjustment,
)
from apps.ledger.posting import PostingError, fields, identifier, label, log_event, post, validate_stock_capacity
from apps.reconciliation.services import matched
from apps.sales.services import prepare_payments, sell

from .models import SaleReturn, SaleVoid, TenderChange, VoidRestock
from .services import authorise


def change_tender(context, payload):
    authorise(context)
    fields(payload, ["payment_id", "method", "reason"], ["reference"])
    payment = ReportedPayment.objects.filter(business=context["business"], id=identifier(payload["payment_id"], "payment")).first()
    if payment is None:
        raise PostingError("Payment unavailable.", 404)
    if payment.sale_id and SaleVoid.objects.filter(sale_id=payment.sale_id).exists():
        raise PostingError("A cancelled payment cannot be reclassified.", 409)
    if matched(payment) or TenderChange.objects.filter(payment=payment).exists() or hasattr(payment, "timing"):
        raise PostingError("Correct any existing settlement or allocation before changing this reported tender.", 409)
    revised, = prepare_payments(context["business"], [{"method": payload["method"], "amount": str(payment.amount),
        "reference": payload.get("reference", "")}])
    if payment.method == revised.method and payment.reference == revised.reference:
        raise PostingError("The revised tender matches the original.")
    return TenderChange.objects.create(**context, payment=payment, method=revised.method, reference=revised.reference,
                                       reason=label(payload["reason"], "reason", 240)).id


def void_sale(context, payload):
    authorise(context)
    fields(payload, ["sale_id", "reason", "kind", "stock_status"], ["replacement"])
    kind = payload["kind"]
    if kind not in ("duplicate", "wrong_product") or (kind == "wrong_product") != ("replacement" in payload):
        raise PostingError("A wrong-product correction requires one replacement sale. A duplicate requires none.")
    if payload["stock_status"] != "never_delivered":
        raise PostingError("Confirm the cancelled units never left official stock.")
    sale = Sale.objects.filter(business=context["business"], id=identifier(payload["sale_id"], "sale")).first()
    if sale is None:
        raise PostingError("Sale unavailable.", 404)
    payments = list(sale.payments.all())
    if (SaleVoid.objects.filter(sale=sale).exists() or CreditObligation.objects.filter(sale=sale).exists()
            or SaleReturn.objects.filter(item__sale=sale).exists() or QuantityCorrection.objects.filter(item__sale=sale).exists()
            or any(matched(payment) for payment in payments)):
        raise PostingError("Credit, verified, returned or previously adjusted sales require separate review.", 409)
    reason = label(payload["reason"], "reason", 240)
    items = list(sale.items.order_by("product_id"))
    if kind == "wrong_product":
        replacement = payload["replacement"]
        fields(replacement, ["items", "payments"], ["note"])
        if not isinstance(replacement["items"], list) or not all(isinstance(row, dict) for row in replacement["items"]):
            raise PostingError("Provide replacement sale lines.")
        originals = {item.product_id for item in items}
        proposed = {identifier(row.get("product_id"), "product") for row in replacement["items"]}
        if originals == proposed:
            raise PostingError("A wrong-product replacement must change the selected products.")
    restores = []
    for item in items:
        product = Product.objects.select_for_update().get(pk=item.product_id, business=context["business"])
        if product.tracks_stock:
            product.available += item.quantity
            product.carrying_value += item.cogs
            validate_stock_capacity(product)
            product.save(update_fields=["available", "carrying_value"])
            adjustment = StockAdjustment.objects.create(**context, product=product, kind="sale_void",
                reason=reason, quantity_delta=item.quantity, value_delta=item.cogs)
            Movement.objects.create(**context, product=product, adjustment=adjustment, reason="sale_void",
                                    quantity_delta=item.quantity, value_delta=item.cogs)
            restores.append((item, adjustment))
    replacement_id = None
    if kind == "wrong_product":
        replacement_id = sell(context, replacement)
        log_event(context, "replacement_sale", replacement_id)
    row = SaleVoid.objects.create(**context, sale=sale, replacement_id=replacement_id, reason=reason, kind=kind)
    VoidRestock.objects.bulk_create([VoidRestock(**context, void=row, item=item, adjustment=adjustment)
                                     for item, adjustment in restores])
    post(context, "sale_void", row.id, [("revenue", sale.total), ("clearing", -sale.total),
         ("inventory", sale.cogs), ("cogs", -sale.cogs)])
    return row.id
