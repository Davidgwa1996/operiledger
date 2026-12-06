import json
import secrets
from datetime import timedelta
from io import StringIO
from unittest.mock import patch

import pyotp
import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError, transaction
from django.test import Client
from django.utils import timezone

from apps.accounts.factors import digest, enrollment_secret, recovery_codes
from apps.accounts.models import Invitation, Membership, RecoveryCode, SecurityEvent, User
from apps.business.models import Business

pytestmark = pytest.mark.django_db


def secret_password():
    return secrets.token_urlsafe(24)


def post(client, route, data, with_csrf=True):
    headers = {}
    if with_csrf and "csrftoken" in client.cookies:
        headers["X-CSRFToken"] = client.cookies["csrftoken"].value
    return client.post("/api/v1/auth/" + route, json.dumps(data), content_type="application/json", headers=headers)


def browser():
    client = Client(enforce_csrf_checks=True)
    assert client.get("/api/v1/auth/session").json() == {"authenticated": False}
    return client


@pytest.fixture
def owner():
    pwd = secret_password()
    user = User.objects.create_user("owner@example.test", pwd, name="Owner")
    business = Business.objects.create(name="Synthetic shop", owner=user)
    member = Membership.objects.create(business=business, user=user, role="owner", status="approved")
    secret = enrollment_secret(user)
    user.totp_confirmed = True
    user.save(update_fields=["totp_confirmed"])
    return member, pwd, secret


def login_owner(data):
    owner, password, secret = data
    client = browser()
    result = post(client, "login", {"email": owner.user.email, "password": password, "code": pyotp.TOTP(secret).now()})
    assert result.status_code == 200, result.content
    assert result.json()["role"] == "owner"
    return client


def employee(business, role="employee"):
    password = secret_password()
    user = User.objects.create_user(f"{secrets.token_hex(5)}@example.test", password, name="Synthetic staff")
    return Membership.objects.create(user=user, business=business, role=role, status="approved"), password


def test_owner_challenge_and_replay(owner):
    member, password, secret = owner
    client = browser()
    credentials = {"email": member.user.email.upper(), "password": password}
    challenge = post(client, "login", credentials).json()
    assert challenge == {"authenticated": False, "mfa_required": True}
    assert client.get("/api/v1/auth/session").json() == {"authenticated": False}
    credentials["code"] = pyotp.TOTP(secret).now()
    assert post(client, "login", credentials).json()["authenticated"]
    assert post(browser(), "login", credentials).status_code == 403
    assert bytes(User.objects.get(pk=member.user_id).totp_ciphertext) != secret.encode()
    assert "no-store" in client.get("/api/v1/auth/session").headers["Cache-Control"]


def test_csrf_required_on_login_and_logout(owner):
    member, password, _ = owner
    client = browser()
    response = post(client, "login", {"email": member.user.email, "password": password}, with_csrf=False)
    assert response.status_code == 403
    client = login_owner(owner)
    assert post(client, "logout", {}, with_csrf=False).status_code == 403
    assert post(client, "logout", {}).json() == {"authenticated": False}
    assert client.get("/api/v1/auth/session").json() == {"authenticated": False}


def test_owner_recovery_codes_single_use_and_audited(owner):
    member, password, _ = owner
    code = recovery_codes(member.user)[0]
    assert RecoveryCode.objects.filter(user=member.user, digest=digest("recovery", code)).exists()
    creds = {"email": member.user.email, "password": password, "code": code}
    assert post(browser(), "login", creds).json()["authenticated"]
    assert post(browser(), "login", creds).status_code == 403
    assert SecurityEvent.objects.filter(subject=member.user, action="recovery_code_used").count() == 1


