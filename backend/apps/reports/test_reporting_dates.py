from datetime import UTC, datetime
from io import StringIO
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.db import transaction

from apps.ledger.models import Sale
from apps.ledger.posting import day
from apps.ledger.test_posting import company, create_product, delivery, order, run, sell
from apps.reconciliation.queries import period_payments
from apps.returns.amendments import change_tender, void_sale

from .views import rows_for


@pytest.mark.django_db(transaction=True)
def test_later_void_and_tender_change_preserve_prior_period():
    member = company()
    with patch("django.utils.timezone.now", return_value=datetime(2026, 12, 1, 10, tzinfo=UTC)):
        first = day(member.business)
        with transaction.atomic():
            sku = str(run(member, create_product, {"sku": "D", "name": "Diesel", "unit": "litres", "price": "180"}))
            delivery((member, sku), "10", "1500")
            sales = [Sale.objects.get(pk=run(member, sell, order(sku, "1", "180"))) for _ in range(2)]
        revised = sales[0].payments.get()
    with patch("django.utils.timezone.now", return_value=datetime(2026, 12, 2, 10, tzinfo=UTC)):
        second = day(member.business)
        with transaction.atomic():
            run(member, change_tender, {"payment_id": str(revised.pk), "method": "bank",
                                        "reference": "TRANSFER-2", "reason": "Bank statement received"})
            run(member, void_sale, {"sale_id": str(sales[1].pk), "reason": "Duplicate",
                                    "kind": "duplicate", "stock_status": "never_delivered"})
    earlier = period_payments(member.business, first, first)
    assert earlier.count() == 2
    assert earlier.get(pk=revised.pk).effective_method == "cash"
    assert earlier.get(pk=revised.pk).effective_reference == ""
    later = period_payments(member.business, first, second)
    assert later.count() == 1
    assert later.get().effective_method == "bank"
    assert later.get().effective_reference == "TRANSFER-2"
    for register in ("employee-sales", "product-sales"):
        assert rows_for(member.business, register, first, first)[1].get()["gross_sales"] == 360
        assert rows_for(member.business, register, first, second)[1].get()["gross_sales"] == 180
    call_command("verify_ledger", stdout=StringIO())
