"""Self-service owner registration, independent of employee invitations."""
import hmac
import json
import logging
import secrets
from datetime import UTC, datetime, timedelta
from time import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pyotp
from cryptography.fernet import Fernet
from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import JsonResponse

from apps.business.currencies import CURRENCIES
from apps.business.models import Business
from apps.catalog.units import seed

from .access import password_only_auth
from .factors import audit, consume_totp, digest, recovery_codes
from .http import endpoint, payload, string
from .models import AuthThrottle, Membership, User
from .throttle import allow_attempt
from .views import limited

logger = logging.getLogger(__name__)

TOKEN_AGE = 1200


class EmailDeliveryError(OSError):
    """Safe category only: no provider response body or credentials."""

# The present ledger has two-decimal monetary precision; currencies with different
# conventions must be assessed before enabling them in this registration flow.


def mode():
    return settings.OWNER_SIGNUP_MODE


def issue_token(email):
    return signing.dumps({"email": email, "nonce": secrets.token_urlsafe(24)}, salt="operiledger.owner-signup." + mode())


def verified_email(token):
    try:
        return signing.loads(token, salt="operiledger.owner-signup." + mode(), max_age=TOKEN_AGE)["email"]
    except (signing.BadSignature, KeyError, TypeError) as exc:
        raise ValidationError("Verification code is invalid or expired. Request a new one.") from exc


def require_signup(request):
    if request.user.is_authenticated:
        raise PermissionDenied("Sign out before creating a new account.")
    if mode() not in {"local", "email"}:
        raise PermissionDenied("New business registration is not enabled.")


def send_verification(email, token):
    # Fixed HTTPS endpoints. Never log credentials, recipient or verification code.
    subject = "Your OperiLedger verification code"
    text = (f"Your OperiLedger code is: {token}\n\n"
            "Enter it in the same browser within 20 minutes. Do not share it.\n"
            "If you did not request this code, ignore this email.")
    send_message(email, subject, text)


def send_message(email, subject, text, html=None):
    headers = {"Content-Type": "application/json", "User-Agent": "OperiLedger/1.1"}
    if settings.OWNER_SIGNUP_PROVIDER == "brevo":
        url = "https://api.brevo.com/v3/smtp/email"
        headers["api-key"] = settings.OWNER_SIGNUP_EMAIL_KEY
        body = {"sender": {"name": "OperiLedger", "email": settings.OWNER_SIGNUP_FROM},
                "to": [{"email": email}], "subject": subject, "textContent": text}
    elif settings.OWNER_SIGNUP_PROVIDER == "resend":
        url = "https://api.resend.com/emails"
        headers["Authorization"] = "Bearer " + settings.OWNER_SIGNUP_EMAIL_KEY
        body = {"from": settings.OWNER_SIGNUP_FROM, "to": [email], "subject": subject, "text": text}
    else:
        raise OSError("Email provider not configured")
    if html:
        body["htmlContent" if settings.OWNER_SIGNUP_PROVIDER == "brevo" else "html"] = html
    request = Request(url, data=json.dumps(body).encode(), method="POST", headers=headers)
    try:
        with urlopen(request, timeout=15) as response:
            if not 200 <= response.status < 300:
                raise EmailDeliveryError("provider_rejected")
    except HTTPError as exc:
        category = {400: "invalid_request", 401: "authentication_or_ip", 403: "permission_or_ip",
                    402: "provider_quota", 429: "provider_quota"}.get(exc.code, "provider_rejected")
        logger.warning("Email provider rejected request: category=%s http=%s", category, exc.code)
        exc.close()
        raise EmailDeliveryError(category) from None
    except EmailDeliveryError:
        raise
    except OSError:
        logger.warning("Email provider connection failed")
        raise EmailDeliveryError("connection_failed") from None


def reserve_delivery():
    # A conservative UTC-day cap across all browsers and recipients. Store the end
    # of the day so the existing throttle cleanup cannot remove an active counter.
    now = datetime.now(UTC)
    end = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    key = digest("owner-signup-delivery-day", now.date().isoformat())
    with transaction.atomic():
        counter, _ = AuthThrottle.objects.select_for_update().get_or_create(
            digest=key, defaults={"window_start": end},
        )
        if counter.attempts >= settings.OWNER_SIGNUP_DAILY_LIMIT:
            return False
        counter.attempts += 1
        counter.save(update_fields=["attempts"])
    return True


def generate_email_code():
    return f"{secrets.randbelow(1000000):06d}"


def email_code_digest(email, nonce, code):
    return digest("owner-email-code", f"{email}:{nonce}:{code}")


def check_verification(request, email, token):
    if mode() == "local":
        return verified_email(token) == email
    challenge = request.session.get("owner_signup_challenge", {})
    if (challenge.get("email") != email or challenge.get("expires", 0) <= time()
            or len(token) != 6 or not token.isascii() or not token.isdigit()):
        return False
    return hmac.compare_digest(challenge["hash"], email_code_digest(email, challenge["nonce"], token))


