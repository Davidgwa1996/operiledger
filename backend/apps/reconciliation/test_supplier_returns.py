from decimal import Decimal
from io import StringIO
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.db import transaction

from apps.accounts.models import Membership, User
from apps.inventory.services import receive
from apps.ledger.models import Product, Sale, StockReceipt
from apps.ledger.posting import PostingError, day
from apps.ledger.test_posting import company, create_product, order, run, sell
from apps.reports.management import ageing, management_summary
from apps.reports.statements import statement
from apps.returns.services import accept_return
from apps.sales.corrections import correct_quantity

from .models import SupplierInvoice, SupplierReturn
from .services import allocate, balance
from .supplier_returns import receive_refund, return_stock
from .suppliers import create_supplier, pay_supplier
from .test_reconciliation import account, client_for, observe


@pytest.mark.django_db(transaction=True)
def test_supplier_credit_settles_payable_and_cash_only_when_refunded():
    owner = company()
    today = day(owner.business)
    with transaction.atomic():
        owner.user.totp_confirmed = True
        owner.user.save(update_fields=["totp_confirmed"])
        cash = account(owner, amount="2000")
        supplier = run(owner, create_supplier, {"name":"Test supplier"})
        sku = str(run(owner, create_product, {"sku":"L","name":"Fuel","unit":"litres","price":"25"}))
        receipt = run(owner, receive, {"product_id":sku,"kind":"purchase","quantity":"100","purchase_cost":"1100",
            "purchase_discount":"100","landed_cost":"100","supplier_invoice":{"supplier_id":str(supplier),"reference":"INV","due_date":str(today)}})
        invoice = SupplierInvoice.objects.get(stock_receipt_id=receipt)
        assert invoice.principal == 1100 and StockReceipt.objects.get(pk=receipt).purchase_cost == 1000
        run(owner, receive, {"product_id":sku,"kind":"purchase","quantity":"100","purchase_cost":"2100"})
        payment = {"invoice_id":str(invoice.id),"account_id":str(cash.id),"reference":"PAID","amount":"900"}
        run(owner, pay_supplier, payment)
        payload = {"invoice_id":str(invoice.id),"quantity":"20","reference":"CN-1","credit":"240","reason":"Supplier accepted goods"}
        key = uuid4()
        returned = run(owner, return_stock, payload, key)
        assert run(owner, return_stock, payload, key) == returned
        record = SupplierReturn.objects.get(pk=returned)
        assert record.offset == 200 and record.adjustment.value_delta == -320
        assert ageing(owner.business, today, True)[1].get()["outstanding"] == 0
        assert balance(cash) == 1100
        assert Product.objects.get(pk=sku).carrying_value == 2880
        assert statement(owner.business,today,today)["profit_loss"]["operating_profit"] == -80
        assert client_for(owner).get("/api/v1/reconciliation/invoices/").json()["assigned_to_suppliers"] == "0.00"
        assert client_for(owner).get("/api/v1/reconciliation/supplier-returns/").json()["returns"][0]["refund_due"] == "40.00"
        with pytest.raises(PostingError, match="exceeds"):
            run(owner, pay_supplier, {**payment,"reference":"EXCESS","amount":"1"})
        with pytest.raises(PostingError, match="quantity"):
            run(owner, return_stock, {**payload,"reference":"CN-2","quantity":"81"})
        refund = {"return_id":str(returned),"account_id":str(cash.id),"reference":"BANK-1","amount":"40"}
        run(owner, receive_refund, refund)
        assert balance(cash) == 1140
        with pytest.raises(PostingError, match="exceeds"):
            run(owner, receive_refund, {**refund, "reference":"BANK-2"})
    call_command("verify_ledger", stdout=StringIO())


@pytest.mark.django_db
def test_discount_requires_authority_and_retains_proportional_price_for_corrections():
    owner = company()
    clerk = Membership.objects.create(user=User.objects.create_user("discount@sample.test"), business=owner.business, status="approved")
    sku = str(run(owner, create_product, {"sku":"S","name":"Service","unit":"hour","price":"20","tracks_stock":False}))
    intent = order(sku,"3","50")
    intent["items"][0]["discount"] = "10"
    with pytest.raises(PostingError, match="authority"):
        run(clerk, sell, intent)
    clerk.role, clerk.permissions = "manager", ["discounts"]
    clerk.save(update_fields=["role","permissions"])
    sold = Sale.objects.get(pk=run(clerk, sell, intent))
    assert sold.total == 50 and sold.items.get().discount == 10
    today = day(owner.business)
    data = statement(owner.business,today,today)
    assert management_summary(owner,today,today,data["trial_balance"])["gross_sales"] == 60
    run(owner, correct_quantity, {"sale_id":str(sold.pk),"product_id":sku,"corrected_quantity":"2",
        "stock_status":"never_delivered","reason":"Only two hours delivered"})
    assert sold.items.get().quantity_correction.revenue_reduction == Decimal("16.67")
    cash = account(owner)
    receipt = observe(owner, cash,"33.33","DISCOUNT")
    run(owner, allocate, {"receipt_id":str(receipt),"payment_id":str(sold.payments.get().pk),"amount":"33.33"})
    for _ in range(2):
        run(owner, accept_return, {"sale_id":str(sold.id),"product_id":sku,"quantity":"1","disposition":"service","reason":"Service refund approved"})
    assert statement(owner.business,today,today)["profit_loss"]["net_revenue"] == 0