def test_replace_lost_authenticator_preserves_old_factor_until_confirmed(owner):
    member, password, _ = owner
    client = login_owner(owner)
    codes = recovery_codes(member.user)
    replacement = post(client, "authenticator", {"password": password, "code": codes[0]})
    new_secret = replacement.json()["enrollment_secret"]
    assert post(client, "authenticator", {"new_code": "wrong"}).status_code == 403
    assert post(browser(), "login", {"email": member.user.email, "password": password, "code": codes[1]}).status_code == 200
    confirmation = post(client, "authenticator", {"new_code": pyotp.TOTP(new_secret).now()})
    assert len(confirmation.json()["recovery_codes"]) == 8
    assert post(browser(), "login", {"email": member.user.email, "password": password, "code": codes[2]}).status_code == 403
    assert SecurityEvent.objects.filter(action="authenticator_replaced").exists()


def test_invitation_review_revocation_and_no_resurrected_session(owner):
    actor = login_owner(owner)
    email = "staff@example.test"
    password = secret_password()
    invite = post(actor, "invitations", {"email": email, "role": "employee"})
    assert invite.status_code == 201
    registration = {"token": invite.json()["token"], "password": password, "name": "Staff"}
    applicant = browser()
    assert post(applicant, "register", registration | {"role": "manager"}).status_code == 400
    assert post(applicant, "register", registration).status_code == 201
    assert post(applicant, "register", registration).status_code == 400
    creds = {"email": email, "password": password}
    assert post(applicant, "login", creds).status_code == 403
    member = Membership.objects.get(user__email=email)
    route = f"members/{member.pk}"
    assert post(actor, route, {"status": "approved"}).status_code == 200
    assert post(applicant, "login", creds).json()["role"] == "employee"
    assert applicant.get("/api/v1/auth/members").status_code == 403
    assert post(applicant, route, {"status": "approved", "permissions": ["reports"]}).status_code == 403
    assert post(actor, route, {"status": "suspended"}).status_code == 200
    assert post(actor, route, {"status": "approved"}).status_code == 200
    assert applicant.get("/api/v1/auth/session").json() == {"authenticated": False}
    assert post(applicant, "login", creds).json()["authenticated"]
    assert post(actor, route, {"status": "revoked"}).status_code == 200
    assert post(applicant, "login", creds).status_code == 403


def test_expired_invitation_rejected(owner):
    actor = login_owner(owner)
    token = post(actor, "invitations", {"email": "expired@example.test", "role": "employee"}).json()["token"]
    Invitation.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    response = post(browser(), "register", {"token": token, "password": secret_password(), "name": "Expired"})
    assert response.status_code == 400
    assert not User.objects.filter(email="expired@example.test").exists()


def test_manager_mfa_enrollment_and_scoped_grants(owner):
    manager, password = employee(owner[0].business, role="manager")
    client = browser()
    creds = {"email": manager.user.email, "password": password}
    challenge = post(client, "login", creds).json()
    assert challenge["mfa_required"]
    assert client.get("/api/v1/auth/session").json() == {"authenticated": False}
    result = post(client, "login", creds | {"code": pyotp.TOTP(challenge["enrollment_secret"]).now()}).json()
    assert result["role"] == "manager"
    assert "reports" not in result["permissions"] and "employees" not in result["permissions"]
    assert len(result["recovery_codes"]) == 8
    actor = login_owner(owner)
    assert post(actor, f"members/{manager.pk}", {"status": "approved", "permissions": ["employees"]}).status_code == 200
    assert client.get("/api/v1/auth/session").json() == {"authenticated": False}
    assert post(client, "login", creds | {"code": result["recovery_codes"][0]}).json()["authenticated"]
    assert post(client, f"members/{manager.pk}", {"status": "approved", "permissions": ["reports"]}).status_code == 403
    assert post(client, f"members/{owner[0].pk}", {"status": "suspended"}).status_code == 403
    assert post(client, "invitations", {"email": "mgr@example.test", "role": "manager"}).status_code == 403


def test_recent_auth_required_to_change_privileges(owner):
    client = login_owner(owner)
    session = client.session
    session["mfa_verified_at"] -= 601
    session.save()
    invite = {"role": "employee", "email": "next@example.test"}
    assert post(client, "invitations", invite).status_code == 403
    code = recovery_codes(owner[0].user)[0]
    result = post(client, "reauth", {"password": owner[1], "code": code})
    assert result.status_code == 200
    assert post(client, "invitations", invite).status_code == 201


