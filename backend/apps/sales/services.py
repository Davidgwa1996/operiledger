from apps.accounts.access import can
from apps.catalog.units import base_quantity
from apps.ledger.models import Movement, Product, ReportedPayment, Sale, SaleItem
from apps.ledger.posting import (
    ZERO,
    PostingError,
    cash_round,
    cost_of_sale,
    fields,
    identifier,
    label,
    line_amount,
    log_event,
    money,
    post,
)


def prepare_items(context, items):
    if not isinstance(items, list) or not 1 <= len(items) <= 100:
        raise PostingError("A sale requires between 1 and 100 product lines.")
    requested = {}
    for row in items:
        fields(row, ["product_id", "quantity", "price_version"], ["unit_id", "discount"])
        product_id = identifier(row["product_id"], "product")
        if product_id in requested:
            raise PostingError("Combine repeated products into a single line.")
        requested[product_id] = row
    products = list(Product.objects.select_for_update().filter(
        business=context["business"], id__in=requested, active=True,
    ).order_by("pk"))
    if len(products) != len(requested):
        raise PostingError("A selected product is unavailable.", 404)
    result = []
    for product in products:
        row = requested[product.id]
        if type(row["price_version"]) is not int or row["price_version"] != product.price_version:
            raise PostingError("Price changed. Refresh and confirm the new price.", 409)
        qty = base_quantity(product, row["quantity"], row.get("unit_id"))
        gross = line_amount(product.price, qty)
        discount = money(row.get("discount", "0"), "line discount", allow_zero=True)
        if discount and not can(context["actor"], "discounts"):
            raise PostingError("Discount authority is required.", 403)
        if discount >= gross:
            raise PostingError("The line discount must be smaller than the gross selling amount.")
        result.append(SaleItem(
            business=context["business"], product=product, name=product.name, unit=product.unit,
            quantity=qty, price=product.price, discount=discount, total=gross-discount, cogs=cost_of_sale(product, qty),
        ))
    return result


def prepare_payments(business, payments):
    if not isinstance(payments, list) or len(payments) > 20:
        raise PostingError("Provide a list of up to 20 payment allocations.")
    result = []
    for row in payments:
        fields(row, ["method", "amount"], ["reference"])
        method = row["method"]
        if method not in ("cash", "bank", "mobile_money", "card"):
            raise PostingError("Unsupported payment method.")
        ref = label(row.get("reference", ""), "payment reference", 100, optional=method == "cash")
        result.append(ReportedPayment(
            business=business, method=method, amount=money(row["amount"], "payment amount"), reference=ref,
        ))
    return result


def sell(context, payload):
    from apps.sales.credit import authorise_credit, record_credit

    fields(payload, ["items", "payments"], ["note", "customer_id"])
    items = prepare_items(context, payload["items"])
    payments = prepare_payments(context["business"], payload["payments"])
    total = cash_round(sum(item.total for item in items))
    cost = cash_round(sum(item.cogs for item in items))
    reported = sum((payment.amount for payment in payments), ZERO)
    credit = total - reported
    customer = authorise_credit(context, payload.get("customer_id"), credit)
    sale = Sale.objects.create(
        **context, total=total, cogs=cost, currency=context["business"].currency,
        note=label(payload.get("note", ""), "note", 240, optional=True),
    )
    for item in items:
        item.sale = sale
        item.save(force_insert=True)
        product = item.product
        if product.tracks_stock:
            product.available -= item.quantity
            product.carrying_value -= item.cogs
            product.save(update_fields=["available", "carrying_value"])
            movement = Movement.objects.create(
                **context, product=product, sale_item=item, quantity_delta=-item.quantity,
                value_delta=-item.cogs, reason="sale",
            )
            if product.reorder_threshold is not None and product.available <= product.reorder_threshold < product.available + item.quantity:
                log_event(context, "low_stock", movement.id)
    for payment in payments:
        payment.sale = sale
    ReportedPayment.objects.bulk_create(payments)
    if customer:
        record_credit(context, sale, customer, credit)
    post(context, "sale", sale.id, [("clearing", reported), ("receivable", credit), ("revenue", -total),
                                    ("cogs", cost), ("inventory", -cost)])
    threshold = context["business"].financial_settings.get("large_sale_threshold")
    if threshold and total >= money(threshold, "large sale threshold"):
        log_event(context, "large_sale", sale.id)
    return sale.id


def sale_data(sale, include_profit=False):
    obligation = getattr(sale, "credit", None)
    return {
        "id": str(sale.id), "total": format(sale.total, "f"), "currency": sale.currency,
        "business_date": sale.business_date.isoformat(), "created_at": sale.created_at.isoformat(),
        "voided": hasattr(sale, "void_record"),
        **({"original_gross_profit": format(sale.total - sale.cogs, "f")} if include_profit else {}),
        "credit_at_sale": format(obligation.principal, "f") if obligation else "0.00",
        "credit_due_date": obligation.due_date.isoformat() if obligation else None,
        "items": [{
            "product_id": str(i.product_id), "name": i.name, "unit": i.unit,
            "price": format(i.price, "f"), "quantity": format(i.quantity, "f"), "discount": format(i.discount, "f"), "total": format(i.total, "f"),
        } for i in sale.items.all()],
        "payments": [{
            "id": str(p.id), "method": p.method, "amount": format(p.amount, "f"), "reference": p.reference,
            "status": "reported",
            **({"revised_method": p.tender_change.method, "revised_reference": p.tender_change.reference}
               if hasattr(p, "tender_change") else {}),
        } for p in sale.payments.all()],
    }
