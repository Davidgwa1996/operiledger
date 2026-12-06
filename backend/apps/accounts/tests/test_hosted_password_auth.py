"""Hosted opt-in preserves email proof, tenancy, role controls and session revocation."""
from unittest.mock import patch

import pytest

from apps.accounts import signup
from apps.accounts.models import Membership, User

from .test_identity import browser, post, secret_password
from .test_local_workspace import mutate
from .test_team_invitations import accept, start

pytestmark = pytest.mark.django_db


def test_hosted_email_signup_and_password_only_role_controls(settings):
    settings.LOCAL_PASSWORD_ONLY = False
    settings.PASSWORD_ONLY_AUTH = True
    settings.OWNER_SIGNUP_MODE = "email"
    settings.OWNER_SIGNUP_PROVIDER = "brevo"
    settings.OWNER_SIGNUP_EMAIL_KEY = "synthetic-only"
    settings.OWNER_SIGNUP_FROM = "sender@example.test"
    settings.INVITATION_PUBLIC_ORIGIN = "https://app.example.test"
    settings.CSRF_TRUSTED_ORIGINS = ["https://app.example.test"]
    owner = browser()
    email, password = "hosted-owner@example.test", secret_password()
    assert owner.get("/api/v1/auth/owner-signup").json() == {"mode": "email", "local_password_only": True}
    with patch.object(signup, "send_verification") as send:
        assert post(owner, "owner-signup/start", {"email": email}).status_code == 200
    token = send.call_args.args[1]
    data = {"email": email, "token": token, "name": "Test owner", "password": password,
            "business_name": "Hosted synthetic store", "category": "Retail", "currency": "KES", "timezone": "UTC"}
    assert post(owner, "owner-signup/finish", data).status_code == 400
    assert post(browser(), "owner-signup/enroll", {"email": email, "token": token}).status_code == 400
    assert post(owner, "owner-signup/enroll", {"email": email, "token": token}).json() == {"local_password_only": True}
    result = post(owner, "owner-signup/finish", data)
    assert result.status_code == 201, result.content
    assert len(result.json()["recovery_codes"]) == 8
    user = User.objects.get(email=email)
    assert not user.totp_confirmed and not user.totp_ciphertext
    assert post(owner, "login", {"email": email, "password": "invalid"}).status_code == 403
    credentials = {"email": email, "password": password}
    assert post(owner, "login", credentials).json()["role"] == "owner"
    assert owner.session["mfa_verified_at"] == 0
    assert post(owner, "reauth", {"password": password}).status_code == 200
    item = {"sku": "BEANS", "name": "Beans", "unit": "kilograms", "price": "100"}
    assert mutate(owner, "products/", item).status_code == 201

    for role, grants in [("employee", []), ("manager", ["inventory"]), ("co_owner", [])]:
        staff_email, staff_password = f"{role}@example.test", secret_password()
        result = post(owner, "team-invitations", {"email": staff_email, "role": role,
                                                  "delivery": "copy", "permissions": grants})
        assert result.status_code == 201, result.content
        link = result.json()["link"]
        assert link.startswith("https://app.example.test/join#invite=")
        invite_token = link.split("#invite=")[1]
        staff = browser()
        assert accept(staff, invite_token, staff_email, staff_password).status_code == 400
        assert start(staff, invite_token, staff_email).status_code == 200
        assert accept(staff, invite_token, staff_email, staff_password).status_code == 201
        login = post(staff, "login", {"email": staff_email, "password": staff_password})
        assert login.status_code == 200 and login.json()["authenticated"]
        assert login.json()["role"] == ("owner" if role == "co_owner" else role)
        assert staff.session["mfa_verified_at"] == 0
        assert post(staff, "reauth", {"password": staff_password}).status_code == 200
        if role == "employee":
            assert staff.get("/api/v1/journals/").status_code == 403
            assert mutate(staff, "products/", item | {"sku": "NO"}).status_code == 403
            member = Membership.objects.get(user__email=staff_email)
            assert post(owner, f"members/{member.pk}", {"status": "suspended"}).status_code == 200
            assert staff.get("/api/v1/auth/session").json() == {"authenticated": False}
        elif role == "manager":
            assert "inventory" in login.json()["permissions"] and "reports" not in login.json()["permissions"]
        else:
            assert login.json()["co_owner"] is True
    assert post(owner, "account", {"action": "request_erasure", "password": password,
                                   "confirmation": "ERASE"}).status_code == 200
    settings.PASSWORD_ONLY_AUTH = False
    assert owner.get("/api/v1/auth/session").json() == {"authenticated": False}
    # Original owners created without MFA need a verified enrollment rollout before MFA is mandated again.
    assert post(owner, "login", credentials).status_code == 403
