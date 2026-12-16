"""Exercise the real invitation endpoints against isolated PostgreSQL."""
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.db import DatabaseError, transaction
from django.test import RequestFactory
from django.utils import timezone

from apps.accounts import invitations, signup
from apps.accounts.models import Invitation, Membership, SecurityEvent, User
from apps.business.models import Business

from .test_identity import browser, post, secret_password
from .test_local_workspace import mutate, new_owner

pytestmark = pytest.mark.django_db


@pytest.fixture
def setup_team(settings):
    owner, credentials = new_owner(settings)
    settings.OWNER_SIGNUP_PROVIDER = "brevo"
    settings.OWNER_SIGNUP_EMAIL_KEY = "synthetic-only"
    settings.OWNER_SIGNUP_FROM = "sender@example.test"
    settings.INVITATION_PUBLIC_ORIGIN = "http://localhost:18000"
    return owner, credentials


def issue(owner, email, role="employee", permissions=None, delivery="copy"):
    result = post(owner, "team-invitations", {"email": email, "role": role, "delivery": delivery,
                                             "permissions": permissions or []})
    assert result.status_code == 201, result.content
    assert result.json()["link"].startswith("http://localhost:18000/join#invite=")
    return result.json(), result.json()["link"].split("#invite=")[1]


def start(client, token, email, code="123456"):
    with patch.object(signup, "send_message") as send, patch.object(signup, "generate_email_code", return_value=code):
        result = post(client, "invitation/start", {"token": token, "email": email})
    if result.status_code == 200:
        assert send.call_args.args[0] == email
        assert code in send.call_args.args[2]
    return result


def accept(client, token, email, password, code="123456", **extra):
    return post(client, "invitation/accept", {"token": token, "email": email, "code": code,
                                             "password": password, **extra})


def test_copied_invitation_requires_email_and_allows_normal_sign_in(setup_team):
    owner, _ = setup_team
    email, password = "team-staff@example.test", secret_password()
    record, token = issue(owner, email)
    client = browser()
    assert post(client, "register", {"token": token, "name": "Bypass", "password": password}).status_code == 400
    assert start(client, token, "wrong@example.test").status_code == 400
    assert accept(client, token, email, password).status_code == 400
    assert start(client, token, email).status_code == 200
    assert accept(browser(), token, email, password).status_code == 400
    assert accept(client, token, email, password, role="co_owner").status_code == 400
    assert accept(client, token, email, password).status_code == 201
    assert Invitation.objects.get(pk=record["id"]).used_at is not None
    assert accept(client, token, email, password).status_code == 400
    session = post(client, "login", {"email": email, "password": password}).json()
    assert session["role"] == "employee"
    assert client.get("/api/v1/journals/").status_code == 403
    assert mutate(client, "products/", {"sku": "X", "name": "Wrong", "unit": "pieces", "price": "1"}).status_code == 403
    assert post(client, "team-invitations", {"email": "other@example.test", "role": "co_owner", "delivery": "copy"}).status_code == 403


def test_admin_email_delivery_and_grants(setup_team):
    owner, _ = setup_team
    email, password = "team-admin@example.test", secret_password()
    with patch.object(signup, "send_message") as send:
        record, token = issue(owner, email, "manager", ["inventory", "reports"], "email")
    assert record["email_sent"] is True
    assert record["link"] in send.call_args.args[2]
    client = browser()
    assert start(client, token, email).status_code == 200
    assert accept(client, token, email, password).status_code == 201
    session = post(client, "login", {"email": email, "password": password}).json()
    assert session["role"] == "manager"
    assert {"inventory", "reports"} <= set(session["permissions"])
    assert "employees" not in session["permissions"]
    assert mutate(client, "products/", {"sku": "A", "name": "Beans", "unit": "kilograms", "price": "100"}).status_code == 201
    assert "gross_profit" in client.get("/api/v1/dashboard/").json()


def test_co_owner_has_operational_authority_and_founder_is_protected(setup_team):
    owner, credentials = setup_team
    email, password = "team-co-owner@example.test", secret_password()
    _, token = issue(owner, email, "co_owner")
    client = browser()
    assert start(client, token, email).status_code == 200
    assert accept(client, token, email, password).status_code == 201
    session = post(client, "login", {"email": email, "password": password}).json()
    founder = Membership.objects.get(user__email=credentials["email"])
    partner = Membership.objects.get(user__email=email)
    assert partner.role == "co_owner" and partner.business_id == founder.business_id
    assert session["role"] == "owner" and session["co_owner"] is True
    assert set(session["permissions"]) == set(owner.get("/api/v1/auth/session").json()["permissions"])
    assert post(client, f"members/{founder.pk}", {"status": "revoked"}).status_code == 403
    assert post(client, "team-invitations", {"email": "third@example.test", "role": "co_owner", "delivery": "copy"}).status_code == 403
    with pytest.raises(DatabaseError), transaction.atomic():
        Membership.objects.filter(pk=partner.pk).update(role="owner")
    assert post(owner, f"members/{partner.pk}", {"status": "suspended"}).status_code == 200
    assert client.get("/api/v1/auth/session").json() == {"authenticated": False}


