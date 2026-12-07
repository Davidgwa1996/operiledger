from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction

from apps.catalog.services import create_product, update_product
from apps.catalog.units import conversion, unit
from apps.expenses.models import LandedCharge
from apps.ledger.models import Movement, Product, PurchaseBatch, Unit
from apps.ledger.posting import PostingError
from apps.ledger.test_posting import company, order, run
from apps.sales.services import sell

from .controls import adjust, observe, receive_batch
from .services import receive

pytestmark = pytest.mark.django_db


def test_convert_units_archive_then_search_and_reject_incompatible_units():
    owner = company()
    product = str(run(owner, create_product, {"name": "Measuring oil", "sku": "L", "price": "10",
                      "unit": "litres", "quantity_precision": 3, "barcode": "123", "reorder_threshold": "2"}))
    ml = Unit.objects.get(business=owner.business, name="millilitres")
    kg = Unit.objects.get(business=owner.business, name="kilograms")
    litre = Unit.objects.get(business=owner.business, name="litres")
    measure = run(owner, unit, {"name": "jug", "symbol": "jug", "dimension": "volume"})
    run(owner, conversion, {"from_id": str(measure), "to_id": str(litre.id), "factor": "2.5"})
    with pytest.raises(PostingError):
        run(owner, conversion, {"from_id": str(ml.id), "to_id": str(kg.id), "factor": "1"})
    run(owner, receive, {"product_id": product, "kind": "opening", "quantity": "2000", "unit_id": str(ml.id), "purchase_cost": "12"})
    assert Product.objects.get(pk=product).available == 2
    with pytest.raises(PostingError):
        run(owner, update_product, {"product_id": product, "active": False})
    sale = order(product, "2000", "20")
    sale["items"][0]["unit_id"] = str(ml.id)
    run(owner, sell, sale)
    run(owner, update_product, {"product_id": product, "active": False})
    assert not Product.objects.get(pk=product).active
    assert Movement.objects.filter(product_id=product).count() == 2
    with pytest.raises(PostingError):
        run(owner, sell, sale)


def test_stock_observation_has_no_posting_and_adjustment_uses_carrying_cost():
    owner = company()
    p = str(run(owner, create_product, {"sku": "D", "name": "Diesel", "unit": "litres", "price": "180"}))
    run(owner, receive, {"kind": "purchase", "product_id": p, "quantity": "100", "purchase_cost": "15000"})
    observation = str(run(owner, observe, {"product_id": p, "quantity": "95", "note": "Physical count"}))
    assert Product.objects.get(id=p).available == 100
    data = {"product_id": p, "quantity": "5", "kind": "loss", "observation_id": observation, "reason": "Leakage verified"}
    run(owner, adjust, data)
    row = Product.objects.get(pk=p)
    assert row.available == 95 and row.carrying_value == 14250
    with pytest.raises(PostingError):
        run(owner, adjust, data)
    run(owner, adjust, {"product_id": p, "quantity": "1", "kind": "gain", "unit_cost": "150", "reason": "Validated stock gain"})
    row.refresh_from_db()
    assert row.available == 96 and row.carrying_value == 14400


def test_relative_purchase_value_shared_cost_allocates_last_cent_once():
    owner = company()
    rows = []
    for n in range(3):
        prod = run(owner, create_product, {"sku": str(n), "name": "Product", "unit": "pieces", "price": "2"})
        rows.append({"product_id": str(prod), "quantity": "1", "purchase_cost": "1"})
    pk = run(owner, receive_batch, {"reference": "SYN-batch", "items": rows, "shared_cost": "0.05"})
    batch = PurchaseBatch.objects.get(pk=pk)
    assert sorted(batch.receipts.values_list("landed_cost", flat=True)) == [Decimal("0.01"), Decimal("0.02"), Decimal("0.02")]
    assert sum(Product.objects.filter(business=owner.business).values_list("carrying_value", flat=True)) == Decimal("3.05")


