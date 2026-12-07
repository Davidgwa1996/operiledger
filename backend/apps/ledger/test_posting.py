from decimal import Decimal
from uuid import uuid4

import pytest
from django.db import IntegrityError, connection, transaction

from apps.accounts.models import Membership, User
from apps.business.models import Business
from apps.catalog.services import change_price, create_product
from apps.inventory.services import receive
from apps.sales.services import sale_data, sell

from .models import Journal, JournalLine, Movement, Product, Sale
from .posting import PostingError, event_fields, execute

pytestmark = pytest.mark.django_db


def company():
    user = User.objects.create_user(f"{uuid4()}@ledger.test")
    business = Business.objects.create(owner=user, name="Synthetic test business")
    return Membership.objects.create(business=business, user=user, role="owner", status="approved")


def run(member, action, payload, key=None):
    return execute(member, key or uuid4(), action.__name__, payload, action)[0]


@pytest.fixture
def shop():
    member = company()
    product = run(member, create_product, {"sku": "L", "name": "Liquid", "price": "180", "unit": "litres"})
    return member, str(product)


def delivery(shop, qty, amount, kind="purchase"):
    member, product = shop
    return run(member, receive, {"kind": kind, "quantity": qty, "purchase_cost": amount, "product_id": product})


def order(product, qty, total, version=1):
    return {"items": [{"product_id": product, "quantity": qty, "price_version": version}],
            "payments": [{"method": "cash", "amount": total}]}


def test_a_b_opening_inventory_and_cash_sale(shop):
    member, product = shop
    delivery(shop, "10000", "1500000", kind="opening")
    p = Product.objects.get(id=product)
    assert (p.available, p.carrying_value) == (10000, 1500000)
    sale = Sale.objects.get(id=run(member, sell, order(product, "100", "18000")))
    p.refresh_from_db()
    assert (p.available, p.carrying_value, sale.total, sale.cogs, sale.total - sale.cogs) == (
        9900, 1485000, 18000, 15000, 3000,
    )
    for journal in Journal.objects.all():
        assert journal.sealed
        assert sum(line.debit - line.credit for line in journal.lines.all()) == 0
    assert not JournalLine.objects.filter(account__code="cash").exists()


def test_o_p_weighted_average_and_immutable_historical_price(shop):
    member, product = shop
    delivery(shop, "100", "15000")
    delivery(shop, "100", "17000")
    sale = Sale.objects.get(id=run(member, sell, order(product, "50", "9000")))
    assert sale.cogs == 8000 and sale.total - sale.cogs == 1000
    assert "original_gross_profit" not in sale_data(sale)
    assert sale_data(sale, include_profit=True)["original_gross_profit"] == "1000.00"
    run(member, change_price, {"product_id": product, "price_version": 1, "price": "200"})
    with pytest.raises(PostingError, match="Price changed"):
        run(member, sell, order(product, "1", "180"))
    assert sale.items.get().price == 180
    second = Sale.objects.get(id=run(member, sell, order(product, "150", "30000", version=2)))
    assert second.cogs == 24000
    p = Product.objects.get(id=product)
    assert p.available == p.carrying_value == 0


def test_r_scoped_lookup_and_database_tenant_foreign_key(shop):
    _member, product = shop
    other = company()
    with pytest.raises(PostingError, match="unavailable"):
        delivery((other, product), "10", "40")
    from .models import PriceChange
    with pytest.raises(IntegrityError), transaction.atomic():
        PriceChange.objects.create(**event_fields(other), product_id=product, price=1, version=20)
    assert not Movement.objects.exists()


def test_w_split_tender_clearing_and_retry_mismatch(shop):
    member, product = shop
    run(member, change_price, {"product_id": product, "price_version": 1, "price": "50"})
    delivery(shop, "100", "4500")
    key = uuid4()
    data = order(product, "100", "5000", version=2)
    data["payments"] = [{"method": "cash", "amount": "3000"},
                        {"method": "mobile_money", "amount": "2000", "reference": "SYN-01"}]
    sale = Sale.objects.get(id=run(member, sell, data, key))
    assert {p.method: p.amount for p in sale.payments.all()} == {"cash": 3000, "mobile_money": 2000}
    assert sale.total == sum(p.amount for p in sale.payments.all()) == 5000
    assert "cogs" not in sale_data(sale)
    assert all("cogs" not in item for item in sale_data(sale)["items"])
    assert JournalLine.objects.get(account__code="clearing").debit == 5000
    assert not JournalLine.objects.filter(account__code__in=["cash", "mobile_money"]).exists()
    assert run(member, sell, data, key) == sale.id
    data["note"] = "New contents"
    with pytest.raises(PostingError, match="different request"):
        run(member, sell, data, key)
    assert Sale.objects.count() == 1


def test_empty_unbalanced_and_mutated_postings_rejected(shop):
    member, _product = shop
    with pytest.raises(IntegrityError), transaction.atomic():
        Journal.objects.create(**event_fields(member), source="unexpected", source_id=uuid4())
        with connection.cursor() as cursor:
            cursor.execute("SET CONSTRAINTS ol_check_balance IMMEDIATE")
    delivery(shop, "5", "25")
    journal = Journal.objects.get()
    with pytest.raises(IntegrityError), transaction.atomic():
        JournalLine.objects.filter(journal=journal).update(debit=Decimal("2.00"))
    with pytest.raises(IntegrityError), transaction.atomic():
        JournalLine.objects.create(business=member.business, journal=journal, account=journal.lines.first().account, debit=5)


@pytest.mark.parametrize("invalid", [0.5, "", "-1", "NaN", "Infinity", "1.0001", "1e10", "123456789012345", "0"])
def test_invalid_quantity_cannot_change_state(shop, invalid):
    member, product = shop
    delivery(shop, "10", "40")
    with pytest.raises(PostingError):
        run(member, sell, order(product, invalid, "180"))
    assert not Sale.objects.exists()
    assert Product.objects.get(id=product).available == 10