def test_revoke_expire_resend_and_delivery_failure(setup_team):
    owner, _ = setup_team
    email = "team-resend@example.test"
    old, token = issue(owner, email)
    record, fresh = issue(owner, email)
    assert Invitation.objects.get(pk=old["id"]).revoked_at is not None
    client = browser()
    assert start(client, token, email).status_code == 400
    assert start(client, fresh, email, "111111").status_code == 200
    assert start(client, fresh, email, "222222").status_code == 200
    assert accept(client, fresh, email, secret_password(), "111111").status_code == 400
    assert post(owner, f"team-invitations/{record['id']}/revoke", {}).status_code == 200
    assert accept(client, fresh, email, secret_password(), "222222").status_code == 400
    with patch.object(signup, "send_message", side_effect=OSError("test delivery failure")):
        record, expired = issue(owner, email, delivery="email")
    assert record["email_sent"] is False
    Invitation.objects.filter(pk=record["id"]).update(expires_at=timezone.now() - timedelta(seconds=1))
    assert start(client, expired, email).status_code == 400
    assert not User.objects.filter(email=email).exists()


def test_cross_business_invitation_is_not_visible_or_revocable(setup_team):
    owner, _ = setup_team
    record, _ = issue(owner, "tenant-staff@example.test")
    password = secret_password()
    user = User.objects.create_user("second-owner@example.test", password, name="Second owner")
    business = Business.objects.create(name="Unrelated business", owner=user)
    Membership.objects.create(business=business, user=user, role="owner", status="approved")
    client = browser()
    assert post(client, "login", {"email": user.email, "password": password}).status_code == 200
    assert client.get("/api/v1/auth/team-invitations/list").json() == {"results": []}
    assert post(client, f"team-invitations/{record['id']}/revoke", {}).status_code == 404
    assert Invitation.objects.get(pk=record["id"]).revoked_at is None


def test_co_owner_requires_authenticator_outside_local_mode(setup_team, settings):
    owner, _ = setup_team
    email, password = "production-partner@example.test", secret_password()
    _, token = issue(owner, email, "co_owner")
    client = browser()
    assert start(client, token, email).status_code == 200
    assert accept(client, token, email, password).status_code == 201
    settings.LOCAL_PASSWORD_ONLY = False
    result = post(client, "login", {"email": email, "password": password})
    assert result.status_code == 200
    assert result.json()["authenticated"] is False
    assert result.json()["mfa_required"] is True
    assert result.json()["enrollment_secret"]


def join_staff(owner, email, role="employee", permissions=None):
    _, token = issue(owner, email, role, permissions)
    client = browser()
    password = secret_password()
    assert start(client, token, email).status_code == 200
    assert accept(client, token, email, password).status_code == 201
    assert post(client, "login", {"email": email, "password": password}).json()["authenticated"]
    return client, Membership.objects.get(user__email=email), password


def test_employee_removal_revokes_sessions_and_retains_identity(setup_team):
    owner, _ = setup_team
    staff, member, password = join_staff(owner, "departing@example.test")
    second = browser()
    assert post(second, "login", {"email": member.user.email, "password": password}).json()["authenticated"]
    result = post(owner, f"members/{member.pk}", {"status": "revoked", "reason": "Resigned"})
    assert result.status_code == 200, result.content
    member.refresh_from_db()
    assert member.status == "revoked" and member.session_version == 2
    assert User.objects.filter(pk=member.user_id).exists()
    assert SecurityEvent.objects.filter(subject=member.user, action="membership_changed", details__reason="Resigned").exists()
    for client in (staff, second):
        assert client.get("/api/v1/products/").status_code == 403
        assert client.get("/api/v1/auth/session").json() == {"authenticated": False}
        assert post(client, "login", {"email": member.user.email, "password": password}).status_code == 403
    assert post(owner, f"members/{member.pk}", {"status": "approved"}).status_code == 400
    assert member.pk not in [m["id"] for m in owner.get("/api/v1/auth/members?view=current").json()["results"]]
    assert member.pk in [m["id"] for m in owner.get("/api/v1/auth/members?view=former").json()["results"]]


