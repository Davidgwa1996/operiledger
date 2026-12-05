from datetime import timedelta
from uuid import uuid4

import pytest
from django.db.models import Sum

from apps.catalog.services import create_product
from apps.sales.credit import create_customer, repay
from apps.sales.services import sale_data, sell

from .models import CreditObligation, JournalLine, ReportedPayment, Sale
from .posting import PostingError
from .test_posting import company, run


@pytest.mark.django_db
def test_h_credit_sale_partial_payment_limits_and_settlement():
    owner = company()
    product = str(run(owner, create_product, {"sku": "S", "name": "Consultation", "price": "1000",
                                              "unit": "sessions", "tracks_stock": False}))
    customer = str(run(owner, create_customer, {"name": "Synthetic customer", "credit_limit": "1200", "terms_days": 10}))
    payload = {"items": [{"product_id": product, "quantity": "1", "price_version": 1}], "payments": [],
               "customer_id": customer}
    sale = Sale.objects.get(id=run(owner, sell, payload))
    debt = CreditObligation.objects.get(sale=sale)
    assert debt.principal == 1000 and debt.due_date == sale.business_date + timedelta(days=10)
    assert sale_data(sale)["credit_at_sale"] == "1000.00"
    assert not ReportedPayment.objects.exists()
    assert not JournalLine.objects.filter(account__code__in=["cash", "clearing"]).exists()
    with pytest.raises(PostingError, match="limit"):
        run(owner, sell, payload)
    key = uuid4()
    payment = {"obligation_id": str(debt.id), "method": "cash", "amount": "400"}
    assert run(owner, repay, payment, key) == run(owner, repay, payment, key)
    assert ReportedPayment.objects.get().repayment.obligation == debt
    with pytest.raises(PostingError, match="exceeds"):
        run(owner, repay, {**payment, "amount": "601"})
    payload["payments"] = [{"method": "cash", "amount": "500"}]
    second = Sale.objects.get(id=run(owner, sell, payload))
    assert second.credit.principal == 500
    for code, expected in {"receivable": 1100, "clearing": 900, "revenue": -2000, "cash": 0}.items():
        sums = JournalLine.objects.filter(business=owner.business, account__code=code).aggregate(d=Sum("debit"), c=Sum("credit"))
        assert (sums["d"] or 0) - (sums["c"] or 0) == expected
