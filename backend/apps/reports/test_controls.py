from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import patch

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from apps.expenses import services as expenses
from apps.ledger.models import JournalLine, Movement, Product, Sale
from apps.ledger.posting import PostingError, day
from apps.ledger.test_posting import company, create_product, delivery, order, run, sell

from . import controls
from .statements import profit_and_loss
from .views import REGISTER, rows_for, safe_cell


@pytest.mark.django_db
def test_t_close_reopen_immutable_snapshot_and_trial_balance():
    actor = company()
    sku = str(run(actor, create_product, {"name":"Fuel","sku":"L","unit":"litres","price":"180"}))
    delivery((actor,sku), "100", "15000", kind="opening")
    today = day(actor.business)
    cmd = {"start":today.isoformat(),"end":today.isoformat(),"reason":"Daily review"}
    closed = run(actor, controls.close_period, cmd)
    with pytest.raises(PostingError, match="closed"):
        run(actor, sell, order(sku, "1", "180"))
    assert not Sale.objects.exists()
    with pytest.raises(PostingError):
        run(actor, controls.reopen, {"period_id":str(closed),"reason":""})
    run(actor, controls.reopen, {"period_id":str(closed),"reason":"Supervisor approved correction"})
    run(actor, sell, order(sku,"1","180"))
    for kind in [*REGISTER, "valuation","employee-sales","product-sales","payables","receivable-ageing"]:
        cols, query = rows_for(actor.business,kind,today,today)
        assert cols
        list(query[:3])
    assert profit_and_loss([])["gross_margin_percent"] is None
    assert safe_cell("  =A1") == "'  =A1"
    assert safe_cell(Decimal("-13.00")) == Decimal("-13.00")


@pytest.mark.django_db
def test_cycle_allocation_preserves_original_and_stock():
    actor=company()
    today=day(actor.business).isoformat()
    sku=str(run(actor,create_product,{"sku":"SKU","name":"Test","unit":"litres","price":"180"}))
    delivery((actor,sku),"100","15000")
    cycle=str(run(actor,controls.open_cycle,{"product_id":sku,"name":"December"}))
    with pytest.raises(PostingError):
        run(actor,controls.open_cycle,{"product_id":sku,"name":"Duplicate"})
    category=actor.business.expense_categories.get(name="Rent")
    expense=str(run(actor,expenses.record_expense,{"category_id":str(category.pk),"amount":"3000","funding":"payable",
        "incurred":today,"description":"Rental"}))
    run(actor,controls.allocate,{"expense_id":expense,"cycle_id":cycle,"method":"usage",
        "numerator":"15","denominator":"30","explanation":"15 of 30 metered hours"})
    with pytest.raises(PostingError):
        run(actor,controls.allocate,{"expense_id":expense,"cycle_id":cycle,"method":"direct","amount":"3000","explanation":"Duplicate"})
    run(actor,controls.close_cycle,{"cycle_id":cycle,"note":"Count agreed"})
    assert Product.objects.get(pk=sku).available==100
    assert JournalLine.objects.get(account__code="operating_expense").debit==3000
    assert controls.CycleClose.objects.get().summary["operating_profit"]=="-1500.00"


@pytest.mark.django_db
def test_l_local_midnight_changes_visibility_preserves_balances():
    from apps.ledger.views import visible_sales
    actor=company()
    from apps.accounts.models import Membership, User
    employee=Membership.objects.create(user=User.objects.create_user("reset@example.test"),business=actor.business,
                                      status="approved",role="employee")
    sku=str(run(actor,create_product,{"sku":"L","name":"Liquid","unit":"litres","price":"180"}))
    delivery((actor,sku),"10","1500")
    with patch("django.utils.timezone.now",return_value=datetime(2026,12,3,20,59,tzinfo=UTC)):
        run(employee,sell,order(sku,"1","180"))
        assert visible_sales(employee).count()==1
    with patch("django.utils.timezone.now",return_value=datetime(2026,12,3,21,0,tzinfo=UTC)):
        assert not visible_sales(employee).exists()
        assert visible_sales(actor).count()==1
        assert Product.objects.get(pk=sku).available==9


@pytest.mark.django_db
@settings(max_examples=10, deadline=None)
@given(st.lists(st.tuples(st.integers(1,40),st.integers(1,200)), min_size=1,max_size=6))
def test_generated_posting_invariants(purchases):
    actor=company()
    sku=str(run(actor,create_product,{"sku":"L","name":"Liquid","unit":"litres","price":"180"}))
    expected_qty=0
    for qty,price in purchases:
        delivery((actor,sku),str(qty),str(qty*price))
        expected_qty+=qty
        run(actor,sell,order(sku,"1","180"))
        expected_qty-=1
        product=Product.objects.get(pk=sku)
        assert product.available==expected_qty
        moves=Movement.objects.filter(product=product)
        assert sum(m.value_delta for m in moves)==product.carrying_value
        lines=JournalLine.objects.filter(business=actor.business)
        assert sum(l.debit-l.credit for l in lines)==0
        assert sum(l.debit-l.credit for l in lines.filter(account__code="inventory"))==product.carrying_value
