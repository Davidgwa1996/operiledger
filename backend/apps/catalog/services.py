from decimal import localcontext

from apps.ledger.models import PostingAudit, PriceChange, Product
from apps.ledger.posting import PostingError, fields, identifier, label, value

from .units import resolve


def product_for_update(context, product_id):
    product = Product.objects.select_for_update().filter(
        business=context["business"], id=identifier(product_id, "product"), active=True,
    ).first()
    if product is None:
        raise PostingError("Product unavailable.", 404)
    return product


def create_product(context, payload):
    fields(payload, ["sku", "name", "unit", "price"], ["quantity_precision", "tracks_stock", "barcode", "reorder_threshold", "initial_stock"])
    sku = label(payload["sku"], "SKU", 64).upper()
    precision = payload.get("quantity_precision", 3)
    tracked = payload.get("tracks_stock", True)
    if type(precision) is not int or not 0 <= precision <= 6 or type(tracked) is not bool:
        raise PostingError("Choose a quantity precision from 0 to 6 and a valid tracking mode.")
    if Product.objects.filter(business=context["business"], sku=sku).exists():
        raise PostingError("This SKU is already in use.", 409)
    unit = resolve(context["business"], payload["unit"])
    barcode = label(payload.get("barcode", ""), "barcode", 64, optional=True)
    if barcode and Product.objects.filter(business=context["business"], barcode=barcode).exists():
        raise PostingError("This barcode is already assigned.", 409)
    threshold = value(payload["reorder_threshold"], "reorder threshold", precision, 12, True) if payload.get("reorder_threshold") is not None else None
    if threshold is not None and not tracked:
        raise PostingError("Stock thresholds require a tracked item.")
    product = Product.objects.create(
        business=context["business"], sku=sku, name=label(payload["name"], "name", 120),
        unit=unit.name, unit_definition=unit, barcode=barcode, reorder_threshold=threshold,
        price=value(payload["price"], "price", 4, 14),
        quantity_precision=precision, tracks_stock=tracked,
    )
    PriceChange.objects.create(**context, product=product, version=1, price=product.price)
    if "initial_stock" in payload:
        from apps.inventory.services import receive

        stock = payload["initial_stock"]
        fields(stock, ["quantity", "purchase_unit_price", "kind"], ["charges", "kilograms_per_bag", "purchase_discount", "reference", "purchase_date"])
        receive(context, {**stock, "product_id": str(product.id)})
    return product.id


def update_product(context, payload):
    fields(payload, ["product_id"], ["name", "active", "barcode", "reorder_threshold", "tank_capacity"])
    if len(payload) < 2:
        raise PostingError("Specify a field to update.")
    product = Product.objects.select_for_update().filter(business=context["business"], pk=identifier(payload["product_id"], "product")).first()
    if product is None:
        raise PostingError("Product unavailable.", 404)
    if "name" in payload:
        product.name = label(payload["name"], "name", 120)
    if "barcode" in payload:
        product.barcode = label(payload["barcode"], "barcode", 64, optional=True)
        if product.barcode and Product.objects.filter(business=context["business"], barcode=product.barcode).exclude(id=product.id).exists():
            raise PostingError("This barcode is already assigned.", 409)
    if "active" in payload:
        if type(payload["active"]) is not bool or (not payload["active"] and product.available):
            raise PostingError("Archiving requires zero remaining stock.")
        product.active = payload["active"]
    if "reorder_threshold" in payload:
        threshold = payload["reorder_threshold"]
        if threshold is not None and not product.tracks_stock:
            raise PostingError("Stock thresholds require a tracked item.")
        product.reorder_threshold = value(threshold, "reorder threshold", product.quantity_precision, 12, True) if threshold is not None else None
    if "tank_capacity" in payload:
        raw = payload["tank_capacity"]
        cap = value(raw, "tank capacity", product.quantity_precision, 12) if raw is not None else None
        if cap is not None and (not product.tracks_stock or not product.unit_definition_id
                                or product.unit_definition.dimension != "volume" or cap < product.available):
            raise PostingError("Tank capacity requires a volume unit and must cover the current stock.")
        product.tank_capacity = cap
    product.save(update_fields=sorted(set(payload) - {"product_id"}))
    return PostingAudit.objects.create(**context, action="catalog_updated", target=product.id).id


def change_price(context, payload):
    fields(payload, ["product_id", "price", "price_version"])
    product = product_for_update(context, payload["product_id"])
    if type(payload["price_version"]) is not int or product.price_version != payload["price_version"]:
        raise PostingError("Price changed. Refresh and confirm the new price.", 409)
    product.price = value(payload["price"], "price", 4, 14)
    product.price_version += 1
    product.save(update_fields=["price", "price_version"])
    change = PriceChange.objects.create(**context, product=product, version=product.price_version, price=product.price)
    return change.id


def product_data(product, include_cost=False):
    result = {
        "id": str(product.id), "sku": product.sku, "name": product.name, "unit": product.unit,
        "tracks_stock": product.tracks_stock, "quantity_precision": product.quantity_precision,
        "price": format(product.price, "f"), "price_version": product.price_version,
        "available": format(product.available, "f") if product.tracks_stock else None,
        "unit_id": str(product.unit_definition_id) if product.unit_definition_id else None,
        "barcode": product.barcode, "active": product.active,
        "tank_capacity": str(product.tank_capacity) if product.tank_capacity is not None else None,
        "reorder_threshold": str(product.reorder_threshold) if product.reorder_threshold is not None else None,
        "low_stock": product.reorder_threshold is not None and product.available <= product.reorder_threshold,
    }
    if include_cost:
        with localcontext() as ctx:
            ctx.prec = 64
            result["average_unit_cost"] = (format(product.carrying_value / product.available, ".4f")
                                           if product.tracks_stock and product.available else None)
    return result