def test_approval_and_directory_are_tenant_scoped(owner):
    actor = login_owner(owner)
    other = User.objects.create_user("other@example.test", secret_password())
    other_business = Business.objects.create(name="Other shop", owner=other)
    target, _ = employee(other_business)
    assert post(actor, f"members/{target.pk}", {"status": "suspended"}).status_code == 404
    assert all(row["id"] != target.pk for row in actor.get("/api/v1/auth/members").json()["results"])


def test_rate_limit_persists_across_browsers(owner):
    for _ in range(12):
        assert post(browser(), "login", {"email": owner[0].user.email, "password": "invalid"}).status_code == 403
    result = post(browser(), "login", {"email": owner[0].user.email, "password": owner[1]})
    assert result.status_code == 429
    assert result.headers["Retry-After"] == "600"


def test_password_recovery_requires_code_and_invalidates_sessions(owner):
    member, password = employee(owner[0].business)
    code = recovery_codes(member.user)[0]
    active = browser()
    creds = {"email": member.user.email, "password": password}
    assert post(active, "login", creds).json()["authenticated"]
    data = {"email": member.user.email, "new_password": secret_password(), "recovery_code": code}
    assert post(browser(), "recover", data | {"recovery_code": secrets.token_hex(12)}).status_code == 403
    assert post(browser(), "recover", data).status_code == 200
    assert active.get("/api/v1/auth/session").json() == {"authenticated": False}
    assert post(browser(), "recover", data).status_code == 403
    assert post(browser(), "login", creds).status_code == 403


def test_security_events_append_only_and_original_owner_protected(owner):
    member, _, _ = owner
    event = SecurityEvent.objects.create(business=member.business, actor=member.user, subject=member.user, action="test")
    with pytest.raises(DatabaseError), transaction.atomic():
        SecurityEvent.objects.filter(pk=event.pk).update(action="changed")
    with pytest.raises(DatabaseError), transaction.atomic():
        SecurityEvent.objects.filter(pk=event.pk).delete()
    other, _ = employee(member.business)
    with pytest.raises(DatabaseError), transaction.atomic():
        Business.objects.filter(pk=member.business_id).update(owner_id=other.user_id)
    with pytest.raises(DatabaseError), transaction.atomic():
        Membership.objects.filter(pk=member.pk).update(status="revoked")


def test_bootstrap_requires_private_interactive_tty():
    with patch("sys.stdin.isatty", return_value=False), pytest.raises(CommandError, match="private interactive"):
        call_command("bootstrap_owner")


def test_interactive_bootstrap_requires_mfa_and_cannot_replace_owner():
    class TerminalBuffer(StringIO):
        def isatty(self):
            return True

    password = secret_password()
    def secret_prompt(prompt):
        if "authenticator code" in prompt:
            return pyotp.TOTP(enrollment_secret(User.objects.get(email="first@example.test"))).now()
        return password

    with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", side_effect=[
        "first@example.test", "Workshop", "KES", "Africa/Nairobi",
    ]), patch("getpass.getpass", side_effect=secret_prompt):
        call_command("bootstrap_owner", stdout=TerminalBuffer())
        with pytest.raises(CommandError, match="already been created"):
            call_command("bootstrap_owner", stdout=TerminalBuffer())
    member = Membership.objects.get(role="owner")
    assert member.user.check_password(password)
    assert member.user.totp_confirmed
    assert member.business.owner_id == member.user_id
    assert member.user.recovery_codes.count() == 8
    assert SecurityEvent.objects.filter(action="original_owner_bootstrapped").exists()


def test_personal_owner_actions_require_fresh_factor(owner):
    member, password, _ = owner
    client = login_owner(owner)
    data = {"action": "sign_out_all", "password": password}
    assert post(client, "account", data).status_code == 400
    assert post(client, "account", {**data, "code": "wrong"}).status_code == 403
    code = recovery_codes(member.user)[0]
    assert post(client, "account", {**data, "code": code}).json() == {"status": "signed_out", "authenticated": False}
    assert client.get("/api/v1/auth/session").json() == {"authenticated": False}