def test_admin_removal_requires_team_permission_and_cannot_remove_owners(setup_team):
    owner, credentials = setup_team
    admin, manager, _ = join_staff(owner, "team-lead@example.test", "manager", ["employees"])
    restricted, _, _ = join_staff(owner, "limited-lead@example.test", "manager", ["inventory"])
    staff, member, _ = join_staff(owner, "staff-leaving@example.test")
    founder = Membership.objects.get(user__email=credentials["email"])
    assert post(restricted, f"members/{member.pk}", {"status": "revoked"}).status_code == 403
    assert post(staff, f"members/{member.pk}", {"status": "revoked"}).status_code == 403
    assert post(admin, f"members/{founder.pk}", {"status": "revoked"}).status_code == 403
    assert post(admin, f"members/{manager.pk}", {"status": "revoked"}).status_code == 403
    assert post(admin, f"members/{member.pk}", {"status": "revoked", "reason": "Contract ended"}).status_code == 200
    invite, token = issue(admin, "pending-offboard@example.test")
    assert post(owner, f"members/{manager.pk}", {"status": "revoked"}).status_code == 200
    assert Invitation.objects.get(pk=invite["id"]).revoked_at is not None
    assert start(browser(), token, "pending-offboard@example.test").status_code == 400


@pytest.mark.parametrize(("secure", "configured", "expected"), [
    (False, "http://localhost:18000", "http://localhost:18000"),
    (False, "http://127.0.0.1:18000/", "http://127.0.0.1:18000"),
    (False, "", "http://localhost:18000"),
    (True, "", None),
    (True, "http://localhost:18000", None),
    (True, "http://app.example.test", None),
    (True, "https://app.example.test/", "https://app.example.test"),
    (False, "https://app.example.test", "https://app.example.test"),
    (False, "http://app.example.test", None),
    (True, "https://untrusted.example.test", None),
    (True, "https://app.example.test/path", None),
    (True, "https://user:pass@app.example.test", None),
    (False, "http://localhost:18000?unexpected=1", None),
    (False, "http://localhost:18000#unexpected", None),
])
def test_invitation_origin_policy(settings, secure, configured, expected):
    settings.SESSION_COOKIE_SECURE = secure
    settings.INVITATION_PUBLIC_ORIGIN = configured
    settings.CSRF_TRUSTED_ORIGINS = ["https://app.example.test"]
    settings.ALLOWED_HOSTS = ["localhost"]
    request = RequestFactory().get("/", HTTP_HOST="localhost:18000")
    if expected is None:
        with pytest.raises(ValidationError):
            invitations.origin(request)
    else:
        assert invitations.origin(request) == expected


def test_preview_and_direct_join_keep_invited_role(setup_team):
    owner, _ = setup_team
    email = "direct-join@example.test"
    record, token = issue(owner, email)
    client = browser()
    preview = post(client, "invitation/preview", {"token": token})
    assert preview.status_code == 200
    info = preview.json()
    assert info["email"] == email and info["role"] == "employee"
    assert info["business"] == owner.get("/api/v1/auth/session").json()["business"]["name"]
    assert Invitation.objects.get(pk=record["id"]).used_at is None
    assert start(client, token, email).status_code == 200
    result = accept(client, token, email, secret_password(), name="New staff", open_workspace=True)
    assert result.status_code == 201
    assert result.json()["session"]["role"] == "employee"
    assert client.get("/api/v1/auth/session").json()["authenticated"] is True
    assert client.get("/api/v1/journals/").status_code == 403
    assert post(browser(), "invitation/preview", {"token": token}).status_code == 400


def test_direct_join_respects_mfa_policy(setup_team, settings):
    owner, _ = setup_team
    email = "direct-manager@example.test"
    _, token = issue(owner, email, "manager", ["inventory"])
    client = browser()
    assert start(client, token, email).status_code == 200
    settings.LOCAL_PASSWORD_ONLY = False
    settings.PASSWORD_ONLY_AUTH = False
    result = accept(client, token, email, secret_password(), name="New manager", open_workspace=True)
    assert result.status_code == 201
    assert "session" not in result.json()
    assert client.get("/api/v1/auth/session").json() == {"authenticated": False}


def test_email_delivery_category_is_safe(setup_team):
    owner, _ = setup_team
    with patch.object(signup, "send_message", side_effect=signup.EmailDeliveryError("authentication_or_ip")):
        record, _ = issue(owner, "delivery-error@example.test", delivery="email")
    assert record["email_sent"] is False
    assert record["email_delivery"] == "authentication_or_ip"


def test_direct_join_manager_with_password_only_uses_assigned_grants(setup_team):
    owner, _ = setup_team
    email = "direct-admin@example.test"
    _, token = issue(owner, email, "manager", ["inventory"])
    client = browser()
    assert start(client, token, email).status_code == 200
    result = accept(client, token, email, secret_password(), name="New manager", open_workspace=True)
    assert result.status_code == 201
    session = result.json()["session"]
    assert session["role"] == "manager"
    assert "inventory" in session["permissions"]
    assert "reports" not in session["permissions"]
    assert client.get("/api/v1/auth/session").json()["authenticated"] is True
