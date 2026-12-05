from decimal import localcontext

from django.apps import apps
from django.db.models import Sum

from apps.accounts.access import can
from apps.ledger.models import Movement, Product, QuantityCorrection, SaleItem
from apps.ledger.posting import (
    ZERO,
    PostingError,
    cash_round,
    fields,
    identifier,
    label,
    post,
    retained_revenue,
    validate_stock_capacity,
    value,
)


def correct_quantity(context, payload):
    fields(payload, ["sale_id", "product_id", "corrected_quantity", "reason", "stock_status"])
    if not can(context["actor"], "corrections"):
        raise PostingError("You do not have permission to correct sales.", 403)
    if payload["stock_status"] != "never_delivered":
        raise PostingError("This correction requires confirmation that the recorded excess was never delivered.")
    item = SaleItem.objects.select_related("sale").filter(
        business=context["business"], sale_id=identifier(payload["sale_id"], "sale"),
        product_id=identifier(payload["product_id"], "product"),
    ).first()
    if item is None:
        raise PostingError("Sale line unavailable.", 404)
    if hasattr(item.sale, "void_record"):
        raise PostingError("The sale is already void.", 409)
    if QuantityCorrection.objects.filter(item=item).exists():
        raise PostingError("This sale line already has a quantity correction.", 409)
    if item.returns.exists():
        raise PostingError("A returned sale line requires a reviewed adjustment.", 409)
    product = Product.objects.select_for_update().get(id=item.product_id, business=context["business"])
    qty = value(payload["corrected_quantity"], "corrected quantity", product.quantity_precision, 12, allow_zero=True)
    if qty >= item.quantity:
        raise PostingError("Corrected quantity must be smaller than the recorded quantity.")
    payments = list(item.sale.payments.all()[:2])
    if len(payments) != 1 or payments[0].amount != item.sale.total:
        raise PostingError("This correction requires a fully reported single-tender sale.", 409)
    payment = payments[0]
    with localcontext() as ctx:
        ctx.prec = 64
        reduction = item.total - retained_revenue(item, qty)
        restored_cost = item.cogs - cash_round(item.cogs * qty / item.quantity)
    if reduction <= 0:
        raise PostingError("Corrected amount must change the posted total.")
    already_adjusted = payment.quantity_corrections.aggregate(v=Sum("revenue_reduction"))["v"] or ZERO
    verified = ZERO
    if apps.is_installed("apps.reconciliation"):
        from apps.reconciliation.services import matched
        verified = matched(payment)
    if reduction > payment.amount - already_adjusted - verified:
        raise PostingError("Verified money requires a separate authorised settlement adjustment.", 409)
    corrected = QuantityCorrection.objects.create(
        **context, item=item, payment=payment, reason=label(payload["reason"], "reason", 240),
        corrected_quantity=qty, quantity_restored=item.quantity - qty, revenue_reduction=reduction,
        cost_restored=restored_cost,
    )
    if product.tracks_stock:
        product.available += corrected.quantity_restored
        validate_stock_capacity(product)
        product.carrying_value = cash_round(product.carrying_value + restored_cost)
        product.save(update_fields=["available", "carrying_value"])
        Movement.objects.create(
            **context, correction=corrected, product=product, quantity_delta=corrected.quantity_restored,
            value_delta=restored_cost, reason="quantity_correction",
        )
    post(context, "quantity_correction", corrected.id, [
        ("revenue", reduction), ("clearing", -reduction),
        ("inventory", restored_cost), ("cogs", -restored_cost),
    ])
    return corrected.id


def correction_data(row):
    return {"id": str(row.id), "sale_id": str(row.item.sale_id), "product_id": str(row.item.product_id),
            "original_quantity": str(row.item.quantity), "corrected_quantity": str(row.corrected_quantity),
            "quantity_restored": str(row.quantity_restored), "revenue_reduction": str(row.revenue_reduction),
            "cost_restored": str(row.cost_restored), "original_date": row.item.sale.business_date,
            "business_date": row.business_date, "reason": row.reason}
