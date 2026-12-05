from apps.catalog.services import product_for_update
from apps.catalog.units import base_quantity
from apps.expenses.models import LandedCharge
from apps.expenses.services import as_date
from apps.ledger.models import Movement, StockReceipt
from apps.ledger.posting import ZERO, PostingError, cash_round, fields, label, money, post, validate_stock_capacity


def purchase_values(payload):
    gross = money(payload["purchase_cost"], "purchase cost")
    discount = money(payload.get("purchase_discount", "0"), "purchase discount", allow_zero=True)
    if discount >= gross:
        raise PostingError("The purchase discount must be smaller than the original purchase amount.")
    return gross - discount, discount


def receive(context, payload, batch=None):
    fields(payload, ["product_id", "quantity", "purchase_cost", "kind"],
           ["landed_cost", "charges", "reference", "note", "supplier_invoice", "unit_id", "purchase_date", "purchase_discount"])
    product = product_for_update(context, payload["product_id"])
    kind = payload["kind"]
    if kind not in ("opening", "purchase") or not product.tracks_stock:
        raise PostingError("Stock receipts require a tracked item and a valid receipt type.")
    if kind == "opening" and Movement.objects.filter(product=product).exists():
        raise PostingError("Opening stock can only be posted before the first movement.", 409)
    qty = base_quantity(product, payload["quantity"], payload.get("unit_id"))
    purchase_date = as_date(payload["purchase_date"]) if "purchase_date" in payload else context["business_date"]
    if purchase_date > context["business_date"]:
        raise PostingError("Purchase date must be on or before receipt.")
    purchase, discount = purchase_values(payload)
    charges = []
    if "charges" in payload:
        if "landed_cost" in payload or not isinstance(payload["charges"], list) or len(payload["charges"]) > 40:
            raise PostingError("Provide up to 40 itemised charges, or one final landed cost.")
        for charge in payload["charges"]:
            fields(charge, ["description", "amount"])
            charges.append((label(charge["description"], "acquisition charge", 100), money(charge["amount"], "charge")))
        landed = cash_round(sum((amount for _, amount in charges), ZERO))
    else:
        landed = money(payload.get("landed_cost", "0"), "landed cost", allow_zero=True)
        if landed:
            charges.append(("Finalised acquisition costs", landed))
    amount = cash_round(purchase + landed)
    product.carrying_value = cash_round(product.carrying_value + amount)
    product.available += qty
    validate_stock_capacity(product)
    product.save(update_fields=["available", "carrying_value"])
    receipt = StockReceipt.objects.create(
        **context, product=product, kind=kind, quantity=qty, purchase_cost=purchase, purchase_discount=discount, landed_cost=landed,
        batch=batch, purchase_date=purchase_date,
        reference=label(payload.get("reference", ""), "reference", 100, optional=True),
        note=label(payload.get("note", ""), "note", 240, optional=True),
    )
    LandedCharge.objects.bulk_create([LandedCharge(business=context["business"], receipt=receipt,
        description=description, amount=amount) for description, amount in charges])
    Movement.objects.create(**context, product=product, receipt=receipt, quantity_delta=qty, value_delta=amount, reason=kind)
    post(context, kind, receipt.id, [("inventory", amount), ("opening_equity" if kind == "opening" else "payable", -amount)])
    if "supplier_invoice" in payload:
        from apps.reconciliation.suppliers import create_invoice
        invoice = payload["supplier_invoice"]
        fields(invoice, ["supplier_id", "reference", "due_date"], ["issued_date", "amount"])
        create_invoice(context, {**invoice, "receipt_id": str(receipt.id)})
    return receipt.id
