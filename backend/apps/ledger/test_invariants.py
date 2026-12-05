from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from threading import Barrier, Event
from types import SimpleNamespace
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.db import close_old_connections, connections, transaction
from django.db.models import Sum
from hypothesis import given, settings
from hypothesis import strategies as st

from apps.accounts.access import require
from apps.accounts.models import Membership, User
from apps.business.models import Business
from apps.catalog.services import change_price, create_product
from apps.expenses.models import ClaimDecision, Expense
from apps.expenses.review import approve_post
from apps.expenses.services import category, record_expense, submit_claim
from apps.inventory.services import receive
from apps.reconciliation.services import account_create, allocate, create_receipt, reverse_match
from apps.sales.services import sell

from .models import Journal, JournalLine, Movement, Product, Sale
from .posting import PostingError, day, execute
from .test_posting import company, order, run


@pytest.mark.django_db
@settings(max_examples=10, deadline=None)
@given(st.lists(st.tuples(st.booleans(), st.integers(min_value=1, max_value=12), st.integers(min_value=1, max_value=200)), min_size=2, max_size=7))
def test_generated_receipts_and_sales_preserve_control_accounts(events):
    owner = company()
    product = str(run(owner, create_product, {"name": "Synthetic item", "sku": "P", "price": "10", "unit": "pieces"}))
    available = 0
    for purchase, qty, cost in events:
        if purchase or available == 0:
            run(owner, receive, {"kind": "purchase", "product_id": product, "quantity": str(qty), "purchase_cost": str(cost)})
            available += qty
        else:
            qty = min(qty, available)
            run(owner, sell, order(product, str(qty), str(qty * 10)))
            available -= qty
        row = Product.objects.get(pk=product)
        stock = Movement.objects.filter(product=row).aggregate(q=Sum("quantity_delta"), v=Sum("value_delta"))
        entries = JournalLine.objects.filter(business=owner.business, account__code="inventory").aggregate(d=Sum("debit"), c=Sum("credit"))
        assert row.available == stock["q"] == available
        assert row.carrying_value == stock["v"] == entries["d"] - entries["c"]
        assert row.available > 0 or row.carrying_value == 0
        for journal in Journal.objects.filter(business=owner.business).prefetch_related("lines"):
            assert sum(line.debit - line.credit for line in journal.lines.all()) == 0


@pytest.mark.django_db(transaction=True)
def test_owner_read_lock_allows_cashier_notification_while_owner_waits_for_posting():
    owner = company()
    owner.user.totp_confirmed = True
    owner.user.save(update_fields=["totp_confirmed"])
    staff = Membership.objects.create(business=owner.business, user=User.objects.create_user("member@locking.test"), status="approved")
    product = str(run(owner, create_product, {"name": "Service", "sku": "S", "price": "10", "unit": "sessions", "tracks_stock": False}))
    owner_locked = Event()
    business_locked = Event()

    def owner_operation():
        close_old_connections()
        try:
            with transaction.atomic():
                request = SimpleNamespace(user=owner.user, session={"membership_id": owner.pk,
                    "membership_version": owner.session_version, "mfa_verified_at": 1})
                require(request, "inventory")
                owner_locked.set()
                assert business_locked.wait(8)
                Business.objects.select_for_update().get(pk=owner.business_id)
        finally:
            connections.close_all()

    def cashier_sale():
        close_old_connections()
        try:
            with transaction.atomic():
                assert owner_locked.wait(8)
                Business.objects.select_for_update().get(pk=owner.business_id)
                business_locked.set()
                execute(staff, uuid4(), "sale", order(product, "1", "10"), sell)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        owner_job, staff_job = pool.submit(owner_operation), pool.submit(cashier_sale)
        owner_job.result(timeout=15)
        staff_job.result(timeout=15)


def race(commands):
    barrier = Barrier(len(commands))

    def submit(command):
        member_id, action, payload = command
        close_old_connections()
        try:
            member = Membership.objects.get(pk=member_id)
            barrier.wait(timeout=20)
            return 201, run(member, action, payload)
        except PostingError as exc:
            return exc.status, exc.detail
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=len(commands)) as pool:
        return list(pool.map(submit, commands))


