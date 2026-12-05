import json
import secrets
from unittest.mock import patch

import pyotp
import pytest

from apps.accounts import signup
from apps.accounts.models import Membership, RecoveryCode, User
from apps.business.models import Business
from apps.expenses.models import Category
from apps.ledger.models import Unit

from .test_identity import browser, post

pytestmark = pytest.mark.django_db


def verify(client, email):
    token = signup.issue_token(email)
    response = post(client, "owner-signup/enroll", {"email": email, "token": token})
    assert response.status_code == 200, response.content
    secret = response.json()["enrollment_secret"]
    return token, secret


def form(email, token, secret):
    return {"email": email, "token": token, "name": "Synthetic owner", "password": secrets.token_urlsafe(24),
            "business_name": "Independent synthetic store", "category": "Retail", "currency": "KES",
            "timezone": "Africa/Nairobi", "code": pyotp.TOTP(secret).now()}


def test_signup_disabled_and_csrf(settings):
    client = browser()
    assert post(client, "owner-signup/start", {"email": "new@example.test"}).status_code == 403
    settings.OWNER_SIGNUP_MODE = "local"
    assert post(client, "owner-signup/start", {"email": "new@example.test"}, with_csrf=False).status_code == 403
    assert post(client, "owner-signup/start", {"email": "new@example.test"}).json() == {"status": "verification_requested"}
    assert not User.objects.exists()


def test_signup_is_atomic_and_isolated(settings):
    settings.OWNER_SIGNUP_MODE = "local"
    old_user = User.objects.create_user("old@example.test", secrets.token_urlsafe(24))
    old_business = Business.objects.create(name="Other tenant", owner=old_user)
    old_member = Membership.objects.create(business=old_business, user=old_user, role="owner", status="approved")
    client = browser()
    email = "new@example.test"
    token, secret = verify(client, email)
    data = form(email, token, secret)
    invalid = {**data, "code": "nototp"}
    assert post(client, "owner-signup/finish", invalid).status_code == 400
    assert not User.objects.filter(email=email).exists()
    assert Business.objects.count() == 1
    assert post(browser(), "owner-signup/finish", data).status_code == 400
    assert post(client, "owner-signup/finish", {**data, "role": "manager"}).status_code == 400
    response = post(client, "owner-signup/finish", data)
    assert response.status_code == 201, response.content
    user = User.objects.get(email=email)
    member = Membership.objects.get(user=user)
    assert member.role == "owner" and member.status == "approved"
    assert member.business_id != old_business.pk and member.business.owner_id == user.pk
    assert user.totp_confirmed and bytes(user.totp_ciphertext) != secret.encode()
    assert user.check_password(data["password"])
    assert Unit.objects.filter(business=member.business).exists()
    assert Category.objects.filter(business=member.business).exists()
    assert len(response.json()["recovery_codes"]) == RecoveryCode.objects.filter(user=user).count() == 8
    assert client.get("/api/v1/auth/session").json() == {"authenticated": False}
    assert post(client, "owner-signup/finish", data).status_code == 400
    assert post(browser(), "owner-signup/enroll", {"email": email, "token": token}).status_code == 400
    assert post(client, "login", {"email": email, "password": data["password"], "code": data["code"]}).status_code == 403
    result = post(client, "login", {"email": email, "password": data["password"], "code": response.json()["recovery_codes"][0]})
    assert result.status_code == 200, result.content
    assert result.json()["membership_id"] == member.pk
    listing = client.get("/api/v1/auth/members").json()
    assert [record["id"] for record in listing["results"]] == [member.pk]
    assert post(client, f"members/{old_member.pk}", {"status": "revoked"}).status_code == 404
    assert Business.objects.filter(pk=old_business.pk, owner=old_user).exists()


def test_signup_invalid_proof_and_password(settings):
    settings.OWNER_SIGNUP_MODE = "local"
    client = browser()
    email = "new@example.test"
    token = signup.issue_token(email)
    assert post(client, "owner-signup/enroll", {"email": "other@example.test", "token": token}).status_code == 400
    with patch.object(signup, "TOKEN_AGE", -1):
        assert post(client, "owner-signup/enroll", {"email": email, "token": token}).status_code == 400
    token, secret = verify(client, email)
    assert post(client, "owner-signup/finish", {**form(email, token, secret), "password": "weak"}).status_code == 400
    assert post(client, "owner-signup/finish", {**form(email, token, secret), "timezone": "Not/AZone"}).status_code == 400
    assert not User.objects.exists() and not Business.objects.exists()


