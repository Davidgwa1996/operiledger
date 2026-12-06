from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.factors import digest, recovery_codes
from apps.accounts.models import Invitation, Membership, SecurityEvent
from apps.catalog.services import create_product
from apps.ledger.models import Journal, Sale
from apps.ledger.test_posting import order, run
from apps.sales.services import sell

from .test_identity import browser, employee, post, secret_password
from .test_local_workspace import new_owner

pytestmark = pytest.mark.django_db


def login_staff(member, password):
    client = browser()
    response = post(client, "login", {"email": member.user.email, "password": password})
    assert response.status_code == 200, response.content
    return client


@pytest.mark.parametrize("role", ["employee", "manager", "co_owner"])
def test_self_closure_preserves_sales_and_revokes_all_access(settings, role):
    owner, credentials = new_owner(settings)
    founder = Membership.objects.get(user__email=credentials["email"])
    staff, password = employee(founder.business, role=role)
    first = login_staff(staff, password)
    second = login_staff(staff, password)
    product = str(run(founder, create_product, {
        "sku": "SERVICE", "name": "Test service", "unit": "pieces", "price": "10", "tracks_stock": False,
    }))
    sale_id = run(staff, sell, order(product, "1", "10"))
    journals_before = Journal.objects.filter(business=founder.business).count()
    invitation = Invitation.objects.create(
        business=founder.business, issued_by=staff, email="pending@example.test", role="employee",
        digest=digest("invitation", secret_password()), expires_at=timezone.now() + timedelta(days=1),
    )
    recovery_codes(staff.user)
    assert first.get("/api/v1/auth/account").json()["email"] == staff.user.email
    body = {"action": "close_account", "password": password, "confirmation": "CLOSE"}
    assert post(first, "account", {**body, "password": "incorrect"}).status_code == 403
    assert post(first, "account", {**body, "confirmation": "NO"}).status_code == 400
    assert post(first, "account", body, with_csrf=False).status_code == 403
    result = post(first, "account", body)
    assert result.status_code == 200, result.content
    assert result.json() == {"status": "account_closed", "authenticated": False}
    staff.refresh_from_db()
    staff.user.refresh_from_db()
    invitation.refresh_from_db()
    assert staff.status == "revoked" and not staff.user.is_active and not staff.user.has_usable_password()
    assert invitation.revoked_at is not None
    assert not staff.user.recovery_codes.filter(used_at__isnull=True).exists()
    assert Sale.objects.filter(pk=sale_id, actor=staff).exists()
    assert Journal.objects.filter(business=founder.business).count() == journals_before
    assert SecurityEvent.objects.filter(subject=staff.user, action="personal_account_closed").exists()
    assert second.get("/api/v1/products/").status_code == 403
    assert second.get("/api/v1/auth/session").json() == {"authenticated": False}
    assert post(second, "login", {"email": staff.user.email, "password": password}).status_code == 403
    assert owner.get("/api/v1/auth/session").json()["authenticated"]


def test_founder_closure_is_recorded_but_cannot_orphan_business(settings):
    owner, credentials = new_owner(settings)
    body = {"password": credentials["password"], "confirmation": "CLOSE"}
    assert post(owner, "account", {**body, "action": "close_account"}).status_code == 400
    for _ in range(2):
        result = post(owner, "account", {**body, "action": "request_closure"})
        assert result.json() == {"status": "closure_requested"}
    assert SecurityEvent.objects.filter(action="account_closure_requested").count() == 1
    assert owner.get("/api/v1/auth/account").json()["closure_requested_at"]
    assert owner.get("/api/v1/auth/session").json()["authenticated"]


def test_password_change_and_sign_out_all_invalidate_sessions(settings):
    owner, credentials = new_owner(settings)
    founder = Membership.objects.get(user__email=credentials["email"])
    staff, password = employee(founder.business)
    first = login_staff(staff, password)
    second = login_staff(staff, password)
    assert post(first, "account", {"action": "sign_out_all", "password": password}).status_code == 200
    assert second.get("/api/v1/auth/session").json() == {"authenticated": False}
    first = login_staff(staff, password)
    second = login_staff(staff, password)
    new_password = secret_password()
    result = post(first, "account", {"action": "change_password", "password": password, "new_password": new_password})
    assert result.status_code == 200, result.content
    assert second.get("/api/v1/auth/session").json() == {"authenticated": False}
    assert post(second, "login", {"email": staff.user.email, "password": password}).status_code == 403
    assert login_staff(staff, new_password).get("/api/v1/auth/account").json()["email"] == staff.user.email
    assert owner.get("/api/v1/auth/session").json()["authenticated"]


def test_account_api_cannot_target_another_user(settings):
    owner, credentials = new_owner(settings)
    founder = Membership.objects.get(user__email=credentials["email"])
    staff, password = employee(founder.business)
    client = login_staff(staff, password)
    assert browser().get("/api/v1/auth/account").status_code == 403
    assert post(client, "account", {"action": "close_account", "password": password,
                                    "confirmation": "CLOSE", "user_id": founder.user_id}).status_code == 400
    assert owner.get("/api/v1/auth/session").json()["authenticated"]


def test_personal_erasure_request_is_recorded_without_erasing_records(settings):
    owner, credentials = new_owner(settings)
    founder = Membership.objects.get(user__email=credentials["email"])
    staff, password = employee(founder.business)
    client = login_staff(staff, password)
    body = {"action": "request_erasure", "password": password, "confirmation": "ERASE"}
    assert post(client, "account", {**body, "confirmation": "CLOSE"}).status_code == 400
    for _ in range(2):
        assert post(client, "account", body).json() == {"status": "erasure_requested"}
    assert SecurityEvent.objects.filter(subject=staff.user, action="personal_erasure_requested").count() == 1
    assert client.get("/api/v1/auth/account").json()["erasure_requested_at"]
    assert client.get("/api/v1/auth/session").json()["authenticated"]
    assert owner.get("/api/v1/auth/session").json()["authenticated"]
