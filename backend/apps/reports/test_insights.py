from datetime import timedelta
from decimal import Decimal

import pytest

from apps.expenses import services
from apps.ledger.posting import day
from apps.ledger.test_posting import company, create_product, delivery, order, run, sell

from .insights import indicators, trend
from .statements import statement


@pytest.mark.django_db
def test_forecasts_report_insufficient_history_and_classified_break_even():
    member = company()
    business = member.business
    today = day(business)
    def result():
        return indicators(business, today, today, statement(business, today, today)["profit_loss"])

    empty = result()
    assert empty["break_even_revenue"] is None and not empty["inventory"]
    assert empty["large_sales"] == {"records": [], "sample_size": 0, "threshold": None}
    assert trend(Decimal(20), Decimal(10))["percent"] == 100

    product = str(run(member, create_product, {"sku": "FU", "name":"Liquid", "unit":"litres","price":"180","reorder_threshold":"0"}))
    assert result()["inventory"][0]["below_threshold"] is True
    delivery((member, product), "100", "15000", kind="opening")
    run(member, sell, order(product, "10", "1800"))
    run(member, services.record_expense, {"category_id":str(business.expense_categories.get(name="Rent").pk),
        "amount":"100","funding":"payable","incurred":today.isoformat(),"description":"Daily rent"})
    data = result()
    assert data["break_even_revenue"] == Decimal("600.00")
    assert data["revenue_trend"]["current"] == 1800 and data["profit_trend"]["change"] == 300
    assert data["inventory"][0]["available"] == 90 and data["inventory"][0]["days_remaining"] is None
    later = today + timedelta(days=1)
    assert indicators(business,later,later,statement(business,later,later)["profit_loss"])["revenue_trend"]["previous"] == 1800