@endpoint("GET")
def availability(request):
    return JsonResponse({"mode": mode(), **({"local_password_only": True} if password_only_auth() else {})})


@endpoint("POST")
def start(request):
    require_signup(request)
    data = payload(request, ("email",))
    email = string(data, "email", 254).lower()
    validate_email(email)
    if not allow_attempt(request, "owner-signup-start:" + email, account_limit=3):
        return limited()
    if mode() == "email":
        if not reserve_delivery():
            return JsonResponse({"detail": "Today's registration email limit has been reached. Try tomorrow."}, status=429)
        # One short-lived challenge per browser; resending invalidates the previous one.
        code = generate_email_code()
        nonce = secrets.token_urlsafe(24)
        request.session.pop("owner_signup_proof", None)
        request.session.pop("owner_signup_factor", None)
        request.session.pop("owner_signup_challenge", None)
        try:
            send_verification(email, code)
        except OSError:
            return JsonResponse({"detail": "Verification delivery is temporarily unavailable. Try again later."}, status=503)
        request.session["owner_signup_challenge"] = {
            "email": email, "nonce": nonce, "hash": email_code_digest(email, nonce, code),
            "expires": int(time()) + TOKEN_AGE,
        }
    return JsonResponse({"status": "verification_requested"})


@endpoint("POST")
def enroll(request):
    require_signup(request)
    data = payload(request, ("email", "token"))
    email = string(data, "email", 254).lower()
    if not allow_attempt(request, "owner-signup-enroll:" + email, account_limit=5):
        return limited()
    token = string(data, "token", 2048)
    if not check_verification(request, email, token):
        raise ValidationError("Verification code is incorrect or expired. Use the latest code in the same browser.")
    if User.objects.filter(email__iexact=email).exists():
        raise ValidationError("An account already exists. Sign in or use account recovery.")
    request.session.cycle_key()
    if password_only_auth():
        request.session["owner_signup_proof"] = digest("owner-signup", token)
        request.session.pop("owner_signup_factor", None)
        return JsonResponse({"local_password_only": True})
    secret = pyotp.random_base32()
    request.session["owner_signup_proof"] = digest("owner-signup", token)
    request.session["owner_signup_factor"] = Fernet(settings.FIELD_ENCRYPTION_KEY).encrypt(secret.encode()).decode()
    return JsonResponse({"enrollment_secret": secret})


@endpoint("POST")
def finish(request):
    require_signup(request)
    data = payload(
        request, ("email", "token", "name", "password", "business_name", "category", "currency", "timezone"), ("code",),
    )
    email = string(data, "email", 254).lower()
    if not allow_attempt(request, "owner-signup-finish:" + email):
        return limited()
    token = string(data, "token", 2048)
    if not check_verification(request, email, token) or request.session.get("owner_signup_proof") != digest("owner-signup", token):
        raise ValidationError("Verify your email in this browser before creating the account.")
    pending = request.session.get("owner_signup_factor")
    if not pending and not password_only_auth():
        raise ValidationError("Start authenticator setup again.")
    password = string(data, "password", 256, trim=False)
    user = User(
        email=email, name=string(data, "name", 120),
        totp_ciphertext=b"" if password_only_auth() else pending.encode(),
    )
    validate_password(password, user)
    currency = string(data, "currency", 3)
    if currency not in CURRENCIES:
        raise ValidationError("Select a supported currency.")
    try:
        with transaction.atomic():
            user.full_clean(exclude=["password", "totp_ciphertext"], validate_unique=False, validate_constraints=False)
            user.set_password(password)
            user.save(force_insert=True)
            business = Business(owner=user, name=string(data, "business_name", 160), category=string(data, "category", 100),
                                currency=currency, timezone=string(data, "timezone", 64))
            business.full_clean(exclude=["operating_hours", "financial_settings", "inventory_settings", "notification_preferences"])
            business.save()
            member = Membership.objects.create(business=business, user=user, role=Membership.Role.OWNER, status=Membership.Status.APPROVED)
            if not password_only_auth() and not consume_totp(user, string(data, "code", 6)):
                raise ValidationError("Authenticator code could not be verified. Try the current code.")
            seed(business)
            codes = recovery_codes(user)
            audit(member, "owner_self_registered")
    except IntegrityError as exc:
        raise ValidationError("Account creation conflicted with an existing record. Sign in or contact support.") from exc
    request.session.pop("owner_signup_proof", None)
    request.session.pop("owner_signup_factor", None)
    request.session.pop("owner_signup_challenge", None)
    return JsonResponse({"status": "created", "recovery_codes": codes}, status=201)