@pytest.mark.django_db(transaction=True)
def test_concurrent_approvals_post_one_expense():
    owner = company()
    employee = Membership.objects.create(business=owner.business, user=User.objects.create_user("claim@race.test"), status="approved")
    category_id = run(owner, category, {"name":"Supplies", "treatment":"operating_expense", "behaviour":"variable"})
    claim = run(employee, submit_claim, {"category_id":str(category_id), "amount":"500","incurred":str(day(owner.business)),
        "description":"Counter supplies","reason":"Business purchase","source":"employee"})
    cmd = (owner.pk, approve_post, {"claim_id":str(claim),"status":"approved","approved":"500","reason":"Evidence checked"})
    assert sorted(status for status, _ in race([cmd, cmd])) == [201, 409]
    assert ClaimDecision.objects.filter(claim_id=claim).count() == 1
    expense = Expense.objects.get(claim_id=claim)
    assert Journal.objects.get(source="expense",source_id=expense.pk).lines.get(account__code="operating_expense").debit == 500


@pytest.mark.django_db(transaction=True)
def test_preview_racing_price_change_never_posts_an_unconfirmed_price():
    owner = company()
    staff = Membership.objects.create(business=owner.business,user=User.objects.create_user("sale@race.test"),status="approved")
    sku = str(run(owner, create_product, {"sku":"O","name":"Service","unit":"hours","tracks_stock":False,"price":"10"}))
    preview = order(sku, "1", "10")
    price, sale = race([(owner.pk, change_price, {"product_id":sku,"price":"12","price_version":1}), (staff.pk, sell, preview)])
    assert price[0] == 201 and Product.objects.get(pk=sku).price == 12
    if sale[0] == 201:
        assert Sale.objects.get(pk=sale[1]).items.get().total == 10
    else:
        assert sale[0] == 409 and not Sale.objects.filter(business=owner.business).exists()
    with pytest.raises(PostingError, match="rice"):
        run(staff, sell, preview)


@pytest.mark.django_db(transaction=True)
@settings(max_examples=5, deadline=None)
@given(st.integers(2,25), st.integers(1,30), st.permutations(["purchase", "expense", "reverse"]))
def test_generated_money_and_stock_events_reconcile_after_each_commit(qty, cost, steps):
    owner = company()
    clerk = Membership.objects.create(business=owner.business,user=User.objects.create_user(f"{uuid4()}@sequence.test"),status="approved")
    def checked(member, action, payload):
        result = run(member, action, payload)
        call_command("verify_ledger", stdout=StringIO())
        return result

    sku = str(checked(owner, create_product, {"sku":"P","name":"Item","unit":"pieces","price":"7"}))
    purchase = {"kind":"purchase","product_id":sku,"quantity":str(qty),"purchase_cost":str(qty*cost)}
    checked(owner, receive, purchase)
    cash = checked(owner, account_create, {"name":"Till","method":"cash","opening_balance":"0"})
    sale = Sale.objects.get(pk=checked(clerk, sell, order(sku,"1","7")))
    receipt = checked(owner, create_receipt, {"account_id":str(cash),"amount":"7","observed_date":str(day(owner.business)),"reference":"COUNT"})
    allocation = {"payment_id":str(sale.payments.get().pk),"receipt_id":str(receipt),"amount":"7"}
    match = checked(owner, allocate, allocation)
    for step in steps:
        if step == "purchase":
            checked(owner, receive, purchase)
        elif step == "expense":
            checked(owner, record_expense, {"category_id":str(owner.business.expense_categories.get(name="Rent").pk),
                "funding":"payable","amount":str(cost),"incurred":str(day(owner.business)),"description":"Rent"})
        else:
            checked(owner, reverse_match, {"match_id":str(match),"reason":"Confirm the source again"})
            checked(owner, allocate, allocation)
    assert Product.objects.get(pk=sku).available == 2*qty-1
