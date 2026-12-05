"""Explainable management indicators derived from posted historical records."""
from decimal import ROUND_HALF_UP, Decimal
from statistics import median

from django.db.models import Count, Q, Sum

from apps.expenses.models import Expense, ExpenseReclassification
from apps.ledger.models import Movement, Product, Sale
from apps.ledger.posting import ZERO

from .statements import accounts, days_before, profit_and_loss


def trend(current, prior):
    return {"current": current, "previous": prior, "change": current-prior,
            "percent": ((current-prior)/abs(prior)*100).quantize(Decimal(".01")) if prior else None}


def stock_outlook(business, end):
    first = days_before(end, 27)
    demand = Movement.objects.filter(business=business, business_date__range=(first,end), reason="sale").values(
        "product_id").annotate(days=Count("business_date",distinct=True), change=Sum("quantity_delta"))
    by_product = {row["product_id"]: row for row in demand}
    balances = Product.objects.filter(business=business, tracks_stock=True, pricechange__version=1,
        pricechange__business_date__lte=end).values("id", "name", "unit", "reorder_threshold").annotate(
            stock=Sum("movement__quantity_delta", filter=Q(movement__business_date__lte=end), default=ZERO)
        ).order_by("name", "id")
    outlook=[]
    for row in balances:
        demand_row = by_product.get(row["id"])
        stock = row["stock"]
        daily = -demand_row["change"]/28 if demand_row and demand_row["days"]>=7 else None
        threshold = row["reorder_threshold"]
        outlook.append({"product":row["name"], "unit":row["unit"], "available":stock,
            "reorder_threshold":threshold, "below_threshold":threshold is not None and stock<=threshold,
            "days_remaining":(stock/daily).quantize(Decimal(".1")) if daily else None})
    return outlook


def review_amounts(model, business, start, end, field, title):
    # A stable, per-tenant historical baseline, bounded to the most recent 250 examples.
    history = model.objects.filter(business=business,business_date__lt=start,
        business_date__gte=days_before(start, 90)).order_by("-created_at","pk").values_list(field,flat=True)[:250]
    samples=list(history)
    if len(samples)<5:
        return {"sample_size":len(samples),"threshold":None,"records":[]}
    threshold = median(samples)*3
    unusual = model.objects.filter(business=business,business_date__range=(start,end),
        **{field+"__gt":threshold}).order_by("-"+field,"pk").values("id",field,title)[:20]
    return {"sample_size":len(samples),"threshold":threshold,"records":list(unusual)}


def indicators(business, start, end, current):
    prior_end = days_before(start, 1)
    prior = profit_and_loss(accounts(business, prior_end, days_before(prior_end, (end-start).days)) if prior_end < start else [])
    expenses = Expense.objects.filter(business=business, business_date__range=(start,end),
        treatment__in=["operating_expense","selling_expense"])
    by_kind=dict(expenses.values("category__behaviour").annotate(total=Sum("amount")).values_list("category__behaviour","total"))
    changes = ExpenseReclassification.objects.filter(business=business, business_date__range=(start, end))
    for prefix, sign in (("previous_category", -1), ("category", 1)):
        field = prefix + "__behaviour"
        groups = changes.filter(**{prefix + "__treatment__in": ["operating_expense", "selling_expense"]})
        for behaviour, amount in groups.values(field).annotate(total=Sum("expense__amount")).values_list(field, "total"):
            by_kind[behaviour] = by_kind.get(behaviour, ZERO) + sign * amount
    fixed,variable = by_kind.get("fixed",ZERO),by_kind.get("variable",ZERO)
    ambiguous=by_kind.get("mixed",ZERO)+by_kind.get("one_off",ZERO)
    unexplained = current["operating_expenses"]-fixed-variable-ambiguous
    contribution = current["net_revenue"]-current["cogs"]-variable
    possible=current["net_revenue"]>0 and contribution>0 and ambiguous==0 and unexplained==0 and fixed>0
    return {"revenue_trend":trend(current["net_revenue"],prior["net_revenue"]),
        "profit_trend":trend(current["gross_profit"],prior["gross_profit"]),
        "fixed":fixed,"variable":variable,"unclassified_costs":ambiguous+unexplained,
        "break_even_revenue":(fixed*current["net_revenue"]/contribution).quantize(Decimal(".01"),rounding=ROUND_HALF_UP) if possible else None,
        "break_even_basis":"Fixed operating costs divided by observed contribution margin. Requires classified costs and positive revenue and contribution.",
        "inventory":stock_outlook(business,end),
        "inventory_basis":"Closing quantity divided by average daily sales deductions over the last 28 calendar days. Requires sales on seven distinct days. Assumes steady demand and no deliveries.",
        "large_sales":review_amounts(Sale,business,start,end,"total","business_date"),
        "unusual_expenses":review_amounts(Expense,business,start,end,"amount","description"),
        "review_basis":"Amounts above three times the median of up to 250 prior entries in the previous 90 days. Requires five prior entries. Review against supporting records."}
