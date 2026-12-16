"""Public test mode must never authenticate an existing business owner."""
from decimal import Decimal
from uuid import uuid4

import pytest
from django.test import Client

from apps.accounts.models import Membership, User
from apps.business.models import Business
from apps.ledger.models import Product

from .test_identity import post

pytestmark = pytest.mark.django_db


def browser():
    client = Client(enforce_csrf_checks=True)
    client.get("/api/v1/auth/session")
    return client


def join(client, role="owner", **extra):
    return post(client, "demo/join", {"name": "Synthetic tester", "role": role, **extra})


def mutate(client, route, data):
    return client.post("/api/v1/" + route, data, content_type="application/json",
                       headers={"X-CSRFToken": client.cookies["csrftoken"].value, "Idempotency-Key": str(uuid4())})


def test_disabled_and_csrf(settings):
    client = browser()
    assert join(client).status_code == 403
    settings.PUBLIC_DEMO_ENABLED = True
    assert client.get("/api/v1/auth/session").json()["demo_available"]
    assert post(client, "demo/join", {"name": "Tester", "role": "owner"}, with_csrf=False).status_code == 403


def test_real_owner_is_never_claimed(settings):
    settings.PUBLIC_DEMO_ENABLED = True
    real = User.objects.create_user("protected-owner@example.test", "synthetic long password", name="Real owner")
    business = Business.objects.create(owner=real, name="Private business")
    Membership.objects.create(user=real, business=business, role="owner", status="approved")
    client = browser()
    assert join(client, email=real.email).status_code == 400
    assert join(client, business_id=business.id).status_code == 400
    result = join(client, business_name="Private business")
    assert result.status_code == 201, result.content
    assert result.json()["demo_session"] is True
    assert result.json()["user"]["id"] != real.id
    assert str(result.json()["business"]["id"]) != str(business.id)
    assert not User.objects.get(pk=result.json()["user"]["id"]).has_usable_password()
    assert Product.objects.filter(business_id=result.json()["business"]["id"]).count() == 3
    assert not Product.objects.filter(business=business).exists()
    settings.PUBLIC_DEMO_ENABLED = False
    assert client.get("/api/v1/auth/session").json() == {"authenticated": False}
    assert client.get("/api/v1/products/").status_code == 403


def test_shared_team_permissions_and_sale(settings):
    settings.PUBLIC_DEMO_ENABLED = True
    owner = browser()
    result = join(owner)
    assert result.status_code == 201, result.content
    token = post(owner, "demo/share", {}).json()["link"]
    employee = browser()
    assert post(employee, "demo/preview", {"link": token}).status_code == 200
    assert join(employee, "owner", link=token).status_code == 400
    result = join(employee, "employee", link=token)
    assert result.status_code == 201, result.content
    assert result.json()["business"] == owner.get("/api/v1/auth/session").json()["business"]
    items = employee.get("/api/v1/products/").json()["products"]
    product = next(p for p in items if p["name"] == "Diesel")
    assert "average_unit_cost" not in product
    assert mutate(employee, "catalog/update/", {"product_id": product["id"], "name": "Not allowed"}).status_code == 403
    assert employee.get("/api/v1/reports/").status_code == 403
    assert post(employee, "demo/share", {}).status_code == 403
    sale = mutate(employee, "sales/", {"items": [{"product_id": product["id"], "quantity": "10",
                                                "price_version": product["price_version"]}],
                                        "payments": [{"method": "cash", "amount": "1800"}]})
    assert sale.status_code == 201, sale.content
    assert "original_gross_profit" not in sale.json()
    assert Decimal(mutated_stock(owner, product["id"])) == Decimal(990)
    assert "gross_profit" in owner.get("/api/v1/dashboard/").json()
    assert "gross_profit" not in employee.get("/api/v1/dashboard/").json()


def mutated_stock(client, pk):
    return next(p["available"] for p in client.get("/api/v1/products/").json()["products"] if p["id"] == pk)


def test_separate_owner_and_manager_cannot_cross_tenants(settings):
    settings.PUBLIC_DEMO_ENABLED = True
    first = browser()
    assert join(first).status_code == 201
    second = browser()
    assert join(second).status_code == 201
    first_item = first.get("/api/v1/products/").json()["products"][0]["id"]
    assert mutate(second, "catalog/update/", {"product_id": first_item, "name": "Not allowed"}).status_code == 404
    manager = browser()
    link = post(first, "demo/share", {}).json()["link"]
    assert join(manager, "manager", link=link).status_code == 201
    assert mutate(manager, "catalog/update/", {"product_id": first_item, "name": "Not allowed"}).status_code == 403
    invalid = browser()
    assert join(invalid, "employee", link=link + "x").status_code == 400
