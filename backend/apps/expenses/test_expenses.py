import io
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.db.models import Sum

from apps.accounts.models import Membership, User
from apps.business.models import Business
from apps.catalog.services import create_product
from apps.inventory.services import receive
from apps.ledger.models import Journal, JournalLine
from apps.ledger.posting import PostingError, day, execute
from apps.sales.services import sell

from . import services
from .models import Claim, Expense, ExpenseDraft, Reimbursement


def command(actor, action, data, key=None):
    return execute(actor, key or uuid4(), action.__name__, data, action)[0]


def balance(shop, code):
    amounts = JournalLine.objects.filter(business=shop, account__code=code).aggregate(d=Sum("debit"), c=Sum("credit"))
    return (amounts["d"] or 0) - (amounts["c"] or 0)


@pytest.fixture
def people(db):
    boss = User.objects.create_user("boss@expenses.test", uuid4().hex)
    shop = Business.objects.create(name="Synthetic fuel business", owner=boss)
    manager = Membership.objects.create(user=boss, business=shop, role="owner", status="approved")
    buyer = User.objects.create_user("staff@expenses.test", uuid4().hex)
    clerk = Membership.objects.create(user=buyer, business=shop, role="employee", status="approved")
    category = command(manager, services.category, {"name": "Repairs", "treatment": "operating_expense", "behaviour": "variable"})
    return manager, clerk, str(category)


def test_c_d_landed_cost_and_operating_profit(people):
    boss, _, category = people
    sku = str(command(boss, create_product, {"name": "Fuel", "sku": "L", "unit": "litres", "price": "180"}))
    command(boss, receive, {"kind": "purchase", "product_id": sku, "quantity": "10000",
                            "purchase_cost": "1500000", "charges": [{"description": "Transport", "amount": "40000"},
                                                                   {"description": "Handling", "amount": "10000"}]})
    command(boss, sell, {"items": [{"product_id": sku, "quantity": "1000", "price_version": 1}],
                         "payments": [{"method": "cash", "amount": "180000"}]})
    command(boss, services.record_expense, {"category_id": category, "amount": "12000", "description": "Operating repairs",
            "funding": "payable", "incurred": day(boss.business).isoformat()})
    shop = boss.business
    assert balance(shop, "inventory") == 1395000
    assert balance(shop, "cogs") == 155000
    assert -balance(shop, "revenue") - balance(shop, "cogs") == 25000
    assert -balance(shop, "revenue") - balance(shop, "cogs") - balance(shop, "operating_expense") == 13000


def test_e_f_claim_posts_once_and_reimbursement_settles_liability(people):
    boss, clerk, category = people
    claim = str(command(clerk, services.submit_claim, {"category_id": category, "amount": "500", "incurred": day(boss.business).isoformat(),
                   "description": "Synthetic receipt", "reason": "Shop repair", "source": "employee"}))
    assert Claim.objects.count() == 1 and Expense.objects.count() == Journal.objects.count() == 0
    data = {"claim_id": claim, "status": "approved", "approved": "500", "reason": "Evidence checked"}
    with pytest.raises(PostingError):
        command(clerk, services.decision, data)
    command(boss, services.decision, data)
    assert not Expense.objects.exists()
    key = uuid4()
    expense = command(boss, services.record_expense, {"claim_id": claim}, key)
    assert expense == command(boss, services.record_expense, {"claim_id": claim}, key)
    with pytest.raises(PostingError):
        command(boss, services.record_expense, {"claim_id": claim})
    assert balance(boss.business, "reimbursement") == -500
    for amount in ("100", "400"):
        command(boss, services.reimburse, {"expense_id": str(expense), "amount": amount,
                "account": "cash", "reference": uuid4().hex})
    assert Reimbursement.objects.count() == 2
    assert balance(boss.business, "reimbursement") == 0
    assert balance(boss.business, "operating_expense") == 500
    assert balance(boss.business, "cash") == -500
    with pytest.raises(PostingError):
        command(boss, services.reimburse, {"expense_id": str(expense), "amount": "1", "account": "cash", "reference": "excess"})


def test_u_rent_draft_has_no_accounting_effect(people):
    boss, _, category = people
    first = day(boss.business).replace(day=1)
    command(boss, services.template, {"category_id": category, "amount": "12000", "first_date": first.isoformat(),
                                      "description": "Monthly rent"})
    for _ in range(2):
        call_command("generate_recurring_drafts", stdout=io.StringIO())
    assert ExpenseDraft.objects.count() == 1
    assert not Journal.objects.exists()
    assert not Expense.objects.exists()
