from collections import defaultdict, deque
from decimal import Decimal, localcontext
from fractions import Fraction

from django.db.models import Q

from apps.ledger.models import Unit, UnitConversion
from apps.ledger.posting import MAX_QUANTITY, PostingError, fields, identifier, label, value

DEFAULT_UNITS = [
    ("litres", "l", "volume"), ("millilitres", "ml", "volume"),
    ("kilograms", "kg", "mass"), ("grams", "g", "mass"), ("tonnes", "t", "mass"),
    ("pieces", "pcs", "count"), ("units", "unit", "count"),
    ("boxes", "box", "packaging"), ("cartons", "ctn", "packaging"), ("bags", "bag", "packaging"),
    ("metres", "m", "length"), ("hours", "h", "time"), ("sessions", "session", "sessions"),
]


def seed(business):
    Unit.objects.bulk_create([Unit(business=business, name=name, symbol=symbol, dimension=dimension)
                              for name, symbol, dimension in DEFAULT_UNITS], ignore_conflicts=True)
    by_name = {u.name: u for u in Unit.objects.filter(business=business)}
    specs = [("litres", "millilitres", 1000), ("kilograms", "grams", 1000), ("tonnes", "kilograms", 1000)]
    UnitConversion.objects.bulk_create([
        UnitConversion(business=business, source=by_name[a], destination=by_name[b], factor=ratio) for a, b, ratio in specs
    ], ignore_conflicts=True)


def resolve(business, raw):
    name = label(raw, "unit", 40).casefold()
    existing = Unit.objects.filter(Q(name=name) | Q(symbol=name), business=business).first()
    if existing:
        return existing
    if not Unit.objects.filter(business=business).exists():
        seed(business)
        existing = Unit.objects.filter(Q(name=name) | Q(symbol=name), business=business).first()
        if existing:
            return existing
    symbol = name[:24]
    if Unit.objects.filter(business=business, symbol=symbol).exists():
        raise PostingError("Define this unit with a unique symbol first.")
    return Unit.objects.create(business=business, name=name, symbol=symbol, dimension="custom")


def unit(context, payload):
    fields(payload, ["name", "symbol", "dimension"])
    name = label(payload["name"], "unit name", 40).casefold()
    symbol = label(payload["symbol"], "symbol", 24).casefold()
    dimension = label(payload["dimension"], "dimension", 32).casefold()
    if Unit.objects.filter(Q(name__in=[name, symbol]) | Q(symbol__in=[name, symbol]), business=context["business"]).exists():
        raise PostingError("A unit with this name or symbol already exists.", 409)
    return Unit.objects.create(business=context["business"], name=name, symbol=symbol, dimension=dimension).id


def ratio(business, source_id, dest_id):
    graph = defaultdict(list)
    for src, dst, factor in UnitConversion.objects.filter(business=business).values_list("source_id", "destination_id", "factor"):
        factor = Fraction(factor)
        graph[src].append((dst, factor))
        graph[dst].append((src, 1 / factor))
    queue = deque([(source_id, Fraction(1))])
    seen = {source_id}
    while queue:
        current, factor = queue.popleft()
        if current == dest_id:
            return factor
        for neighbor, edge in graph[current]:
            if neighbor not in seen:
                seen.add(neighbor)
                queue.append((neighbor, factor * edge))
    return None


def conversion(context, payload):
    fields(payload, ["from_id", "to_id", "factor"])
    business = context["business"]
    src, dst = [identifier(payload[k], "unit") for k in ("from_id", "to_id")]
    units = dict(Unit.objects.filter(business=business, id__in=[src, dst]).values_list("id", "dimension"))
    if src == dst or len(units) != 2 or units[src] != units[dst]:
        raise PostingError("Choose distinct units belonging to the same measurement dimension.")
    factor = value(payload["factor"], "conversion factor", 12, 12)
    existing = ratio(business, src, dst)
    if existing is not None:
        raise PostingError("A conversion already exists between these units.", 409)
    return UnitConversion.objects.create(business=business, source_id=src, destination_id=dst, factor=factor).id


def base_quantity(product, raw, unit_id=None, allow_zero=False):
    if unit_id is None or identifier(unit_id, "unit") == product.unit_definition_id:
        return value(raw, "quantity", product.quantity_precision, 12, allow_zero)
    source = identifier(unit_id, "unit")
    factor = ratio(product.business_id, source, product.unit_definition_id)
    if factor is None:
        raise PostingError("No validated conversion exists to the product's base unit.")
    qty = Fraction(value(raw, "quantity", 6, 12, allow_zero)) * factor
    scale = 10 ** product.quantity_precision
    scaled = qty * scale
    if scaled.denominator != 1 or qty > MAX_QUANTITY:
        raise PostingError("Converted quantity exceeds the allowed range or precision.")
    with localcontext() as ctx:
        ctx.prec = 32
        return Decimal(scaled.numerator) / Decimal(scale)
