"""Local convenience must not confer additional business permissions."""
import json
from uuid import uuid4

import pytest

from apps.accounts import signup
from apps.accounts.models import Membership, User
from apps.ledger.models import Product

from .test_identity import browser, post, secret_password

pytestmark = pytest.mark.django_db


def mutate(client, route, data):
    return client.post(
        "/api/v1/" + route, json.dumps(data), content_type="application/json",
        headers={"X-CSRFToken": client.cookies["csrftoken"].value, "Idempotency-Key": str(uuid4())},
    )


def new_owner(settings):
    settings.LOCAL_PASSWORD_ONLY = True
    settings.OWNER_SIGNUP_MODE = "local"
    client = browser()
    email = "local-owner@example.test"
    password = secret_password()
    token = signup.issue_token(email)
    assert post(client, "owner-signup/enroll", {"email": email, "token": "invalid"}).status_code == 400
    assert post(client, "owner-signup/enroll", {"email": email, "token": token}).json() == {
        "local_password_only": True,
    }
    data = {"email": email, "token": token, "name": "Test owner", "password": password,
            "business_name": "Test store", "category": "Retail", "currency": "KES", "timezone": "UTC"}
    assert post(client, "owner-signup/finish", data).status_code == 201
    credentials = {"email": email, "password": password}
    assert post(client, "login", credentials).json()["role"] == "owner"
    return client, credentials


def test_password_only_local_owner_requires_verified_email_and_does_not_forge_mfa(settings):
    client, credentials = new_owner(settings)
    user = User.objects.get(email=credentials["email"])
    assert not user.totp_confirmed
    assert client.session["mfa_verified_at"] == 0
    assert client.get("/api/v1/auth/session").json()["local_password_only"] is True
    assert post(client, "reauth", {"password": credentials["password"]}).status_code == 200
    assert client.session["mfa_verified_at"] == 0
    settings.LOCAL_PASSWORD_ONLY = False
    assert client.get("/api/v1/auth/session").json() == {"authenticated": False}
    assert post(client, "login", credentials).status_code == 403


def test_owner_edits_archives_and_employee_cannot_elevate_role(settings):
    owner, _ = new_owner(settings)
    product = mutate(owner, "products/", {"sku": "B", "name": "Beans", "unit": "kilograms", "price": "100"})
    assert product.status_code == 201, product.content
    pk = product.json()["id"]
    assert mutate(owner, "catalog/update/", {"product_id": pk, "name": "Red beans"}).status_code == 201
    assert Product.objects.get(pk=pk).name == "Red beans"
    invitation = post(owner, "invitations", {"email": "staff@example.test", "role": "employee"})
    assert invitation.status_code == 201
    staff = browser()
    password = secret_password()
    data = {"token": invitation.json()["token"], "name": "Staff", "password": password}
    assert post(staff, "register", {**data, "role": "manager"}).status_code == 400
    assert post(staff, "register", {**data, "role": "employee"}).status_code == 201
    membership = Membership.objects.get(user__email="staff@example.test")
    assert post(staff, "login", {"email": "staff@example.test", "password": password}).status_code == 403
    assert post(owner, f"members/{membership.pk}", {"status": "approved"}).status_code == 200
    assert post(staff, "login", {"email": "staff@example.test", "password": password}).json()["role"] == "employee"
    assert staff.get("/api/v1/products/").json()["products"][0]["name"] == "Red beans"
    assert "average_unit_cost" in owner.get("/api/v1/products/").json()["products"][0]
    assert "average_unit_cost" not in staff.get("/api/v1/products/").json()["products"][0]
    assert "average_unit_cost" not in staff.get("/api/v1/dashboard/").json()["products"][0]
    assert staff.get("/api/v1/stock-receipts/").status_code == 403
    assert mutate(staff, "catalog/update/", {"product_id": pk, "name": "Unauthorised"}).status_code == 403
    assert mutate(staff, "catalog/update/", {"product_id": pk, "active": False}).status_code == 403
    assert mutate(staff, "products/", {"sku": "X", "name": "Wrong", "unit": "pieces", "price": "1"}).status_code == 403
    assert staff.get("/api/v1/journals/").status_code == 403
    assert mutate(owner, "stock-receipts/", {"product_id": pk, "kind": "purchase", "quantity": "10", "purchase_unit_price": "75"}).status_code == 201
    sale = mutate(staff, "sales/", {"items": [{"product_id": pk, "quantity": "10", "price_version": 1}], "payments": [{"method": "cash", "amount": "1000"}]})
    assert sale.status_code == 201, sale.content
    assert "original_gross_profit" not in sale.json()
    assert "original_gross_profit" not in staff.get("/api/v1/sales/").json()["sales"][0]
    assert owner.get("/api/v1/sales/").json()["sales"][0]["original_gross_profit"] == "250.00"
    assert "gross_profit" not in staff.get("/api/v1/dashboard/").json()
    assert mutate(owner, "catalog/update/", {"product_id": pk, "active": False}).status_code == 201
    assert Product.objects.filter(pk=pk, active=False).exists()
    assert staff.get("/api/v1/products/").json()["products"] == []
    assert mutate(owner, "catalog/update/", {"product_id": pk, "active": True}).status_code == 201
    assert Product.objects.filter(pk=pk, active=True).exists()


def test_manager_needs_owner_grants(settings):
    owner, _ = new_owner(settings)
    invite = post(owner, "invitations", {"email": "manager@example.test", "role": "manager"})
    assert invite.status_code == 201
    manager = browser()
    password = secret_password()
    data = {"token": invite.json()["token"], "name": "Manager", "password": password, "role": "manager"}
    assert post(manager, "register", data).status_code == 201
    member = Membership.objects.get(user__email="manager@example.test")
    assert post(owner, f"members/{member.pk}", {"status": "approved", "permissions": []}).status_code == 200
    credentials = {"email": "manager@example.test", "password": password}
    assert post(manager, "login", credentials).json()["role"] == "manager"
    item = {"sku": "C", "name": "Cement", "unit": "bags", "price": "200"}
    assert mutate(manager, "products/", item).status_code == 403
    assert post(owner, f"members/{member.pk}", {
        "status": "approved", "permissions": ["inventory", "reports"],
    }).status_code == 200
    assert manager.get("/api/v1/auth/session").json() == {"authenticated": False}
    assert post(manager, "login", credentials).status_code == 200
    assert mutate(manager, "products/", item).status_code == 201
    assert "gross_profit" in manager.get("/api/v1/dashboard/").json()
