from io import StringIO
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.db import IntegrityError, transaction

from apps.accounts.models import Membership, User
from apps.catalog.services import create_product
from apps.inventory.services import receive
from apps.ledger.models import JournalLine, Product, Sale
from apps.ledger.posting import PostingError, day
from apps.ledger.test_posting import company, order, run
from apps.reconciliation.models import ReceiptMatch, VerifiedReceipt
from apps.reconciliation.services import account_create, allocate, balance, create_receipt, reverse_match
from apps.reconciliation.test_reconciliation import account, client_for, observe
from apps.reports.controls import cycle_summary, open_cycle
from apps.reports.management import obligations
from apps.reports.models import StockCycle
from apps.sales.credit import create_customer, repay
from apps.sales.services import sell

from .models import Refund, SaleReturn
from .services import accept_return, issue_refund


@pytest.mark.django_db
def test_partial_returns_and_refunds_use_original_cost_and_verified_funds():
    owner = company()
    shop = owner.business
    staff = Membership.objects.create(business=shop, user=User.objects.create_user("returns-staff@sample.test"), status="approved")
    acct = str(run(owner, account_create, {"method": "cash", "name": "Till", "opening_balance": "0"}))
    product = str(run(owner, create_product, {"sku": "L", "name": "Oil", "price": "10", "unit": "litres"}))
    run(owner, receive, {"product_id": product, "quantity": "20", "kind": "opening", "purchase_cost": "140"})
    cycle = run(owner, open_cycle, {"product_id": product, "name": "Return handling"})
    sale = Sale.objects.get(pk=run(staff, sell, order(product, "10", "100")))
    payload = {"sale_id": str(sale.id), "product_id": product, "quantity": "3", "disposition": "sellable", "reason": "Inspected"}
    with pytest.raises(PostingError, match="verified"):
        run(owner, accept_return, payload)
    receipt = run(owner, create_receipt, {"account_id": acct, "observed_date": day(shop).isoformat(), "reference": "SYN", "amount": "100"})
    run(owner, allocate, {"payment_id": str(sale.payments.get().id), "receipt_id": str(receipt), "amount": "100"})
    with pytest.raises(PostingError, match="permission"):
        run(staff, accept_return, payload)
    with pytest.raises(PostingError, match="unavailable"):
        run(company(), accept_return, payload)
    key = uuid4()
    returned = run(owner, accept_return, payload, key)
    assert run(owner, accept_return, payload, key) == returned
    with pytest.raises(PostingError, match="supports an approved return"):
        run(owner, reverse_match, {"match_id": str(ReceiptMatch.objects.get().pk), "reason": "Investigate this allocation"})
    assert Product.objects.get(pk=product).available == 13
    damaged = run(owner, accept_return, {**payload, "quantity": "2", "disposition": "damaged", "reason": "Cracked package"})
    assert not SaleReturn.objects.get(pk=damaged).restock_id
    assert Product.objects.get(pk=product).available == 13
    assert JournalLine.objects.get(account__code="stock_loss").debit == 14
    summary = cycle_summary(StockCycle.objects.get(pk=cycle))
    assert summary["inventory_gains"] == "0.00"
    assert summary["inventory_losses"] == "14.00"
    assert summary["operating_profit"] == "1.00"  # 50 revenue - 35 COGS - 14 damage
    with pytest.raises(PostingError, match="quantity"):
        run(owner, accept_return, {**payload, "quantity": "6"})
    payment = {"return_id": str(returned), "account_id": acct, "amount": "20", "reference": "SYN-R1"}
    run(owner, issue_refund, payment)
    with pytest.raises(PostingError, match="exceeds"):
        run(owner, issue_refund, {**payment, "reference": "SYN-R2"})
    run(owner, issue_refund, {**payment, "amount": "10", "reference": "SYN-R2"})
    with pytest.raises(IntegrityError), transaction.atomic():
        Refund.objects.filter(returned_id=returned).update(amount=1)
    assert sale.total == VerifiedReceipt.objects.get().gross == ReceiptMatch.objects.get().amount == 100


@pytest.mark.django_db(transaction=True)
def test_credit_return_applies_to_debt_before_refunding_verified_repayments():
    owner = company()
    owner.user.totp_confirmed = True
    owner.user.save(update_fields=["totp_confirmed"])
    staff = Membership.objects.create(business=owner.business, user=User.objects.create_user("cashier@credit.test"),
                                      status="approved", role="manager", permissions=["credit"])
    cash = account(owner)
    sku = str(run(owner, create_product, {"sku":"LAB","name":"Labour","unit":"hours","price":"10","tracks_stock":False}))
    customer = str(run(owner, create_customer, {"name":"Credit customer","credit_limit":"60","terms_days":5}))
    sale = Sale.objects.get(pk=run(staff, sell, {**order(sku,"10","40"),"customer_id":customer}))
    payment = {"obligation_id":str(sale.credit.pk),"amount":"20","method":"cash"}
    repayment = run(staff, repay, payment)
    returned = {"sale_id":str(sale.id),"product_id":sku,"quantity":"6","disposition":"service","reason":"Service cancelled"}
    with pytest.raises(PostingError, match="verified"):
        run(owner, accept_return, returned)
    receipt = observe(owner, cash, "20", "CASH-1")
    allocation = run(owner, allocate, {"receipt_id":str(receipt),"payment_id":str(sale.credit.repayments.get(pk=repayment).payment.pk),
                                       "amount":"20"})
    row = SaleReturn.objects.get(pk=run(owner, accept_return, returned))
    assert (row.amount, row.credit_offset, balance(cash)) == (60, 40, 20)
    assert obligations(owner.business, sale.business_date, suppliers=False).get().outstanding == 0
    assert client_for(owner).get("/api/v1/credit/obligations/").json()["obligations"][0]["outstanding"] == "0.00"
    with pytest.raises(PostingError, match="exceeds"):
        run(staff, repay, payment)
    with pytest.raises(PostingError, match="supports an approved"):
        run(owner, reverse_match, {"match_id":str(allocation),"reason":"Review payment"})
    refund = {"return_id":str(row.pk),"account_id":str(cash.id),"amount":"21","reference":"PAY-1"}
    with pytest.raises(PostingError, match="exceeds"):
        run(owner, issue_refund, refund)
    run(owner, issue_refund, {**refund, "amount":"20"})
    assert balance(cash) == 0
    next_sale = Sale.objects.get(pk=run(staff, sell, {"items":order(sku,"6","60")["items"],"payments":[],"customer_id":customer}))
    credit_only = SaleReturn.objects.get(pk=run(owner, accept_return, {**returned,"sale_id":str(next_sale.pk)}))
    assert credit_only.credit_offset == credit_only.amount == 60
    assert balance(cash) == 0
    call_command("verify_ledger", stdout=StringIO())
