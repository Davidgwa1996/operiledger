from uuid import uuid4

import pytest
from django.db import IntegrityError, transaction
from django.db.models import Sum

from apps.sales.corrections import correct_quantity
from apps.sales.services import sell

from .models import JournalLine, Movement, Product, QuantityCorrection, Sale
from .posting import PostingError
from .test_posting import company, delivery, order, run

pytestmark = pytest.mark.django_db


def test_s_correct_quantity_and_preserve_historical_receipt():
    from apps.catalog.services import change_price, create_product

    owner = company()
    product = str(run(owner, create_product, {"sku": "L", "name": "Fuel", "unit": "litres", "price": "180"}))
    delivery((owner, product), "1000", "150000")
    sale = Sale.objects.get(id=run(owner, sell, order(product, "100", "18000")))
    run(owner, change_price, {"product_id": product, "price_version": 1, "price": "200"})
    delivery((owner, product), "100", "17000")
    key = uuid4()
    data = {"sale_id": str(sale.id), "product_id": product, "corrected_quantity": "80",
            "reason": "20 litres were entered in error and remained in the tank", "stock_status": "never_delivered"}
    pk = run(owner, correct_quantity, data, key)
    correction = QuantityCorrection.objects.get(id=pk)
    assert (correction.revenue_reduction, correction.cost_restored, correction.quantity_restored) == (3600, 3000, 20)
    assert run(owner, correct_quantity, data, key) == pk
    with pytest.raises(PostingError, match="already"):
        run(owner, correct_quantity, data)
    with pytest.raises(IntegrityError), transaction.atomic():
        QuantityCorrection.objects.filter(pk=pk).update(reason="overwrite")
    assert Movement.objects.get(correction=correction).quantity_delta == 20
    sale.refresh_from_db()
    assert sale.total == sale.payments.get().amount == 18000
    assert sale.items.get().quantity == 100
    stock = Product.objects.get(id=product)
    assert stock.available == 1020 and stock.carrying_value == 155000
    for account, amount in {"revenue": -14400, "cogs": 12000, "clearing": 14400, "inventory": 155000}.items():
        totals = JournalLine.objects.filter(business=owner.business, account__code=account).aggregate(d=Sum("debit"), c=Sum("credit"))
        assert totals["d"] - totals["c"] == amount
