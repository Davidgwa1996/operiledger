"""Local-only fixture and post-restore checks, executed by recovery_drill.py."""
import hashlib
import io
import os
from uuid import uuid4

import pyotp
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import transaction
from django.test import Client
from PIL import Image

from apps.accounts.factors import enrollment_secret
from apps.accounts.models import Membership, User
from apps.business.models import Business
from apps.catalog.services import create_product
from apps.inventory.services import receive
from apps.investigations.models import Investigation
from apps.investigations.services import open_case, reply
from apps.ledger.models import Journal, Product, Sale
from apps.ledger.posting import day, execute
from apps.reconciliation import services
from apps.reconciliation.models import MatchReversal, ReceiptMatch, SupplierInvoice, SupplierReturn
from apps.reconciliation.supplier_returns import return_stock
from apps.reconciliation.suppliers import create_supplier
from apps.returns.models import SaleReturn
from apps.returns.services import accept_return
from apps.sales.credit import create_customer
from apps.sales.services import sell

target = settings.DATABASES["default"]
if settings.SETTINGS_MODULE != "config.settings.recovery" or target["HOST"] != "test-db" or target["USER"] != "test_runner":
    raise RuntimeError("Local recovery fixture requires the dedicated test database")
tag = os.environ["OL_DRILL_ID"]
password = os.environ["OL_DRILL_PASSWORD"]
owner_address = f"owner-{tag}@restore.test"


def command(actor, action, payload):
    return execute(actor, uuid4(), action.__name__, payload, action)[0]


def login(member, otp=False):
    client = Client(enforce_csrf_checks=True)
    client.get("/api/v1/auth/session")
    data = {"email": member.user.email, "password": password}
    if otp:
        data["code"] = pyotp.TOTP(enrollment_secret(member.user)).now()
    response = client.post("/api/v1/auth/login", data, content_type="application/json",
                           headers={"X-CSRFToken": client.cookies["csrftoken"].value})
    if response.status_code != 200 or not response.json().get("authenticated"):
        raise RuntimeError("The recovered account failed authentication")
    return client


@transaction.atomic
def seed():
    owner = User.objects.create_user(owner_address, password)
    enrollment_secret(owner)
    owner.totp_confirmed = True
    owner.save(update_fields=["totp_confirmed"])
    shop = Business.objects.create(name=tag, owner=owner)
    admin = Membership.objects.create(business=shop, user=owner, role="owner", status="approved")
    staff = Membership.objects.create(business=shop, user=User.objects.create_user(f"staff-{tag}@restore.test", password),
                                      role="employee", status="approved")
    viewer = User.objects.create_user(f"manager-{tag}@restore.test", password)
    Membership.objects.create(business=shop, user=viewer, role="manager", status="approved", permissions=["reports"])
    sku = command(admin, create_product, {"sku":"REC","unit":"litres","price":"180","name":"Recovery fuel"})
    command(admin, receive, {"product_id":str(sku),"kind":"opening","quantity":"100","purchase_cost":"15000"})
    sale_id = command(staff, sell, {"items":[{"product_id":str(sku),"price_version":1,"quantity":"10"}],
                                    "payments":[{"method":"cash","amount":"1800.00"}]})
    cash = command(admin, services.account_create, {"method":"cash","name":"Test till","opening_balance":"0"})
    receipt = command(admin, services.create_receipt, {"account_id":str(cash),"reference":"DRILL",
        "amount":"1800","observed_date":day(shop).isoformat()})
    payment = Sale.objects.get(id=sale_id).payments.get()
    pair = {"receipt_id":str(receipt),"payment_id":str(payment.pk)}
    original = command(admin, services.allocate, {**pair,"amount":"1700"})
    command(admin, services.reverse_match, {"match_id": str(original), "reason": "Full count confirmed"})
    command(admin, services.allocate, {**pair,"amount":"1800"})
    supplier = command(admin, create_supplier, {"name":"Recovery supplier"})
    cans = str(command(admin, create_product, {"sku":"CAN","unit":"pieces","price":"10","name":"Recovery cans"}))
    delivery = command(admin, receive, {"product_id":cans,"kind":"purchase","quantity":"10","purchase_cost":"90",
        "purchase_discount":"10","supplier_invoice":{"supplier_id":str(supplier),"reference":"DRILL-INV","due_date":str(day(shop))}})
    invoice = SupplierInvoice.objects.get(stock_receipt_id=delivery)
    command(admin, return_stock, {"invoice_id":str(invoice.pk),"quantity":"2","credit":"16","reference":"DRILL-CN","reason":"Unopened cans"})
    customer = command(admin, create_customer, {"name":"Recovery credit customer","credit_limit":"30","terms_days":3})
    credit_sale = command(staff, sell, {"items":[{"product_id":cans,"price_version":1,"quantity":"3"}],"payments":[],
                                         "customer_id":str(customer)})
    command(admin, accept_return, {"sale_id":str(credit_sale),"product_id":cans,"quantity":"1",
                                   "disposition":"sellable","reason":"Undamaged can returned"})
    case = command(admin, open_case, {"source_type":"sale","source_id":str(sale_id),"assignee_id":staff.pk,
                                     "question":"Confirm collection at close"})
    command(staff, reply, {"investigation_id":str(case),"text":"Cash counted at close."})
    stream = io.BytesIO()
    Image.new("RGB",(18,18),"blue").save(stream,"PNG")
    client = login(staff)
    result = client.post("/api/v1/evidence/", {"investigation_id":str(case),
        "file":SimpleUploadedFile("synthetic.png",stream.getvalue(),content_type="image/png")},
        headers={"Idempotency-Key":str(uuid4()),"X-CSRFToken":client.cookies["csrftoken"].value})
    assert result.status_code == 201, result.status_code


def verify():
    shop = Business.objects.get(name=tag,owner__email=owner_address)
    admin = shop.membership_set.get(role="owner")
    clerk = shop.membership_set.get(role="employee")
    assert shop.membership_set.get(role="manager").permissions == ["reports"]
    client = login(admin, otp=True)
    staff = login(clerk)
    assert staff.get("/api/v1/journals/").status_code == 403
    case = Investigation.objects.get(business=shop)
    assert case.messages.get().text == "Cash counted at close."
    evidence = case.evidence.get()
    for reader in (client,staff):
        response = reader.get(f"/api/v1/evidence/{evidence.pk}/")
        assert response.status_code == 200
        assert hashlib.sha256(response.content).hexdigest() == evidence.sha256
        with Image.open(io.BytesIO(response.content)) as restored:
            assert restored.size == (18,18)
    fuel = Product.objects.get(business=shop,sku="REC")
    assert fuel.available == 90 and fuel.carrying_value == 13500
    assert Sale.objects.get(business=shop,items__product=fuel).total == 1800
    cans = Product.objects.get(business=shop,sku="CAN")
    assert cans.available == 6 and cans.carrying_value == 48
    assert SaleReturn.objects.get(business=shop).credit_offset == 10
    assert SupplierReturn.objects.get(business=shop).offset == 16
    assert SupplierInvoice.objects.get(business=shop).stock_receipt.purchase_discount == 10
    assert ReceiptMatch.objects.get(business=shop, reversal__isnull=True).amount == 1800
    assert MatchReversal.objects.get(business=shop).match.amount == 1700
    assert Journal.objects.filter(business=shop, sealed=True).exists()
    call_command("verify_ledger")
    print("Verified restored MFA, permissions, evidence, messages, allocations, customer and supplier credit notes, discounts and ledger.")


if target["NAME"] == "operiledger_test":
    seed()
else:
    verify()
