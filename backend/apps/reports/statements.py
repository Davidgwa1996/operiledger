from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Sum

from apps.expenses.services import as_date
from apps.ledger.models import JournalLine
from apps.ledger.posting import ZERO, PostingError, day


def days_before(value, count):
    return date.fromordinal(max(1, value.toordinal() - count))


def dates(params, business):
    today = day(business)
    start = as_date(params.get("start", today.isoformat()))
    end = as_date(params.get("end", today.isoformat()))
    if start > end or (end - start) > timedelta(days=3660):
        raise PostingError("Use an ordered reporting period of up to ten years.")
    return start, end


def accounts(business, end, start=None):
    lines = JournalLine.objects.filter(business=business, journal__business_date__lte=end, journal__sealed=True)
    if start:
        lines = lines.filter(journal__business_date__gte=start)
    summed = lines.values("account__code", "account__name", "account__category").annotate(
        debit=Sum("debit"), credit=Sum("credit")).order_by("account__code")
    return [{"code": row["account__code"], "name": row["account__name"], "category": row["account__category"],
             "debit": row["debit"], "credit": row["credit"], "balance": row["debit"] - row["credit"]} for row in summed]


def profit_and_loss(period):
    sums = {a["code"]: a["balance"] for a in period}
    revenue = -sums.get("revenue", ZERO)
    cogs = sums.get("cogs", ZERO)
    gross = revenue - cogs
    losses = sums.get("stock_loss", ZERO)
    inventory_gains = -sums.get("inventory_gain", ZERO)
    variance = sums.get("purchase_return_variance", ZERO)
    overhead = sums.get("operating_expense", ZERO) + sums.get("selling_expense", ZERO) + losses + variance
    operating = gross + inventory_gains - overhead
    finance = sums.get("finance_expense", ZERO)
    tax = sums.get("tax_expense", ZERO)
    return {"net_revenue": revenue, "cogs": cogs, "gross_profit": gross, "operating_expenses": overhead,
        "stock_losses": losses, "inventory_count_gains": inventory_gains, "purchase_return_variance": variance,
        "operating_profit": operating, "finance_expense": finance, "tax_expense": tax,
        "before_tax": operating-finance, "after_tax": operating-finance-tax,
        "gross_margin_percent": (gross/revenue*100).quantize(Decimal(".01")) if revenue else None,
        "operating_margin_percent": (operating/revenue*100).quantize(Decimal(".01")) if revenue else None}


def statement(business, start, end):
    from apps.reconciliation.models import MoneyAccount
    period = accounts(business, end, start)
    cumulative = accounts(business, end)
    balances = {}
    for a in cumulative:
        balances[a["category"]] = balances.get(a["category"], ZERO) + a["balance"]
    money_codes = set(MoneyAccount.objects.filter(business=business).values_list("ledger_account__code", flat=True))
    money_codes.update(["cash", "bank", "card", "mobile_money"])
    return {
        "business": business.name, "currency": business.currency, "start": start, "end": end,
        "basis": "Posted business dates; moving weighted average; verified money accounts exclude clearing.",
        "profit_loss": profit_and_loss(period), "trial_balance": cumulative,
        "cash_movements": [a for a in period if a["code"] in money_codes],
        "balance_sheet": {"assets": balances.get("asset", ZERO), "liabilities": -balances.get("liability", ZERO),
            "contributed_equity": -balances.get("equity", ZERO),
            "retained_result": -balances.get("income", ZERO)-balances.get("expense", ZERO)},
    }
