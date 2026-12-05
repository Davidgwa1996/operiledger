from fractions import Fraction

from apps.accounts.access import can
from apps.catalog.services import product_for_update
from apps.catalog.units import base_quantity
from apps.ledger.models import Movement, Observation, PurchaseBatch, StockAdjustment
from apps.ledger.posting import (
    PostingError,
    cash_round,
    cost_of_sale,
    fields,
    identifier,
    label,
    line_amount,
    money,
    post,
    validate_stock_capacity,
    value,
)

from .services import purchase_values, receive


def observe(context, data):
    fields(data, ["product_id", "quantity"], ["unit_id", "note"])
    product = product_for_update(context, data["product_id"])
    if not product.tracks_stock:
        raise PostingError("Select an inventory-tracked product.")
    count = base_quantity(product, data["quantity"], data.get("unit_id"), allow_zero=True)
    return Observation.objects.create(**context, product=product, counted=count, book_quantity=product.available,
                                      note=label(data.get("note", ""), "note", 240, optional=True)).id


def adjust(context, data):
    from apps.reports.controls import assert_open
    assert_open(context["business"], [context["business_date"]])
    fields(data, ["product_id", "kind", "quantity", "reason"], ["observation_id", "unit_cost", "unit_id"])
    if not can(context["actor"], "inventory"):
        raise PostingError("Stock management permission is required.", 403)
    product = product_for_update(context, data["product_id"])
    qty = base_quantity(product, data["quantity"], data.get("unit_id"))
    kind = data["kind"]
    if not product.tracks_stock or kind not in ("gain", "loss", "damage", "leakage", "expiry"):
        raise PostingError("Select a valid stock adjustment.")
    if kind == "gain":
        delta = qty
        unit_cost = value(data.get("unit_cost"), "documented unit cost", 4, 14)
        amount = line_amount(unit_cost, qty)
    else:
        if "unit_cost" in data:
            raise PostingError("Loss valuation uses posted carrying cost.")
        delta = -qty
        amount = -cost_of_sale(product, qty)
    observation = None
    if "observation_id" in data:
        observation = Observation.objects.filter(pk=identifier(data["observation_id"], "observation"),
            product=product, business=context["business"]).first()
        if not observation:
            raise PostingError("Observation unavailable.", 404)
        if StockAdjustment.objects.filter(observation=observation).exists() or Movement.objects.filter(
            product=product, created_at__gt=observation.created_at,
        ).exists() or observation.counted - product.available != delta:
            raise PostingError("This observation requires a fresh stock count.", 409)
    product.available += delta
    validate_stock_capacity(product)
    product.carrying_value = cash_round(product.carrying_value + amount)
    product.save(update_fields=["available", "carrying_value"])
    adjustment = StockAdjustment.objects.create(**context, kind=kind, reason=label(data["reason"], "reason", 240),
        product=product, quantity_delta=delta, value_delta=amount, observation=observation)
    Movement.objects.create(**context, product=product, adjustment=adjustment, quantity_delta=delta, value_delta=amount, reason=kind)
    if amount:
        post(context, "stock_adjustment", adjustment.id, [("inventory", amount),
             ("inventory_gain" if kind == "gain" else "stock_loss", -amount)])
    return adjustment.id


def receive_batch(context, data):
    fields(data, ["reference", "items", "shared_cost"], ["description", "purchase_date"])
    rows = data["items"]
    if not isinstance(rows, list) or not 2 <= len(rows) <= 50:
        raise PostingError("A shared delivery requires 2–50 distinct product lines.")
    shared = money(data["shared_cost"], "shared acquisition cost", allow_zero=True)
    amounts = {}
    for row in rows:
        fields(row, ["product_id", "quantity", "purchase_cost"], ["unit_id", "supplier_invoice", "purchase_discount"])
        product = str(identifier(row["product_id"], "product"))
        if product != row["product_id"] or product in amounts:
            raise PostingError("Supply each product exactly once using its canonical identifier.")
        amounts[product], _ = purchase_values(row)
    total = sum(amounts.values())
    cents = int(shared * 100)
    exact = {key: Fraction(amount) * cents / Fraction(total) for key, amount in amounts.items()}
    allocated = {key: fraction.numerator // fraction.denominator for key, fraction in exact.items()}
    residual = cents - sum(allocated.values())
    for key in sorted(amounts, key=lambda k: (allocated[k] - exact[k], k))[:residual]:
        allocated[key] += 1
    batch = PurchaseBatch.objects.create(**context, reference=label(data["reference"], "reference", 100), shared_cost=shared)
    description = label(data.get("description", "Shared inbound acquisition cost"), "charge description", 100)
    for row in rows:
        n = allocated[row["product_id"]]
        payload = {**row, "kind": "purchase", "reference": batch.reference,
            "charges": [{"description": description, "amount": f"{n // 100}.{n % 100:02d}"}] if n else []}
        if "purchase_date" in data:
            payload["purchase_date"] = data["purchase_date"]
        receive(context, payload, batch=batch)
    return batch.id
