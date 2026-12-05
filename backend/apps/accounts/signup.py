"""Self-service owner registration, independent of employee invitations."""
import json
import secrets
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

from apps.business.models import Business
from apps.catalog.units import seed

from .factors import audit, consume_totp, digest, recovery_codes
from .http import endpoint, payload, string
from .models import Membership, User
from .throttle import allow_attempt
from .views import limited

TOKEN_AGE = 1200
CURRENCIES = {"KES", "GBP", "USD", "EUR", "ZAR", "CAD", "AUD", "NGN", "GHS"}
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
    # A fixed HTTPS endpoint, not a user-supplied URL; never log tokens or API keys.
    body = json.dumps({"from": settings.OWNER_SIGNUP_FROM, "to": [email],
                       "subject": "Verify your OperiLedger email",
                       "text": "Paste this code into the OperiLedger registration form within 20 minutes.\n\n" + token +
                       "\n\nIf you did not request it, ignore this email."}).encode()
    request = Request("https://api.resend.com/emails", data=body, method="POST", headers={
        "Authorization": "Bearer " + settings.OWNER_SIGNUP_EMAIL_KEY, "Content-Type": "application/json",
        "User-Agent": "OperiLedger/1.0",
    })
    with urlopen(request, timeout=8) as response:
        if not 200 <= response.status < 300:
            raise OSError("Email delivery unavailable")


@endpoint("GET")
def availability(request):
    return JsonResponse({"mode": mode()})


@endpoint("POST")
def start(request):
    require_signup(request)
    data = payload(request, ("email",))
    email = string(data, "email", 254).lower()
    validate_email(email)
    if not allow_attempt(request, "owner-signup-start:" + email):
        return limited()
    if mode() == "email":
        try:
            send_verification(email, issue_token(email))
        except OSError:
            return JsonResponse({"detail": "Verification delivery is temporarily unavailable. Try again later."}, status=503)
    return JsonResponse({"status": "verification_requested"})


@endpoint("POST")
def enroll(request):
    require_signup(request)
    data = payload(request, ("email", "token"))
    email = string(data, "email", 254).lower()
    if not allow_attempt(request, "owner-signup-enroll:" + email):
        return limited()
    token = string(data, "token", 2048)
    if verified_email(token) != email:
        raise ValidationError("Verification code does not match this email.")
    if User.objects.filter(email__iexact=email).exists():
        raise ValidationError("An account already exists. Sign in or use account recovery.")
    secret = pyotp.random_base32()
    request.session.cycle_key()
    request.session["owner_signup_proof"] = digest("owner-signup", token)
    request.session["owner_signup_factor"] = Fernet(settings.FIELD_ENCRYPTION_KEY).encrypt(secret.encode()).decode()
    return JsonResponse({"enrollment_secret": secret})


@endpoint("POST")
def finish(request):
    require_signup(request)
    data = payload(request, ("email", "token", "name", "password", "business_name", "category", "currency", "timezone", "code"))
    email = string(data, "email", 254).lower()
    if not allow_attempt(request, "owner-signup-finish:" + email):
        return limited()
    token = string(data, "token", 2048)
    if verified_email(token) != email or request.session.get("owner_signup_proof") != digest("owner-signup", token):
        raise ValidationError("Verify your email in this browser before creating the account.")
    pending = request.session.get("owner_signup_factor")
    if not pending:
        raise ValidationError("Start authenticator setup again.")
    password = string(data, "password", 256, trim=False)
    user = User(email=email, name=string(data, "name", 120), totp_ciphertext=pending.encode())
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
            if not consume_totp(user, string(data, "code", 6)):
                raise ValidationError("Authenticator code could not be verified. Try the current code.")
            seed(business)
            codes = recovery_codes(user)
            audit(member, "owner_self_registered")
    except IntegrityError as exc:
        raise ValidationError("Account creation conflicted with an existing record. Sign in or contact support.") from exc
    request.session.pop("owner_signup_proof", None)
    request.session.pop("owner_signup_factor", None)
    return JsonResponse({"status": "created", "recovery_codes": codes}, status=201)
