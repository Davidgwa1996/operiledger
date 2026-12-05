from datetime import timedelta
from uuid import uuid4

import pytest

from apps.catalog.services import create_product
from apps.expenses import services as expenses
from apps.inventory.services import receive
from apps.ledger.models import JournalLine
from apps.ledger.posting import PostingError, day
from apps.ledger.test_posting import company, run

from .models import SupplierInvoice
from .services import balance
from .suppliers import create_invoice, create_supplier, pay_supplier
from .test_reconciliation import account, client_for


@pytest.mark.django_db
def test_supplier_purchase_partial_settlement_and_aging():
    owner = company()
    owner.user.totp_confirmed = True
    owner.user.save(update_fields=["totp_confirmed"])
    today = day(owner.business)
    cash = account(owner, amount="700")
    supplier = run(owner, create_supplier, {"name": "Synthetic wholesaler"})
    product = run(owner, create_product, {"name":"Liquid","sku":"FLUID","price":"10","unit":"litres"})
    payload = {"product_id":str(product),"kind":"purchase","quantity":"100","purchase_cost":"500","landed_cost":"50",
               "supplier_invoice":{"supplier_id":str(supplier),"reference":"INV-1","issued_date":(today-timedelta(days=8)).isoformat(),
                                   "due_date":(today-timedelta(days=2)).isoformat()}}
    receipt = run(owner, receive, payload)
    invoice = SupplierInvoice.objects.get(stock_receipt_id=receipt)
    assert invoice.principal == 550
    with pytest.raises(PostingError, match="existing payable"):
        run(owner,create_invoice,{"supplier_id":str(supplier),"receipt_id":str(receipt),"amount":"1","reference":"over",
                                  "due_date":today.isoformat()})
    payment={"invoice_id":str(invoice.pk),"account_id":str(cash.pk),"reference":"PAY-1","amount":"100"}
    key=uuid4()
    assert run(owner,pay_supplier,payment,key)==run(owner,pay_supplier,payment,key)
    response=client_for(owner).get("/api/v1/reconciliation/invoices/").json()
    assert response["business_payables"]==response["assigned_to_suppliers"]=="450.00"
    assert response["unassigned_payables"]=="0.00"
    assert response["invoices"][0]["days_overdue"]==2 and response["invoices"][0]["outstanding"]=="450.00"
    from apps.notifications.models import Notice
    from apps.notifications.reminders import due_reminders
    assert due_reminders(owner.business)["overdue"] == 1
    assert due_reminders(owner.business)["overdue"] == 0
    assert Notice.objects.get(event__action="overdue_supplier").recipient == owner
    assert balance(cash)==600
    assert not JournalLine.objects.filter(journal__source="supplier_payment",account__category="expense").exists()


@pytest.mark.django_db
def test_named_expense_funding_and_payable_invoice_preserve_original():
    owner=company()
    primary=account(owner,"First bank","bank","100")
    reserve=account(owner,"Reserve account","bank","200")
    category=run(owner, expenses.category, {"name":"Synthetic repairs","treatment":"operating_expense","behaviour":"variable"})
    data={"category_id":str(category),"incurred":day(owner.business).isoformat(),"description":"Shop repair","amount":"80"}
    run(owner,expenses.record_expense,{**data,"funding":"bank","account_id":str(reserve.pk)})
    assert balance(primary)==100 and balance(reserve)==120
    payable=run(owner,expenses.record_expense,{**data,"funding":"payable"})
    supplier=run(owner,create_supplier,{"name":"Workshop"})
    invoice=run(owner,create_invoice,{"supplier_id":str(supplier),"expense_id":str(payable),"reference":"FIX-1",
                                       "due_date":day(owner.business).isoformat()})
    run(owner,pay_supplier,{"invoice_id":str(invoice),"account_id":str(primary.pk),"amount":"80","reference":"REPAIR-1"})
    assert balance(primary)==20 and balance(reserve)==120
    assert JournalLine.objects.filter(account__code="operating_expense").count()==2
    with pytest.raises(PostingError,match="differ"):
        run(owner,expenses.record_expense,{**data,"funding":"cash","account_id":str(reserve.pk)})


@pytest.mark.django_db
def test_cycle_receipts_and_inventory_losses_reconcile_across_two_products():
    from decimal import Decimal

    from apps.accounts.models import Membership, User
    from apps.inventory.controls import adjust
    from apps.ledger.models import ReportedPayment
    from apps.reconciliation.services import allocate
    from apps.reports.controls import close_cycle, open_cycle
    from apps.reports.models import CycleClose
    from apps.reports.statements import statement
    from apps.sales.services import sell

    from .test_reconciliation import observe
    owner=company()
    clerk=Membership.objects.create(business=owner.business,user=User.objects.create_user("cycle@sample.test"),status="approved")
    cash=account(owner)
    products=[]
    cycles=[]
    for sku in ("A","B"):
        product=run(owner,create_product,{"name":sku,"sku":sku,"unit":"pieces","price":"2.00"})
        products.append(str(product))
        cycles.append(run(owner,open_cycle,{"product_id":str(product),"name":"review "+sku}))
        run(owner,receive,{"product_id":str(product),"kind":"opening","quantity":"10","purchase_cost":"10"})
    sale=run(clerk,sell,{"items":[{"product_id":p,"quantity":"1","price_version":1} for p in products],
                         "payments":[{"amount":"4.00","method":"cash"}]})
    receipt=observe(owner,cash,"1.01","observed")
    run(owner,allocate,{"receipt_id":str(receipt),"amount":"1.01","payment_id":str(ReportedPayment.objects.get(sale_id=sale).pk)})
    run(owner,adjust,{"product_id":products[0],"quantity":"1","kind":"damage","reason":"Measured loss"})
    summaries=[CycleClose.objects.get(pk=run(owner,close_cycle,{"cycle_id":str(c),"note":"Reviewed"})).summary for c in cycles]
    assert sorted(Decimal(s["verified_gross_receipts"]) for s in summaries)==[Decimal("0.50"),Decimal("0.51")]
    assert sum(Decimal(s["awaiting_verification"]) for s in summaries)==Decimal("2.99")
    assert sum(Decimal(s["operating_profit"]) for s in summaries)==1
    today=day(owner.business)
    assert statement(owner.business,today,today)["profit_loss"]["operating_profit"]==1