def test_email_transport_failure_and_no_proof_leak(settings):
    settings.OWNER_SIGNUP_MODE = "email"
    client = browser()
    with patch.object(signup, "send_verification") as send:
        result = post(client, "owner-signup/start", {"email": "new@example.test"})
        assert result.json() == {"status": "verification_requested"}
        email, token = send.call_args.args
        assert email == "new@example.test" and len(token) == 6 and token.isdigit()
        assert token not in result.content.decode()
        assert token not in client.session["owner_signup_challenge"].values()
        assert post(browser(), "owner-signup/enroll", {"email": email, "token": token}).status_code == 400
        assert post(client, "owner-signup/enroll", {"email": email, "token": token}).status_code == 200
    with patch.object(signup, "send_verification", side_effect=OSError("unavailable")):
        assert post(client, "owner-signup/start", {"email": "new@example.test"}).status_code == 503
    assert not User.objects.exists()


def test_email_code_resend_expiry_and_attempt_limit(settings):
    settings.OWNER_SIGNUP_MODE = "email"
    client = browser()
    email = "code@example.test"
    with patch.object(signup, "send_verification"), patch.object(signup, "generate_email_code", side_effect=["123456", "654321"]):
        assert post(client, "owner-signup/start", {"email": email}).status_code == 200
        assert post(client, "owner-signup/start", {"email": email}).status_code == 200
    assert post(client, "owner-signup/enroll", {"email": email, "token": "123456"}).status_code == 400
    with patch.object(signup, "time", return_value=client.session["owner_signup_challenge"]["expires"] + 1):
        assert post(client, "owner-signup/enroll", {"email": email, "token": "654321"}).status_code == 400
    for _ in range(3):
        assert post(client, "owner-signup/enroll", {"email": email, "token": "111111"}).status_code == 400
    assert post(client, "owner-signup/enroll", {"email": email, "token": "654321"}).status_code == 429


def test_brevo_https_transport(settings):
    settings.OWNER_SIGNUP_PROVIDER = "brevo"
    settings.OWNER_SIGNUP_EMAIL_KEY = "synthetic-api-key"
    settings.OWNER_SIGNUP_FROM = "sender@example.test"
    with patch.object(signup, "urlopen") as transport:
        transport.return_value.__enter__.return_value.status = 201
        signup.send_verification("recipient@example.test", "123456")
    request = transport.call_args.args[0]
    assert request.full_url == "https://api.brevo.com/v3/smtp/email"
    assert request.get_header("Api-key") == "synthetic-api-key"
    body = json.loads(request.data)
    assert body["sender"] == {"name": "OperiLedger", "email": "sender@example.test"}
    assert body["to"] == [{"email": "recipient@example.test"}]
    assert "123456" in body["textContent"]


def test_signup_daily_budget(settings):
    settings.OWNER_SIGNUP_MODE = "email"
    settings.OWNER_SIGNUP_DAILY_LIMIT = 1
    with patch.object(signup, "send_verification") as send:
        assert post(browser(), "owner-signup/start", {"email": "one@example.test"}).status_code == 200
        assert post(browser(), "owner-signup/start", {"email": "two@example.test"}).status_code == 429
        send.assert_called_once()


def test_email_signup_complete(settings):
    settings.OWNER_SIGNUP_MODE = "email"
    client = browser()
    email = "real-flow@example.test"
    with patch.object(signup, "send_verification") as send:
        assert post(client, "owner-signup/start", {"email": email}).status_code == 200
        token = send.call_args.args[1]
    response = post(client, "owner-signup/enroll", {"email": email, "token": token})
    assert response.status_code == 200, response.content
    response = post(client, "owner-signup/finish", form(email, token, response.json()["enrollment_secret"]))
    assert response.status_code == 201, response.content
    assert "owner_signup_challenge" not in client.session
    assert User.objects.filter(email=email).count() == 1
    assert Membership.objects.filter(user__email=email, role="owner", status="approved").count() == 1
