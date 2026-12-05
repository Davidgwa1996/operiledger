"""Black-box milestone from session login through PostgreSQL commit and safe retry."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pyotp
import pytest
from django.db import close_old_connections, connections
from django.test import Client

from apps.accounts.factors import enrollment_secret
from apps.accounts.models import Membership, User
from apps.business.models import Business
from apps.ledger.models import Journal, Movement, Sale


def send(client, path, payload, key=None):
    return client.post("/api/v1/" + path, payload, content_type="application/json", headers={
        "X-CSRFToken": client.cookies["csrftoken"].value,
        "Idempotency-Key": str(key or uuid4()),
    })


def sign_in(user, password, seed=None):
    browser = Client(enforce_csrf_checks=True)
    browser.get("/api/v1/auth/session")
    data = {"email": user.email, "password": password}
    if seed:
        data["code"] = pyotp.TOTP(seed).now()
    assert send(browser, "auth/login", data).json()["authenticated"]
    return browser


@pytest.mark.django_db(transaction=True)
def test_two_cashiers_one_delivery_one_confirmed_sale_and_replay():
    password = uuid4().hex
    owner = User.objects.create_user("owner@milestone.test", password)
    shop = Business.objects.create(name="Synthetic Nairobi shop", owner=owner)
    Membership.objects.create(business=shop, user=owner, role="owner", status="approved")
    seed = enrollment_secret(owner)
    owner.totp_confirmed = True
    owner.save(update_fields=["totp_confirmed"])
    admin = sign_in(owner, password, seed)
    sku = send(admin, "products/", {"sku": "L", "name": "Fuel", "unit": "litres", "price": "180"})
    assert sku.status_code == 201
    product = sku.json()
    received = send(admin, "stock-receipts/", {"kind": "opening", "product_id": product["id"],
                    "quantity": "100", "purchase_cost": "15000", "charges": []})
    assert received.status_code == 201
    cashiers = []
    for index in range(2):
        employee = User.objects.create_user(f"staff{index}@milestone.test", password)
        Membership.objects.create(business=shop, user=employee, role="employee", status="approved")
        cashiers.append(sign_in(employee, password))
    sale = {"items": [{"product_id": product["id"], "quantity": "80", "price_version": 1}],
            "payments": [{"method": "cash", "amount": "14400.00"}]}
    keys = [uuid4(), uuid4()]
    start = Barrier(2)

    def submit(index):
        close_old_connections()
        try:
            start.wait(timeout=10)
            return send(cashiers[index], "sales/", sale, keys[index]).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(submit, range(2)))
    assert sorted(statuses) == [201, 409]
    winner = statuses.index(201)
    replay = send(cashiers[winner], "sales/", sale, keys[winner])
    assert replay.status_code == 200
    assert cashiers[winner].get(f"/api/v1/sales/status/{keys[winner]}/").json() == replay.json()
    assert Sale.objects.count() == 1
    assert Movement.objects.count() == 2
    assert Journal.objects.count() == 2
    owner_view = admin.get("/api/v1/dashboard/").json()
    assert owner_view["revenue"] == "14400.00"
    assert owner_view["cogs"] == "12000.00"
    assert owner_view["gross_profit"] == "2400.00"
    assert owner_view["inventory_value"] == "3000.00"
    assert owner_view["products"][0]["available"] == "20.000000"
    assert "cogs" not in cashiers[winner].get("/api/v1/dashboard/").json()
    assert cashiers[1-winner].get("/api/v1/dashboard/").json()["sales_count"] == 0
    assert cashiers[winner].get("/api/v1/journals/").status_code == 403