def test_receipt_charges_are_final_before_selling_stock():
    owner = company()
    sku = str(run(owner, create_product, {"sku":"F","name":"Fuel","unit":"litres","price":"5"}))
    receipt = run(owner, receive, {"product_id":sku,"kind":"purchase","quantity":"5","purchase_cost":"10",
                                   "charges":[{"description":"Delivery","amount":"1"}]})
    run(owner, sell, order(sku,"1","5"))
    with pytest.raises(IntegrityError, match="finalised"), transaction.atomic():
        LandedCharge.objects.create(business=owner.business,receipt_id=receipt,description="Late freight",amount=2)
    assert Product.objects.get(pk=sku).carrying_value == Decimal("8.80")


def test_bag_weight_is_validated_and_converted_server_side():
    owner = company()
    product = str(run(owner, create_product, {"sku": "BEAN", "name": "Beans", "unit": "kilograms", "price": "4"}))
    data = {"product_id": product, "kind": "purchase", "quantity": "20", "kilograms_per_bag": "50",
            "purchase_cost": "1000"}
    run(owner, receive, data)
    row = Product.objects.get(pk=product)
    assert row.available == 1000 and row.carrying_value == 1000
    for bad in ("0", "-50", "NaN", "1.1234567"):
        with pytest.raises(PostingError):
            run(owner, receive, {**data, "kilograms_per_bag": bad})
    with pytest.raises(PostingError):
        run(owner, receive, {**data, "quantity": "1.5"})
    row.refresh_from_db()
    assert row.available == 1000


def test_combined_product_and_purchase_is_atomic_and_replay_safe():
    from uuid import uuid4

    from apps.catalog.services import product_data
    from apps.ledger.models import StockReceipt

    owner = company()
    data = {"sku": "FUEL100", "name": "Diesel", "unit": "litres", "price": "180",
            "initial_stock": {"kind": "purchase", "quantity": "100000", "purchase_unit_price": "150",
                              "charges": [{"description": "Transport", "amount": "50000"}]}}
    key = uuid4()
    pk = run(owner, create_product, data, key)
    assert run(owner, create_product, data, key) == pk
    row = Product.objects.get(pk=pk)
    assert row.available == Decimal(100000)
    assert row.carrying_value == Decimal(15050000)
    assert StockReceipt.objects.filter(product=row).count() == 1
    assert product_data(row, include_cost=True)["average_unit_cost"] == "150.5000"
    assert "average_unit_cost" not in product_data(row)
    with pytest.raises(PostingError):
        run(owner, create_product, {**data, "sku": "BAD", "initial_stock": {**data["initial_stock"], "quantity": "0"}})
    assert not Product.objects.filter(business=owner.business, sku="BAD").exists()
    with pytest.raises(PostingError):
        run(owner, receive, {"product_id": str(pk), "kind": "purchase", "quantity": "1",
                             "purchase_cost": "150", "purchase_unit_price": "150"})
    run(owner, receive, {"product_id": str(pk), "kind": "purchase", "quantity": "10", "purchase_unit_price": "151"})
    row.refresh_from_db()
    assert row.available == 100010 and row.carrying_value == Decimal(15051510)


def test_receipt_and_price_change_are_atomic():
    owner = company()
    pk = run(owner, create_product, {"sku": "R6-F", "name": "Petrol", "unit": "litres", "price": "180"})
    data = {"product_id": str(pk), "kind": "purchase", "quantity": "100", "purchase_unit_price": "150",
            "new_selling_price": "190", "price_version": 1}
    run(owner, receive, data)
    row = Product.objects.get(pk=pk)
    assert (row.available, row.price, row.price_version) == (100, 190, 2)
    with pytest.raises(PostingError):
        run(owner, receive, {**data, "price_version": 2, "quantity": "0"})
    row.refresh_from_db()
    assert (row.available, row.price, row.price_version) == (100, 190, 2)
    with pytest.raises(PostingError):
        run(owner, receive, data)
    row.refresh_from_db()
    assert row.available == 100
