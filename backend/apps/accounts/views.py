import time

import pyotp
from cryptography.fernet import Fernet
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import F
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie

from apps.business.models import BusinessLogo

from .access import PRIVILEGED_ROLES, demo_member, password_only_auth, permissions_for, require
from .factors import audit, consume_recovery, consume_totp, enrollment_secret, recovery_codes
from .http import endpoint, payload, string
from .models import Membership, User
from .throttle import allow_attempt


def session_document(member):
    return {
        "authenticated": True,
        **({"demo_session": True, "local_password_only": True} if demo_member(member) else {}),
        **({"local_password_only": True} if password_only_auth() else {}),
        "membership_id": member.pk,
        "role": "owner" if member.role == Membership.Role.CO_OWNER else member.role,
        **({"co_owner": True} if member.role == Membership.Role.CO_OWNER else {}),
        "permissions": sorted(permissions_for(member)),
        "user": {"id": member.user_id, "email": member.user.email, "name": member.user.name},
        "business": {
            "id": member.business_id, "name": member.business.name,
            "currency": member.business.currency, "timezone": member.business.timezone,
            "has_logo": BusinessLogo.objects.filter(business=member.business).exists(),
        },
    }


def invalid():
    return JsonResponse({"detail": "Sign-in details or account access could not be verified."}, status=403)


def limited():
    response = JsonResponse({"detail": "Too many attempts. Try again in ten minutes."}, status=429)
    response["Retry-After"] = "600"
    return response


def memberships_for(user):
    return Membership.objects.select_related("business", "user").filter(
        user=user, status=Membership.Status.APPROVED, user__is_active=True,
    )


def factor(user, member, code):
    if consume_totp(user, code):
        return True
    if user.totp_confirmed and consume_recovery(user, code):
        audit(member, "recovery_code_used")
        return True
    return False


@endpoint("GET")
@ensure_csrf_cookie
def session(request):
    if not request.user.is_authenticated:
        return JsonResponse({"authenticated": False, **({"demo_available": True} if settings.PUBLIC_DEMO_ENABLED else {})})
    try:
        member = require(request)
    except PermissionDenied:
        logout(request)
        return JsonResponse({"authenticated": False, **({"demo_available": True} if settings.PUBLIC_DEMO_ENABLED else {})})
    return JsonResponse(session_document(member))


@endpoint("POST")
def sign_in(request):
    data = payload(request, ("email", "password"), ("code", "membership_id"))
    email = string(data, "email", 254).lower()
    password = string(data, "password", 256, trim=False)
    code = string(data, "code", 64) if "code" in data else ""
    if not allow_attempt(request, email):
        return limited()
    candidate = authenticate(request, username=email, password=password)
    if not candidate:
        return invalid()
    with transaction.atomic():
        user = User.objects.select_for_update().get(pk=candidate.pk)
        if not user.is_active or user.password != candidate.password:
            return invalid()
        members = memberships_for(user)
        if "membership_id" in data:
            if type(data["membership_id"]) is not int:
                return invalid()
            members = members.filter(pk=data["membership_id"])
        choices = list(members[:2])
        if len(choices) != 1:
            return invalid()
        member = choices[0]
        privileged = member.role in PRIVILEGED_ROLES
        local_password = password_only_auth()
        if member.role == Membership.Role.OWNER and (
            member.business.owner_id != user.pk or (not local_password and not user.totp_confirmed)
        ):
            return invalid()
        enrolled = False
        if privileged and not local_password:
            if not code:
                challenge = {"authenticated": False, "mfa_required": True}
                if not user.totp_confirmed:
                    challenge["enrollment_secret"] = enrollment_secret(user)
                return JsonResponse(challenge)
            enrolled = not user.totp_confirmed
            if not factor(user, member, code):
                return invalid()
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        request.session["membership_id"] = member.pk
        request.session["membership_version"] = member.session_version
        request.session["mfa_verified_at"] = time.time() if privileged and not local_password else 0
        request.session["local_password_only"] = local_password
        request.session["reauth_at"] = time.time()
        result = session_document(member)
        if enrolled:
            result["recovery_codes"] = recovery_codes(user)
            audit(member, "mfa_enrolled")
        audit(member, "signed_in")
        return JsonResponse(result)


@endpoint("POST")
def sign_out(request):
    logout(request)
    return JsonResponse({"authenticated": False, **({"demo_available": True} if settings.PUBLIC_DEMO_ENABLED else {})})


@endpoint("POST")
def reauth(request):
    member = require(request)
    data = payload(request, ("password",), ("code",))
    if not allow_attempt(request, member.user.email):
        return limited()
    with transaction.atomic():
        user = User.objects.select_for_update().get(pk=member.user_id)
        if not user.check_password(string(data, "password", 256, trim=False)):
            return invalid()
        if member.role in PRIVILEGED_ROLES and not password_only_auth():
            if not factor(user, member, string(data, "code", 64)):
                return invalid()
            request.session["mfa_verified_at"] = time.time()
        if password_only_auth():
            request.session["local_password_only"] = True
            request.session["mfa_verified_at"] = 0
        request.session["reauth_at"] = time.time()
        request.session.cycle_key()
        return JsonResponse(session_document(member))


@endpoint("POST")
def reset_password(request):
    data = payload(request, ("email", "recovery_code", "new_password"), ("code",))
    email = string(data, "email", 254).lower()
    if not allow_attempt(request, email):
        return limited()
    recovery_code = string(data, "recovery_code", 64)
    password = string(data, "new_password", 256, trim=False)
    with transaction.atomic():
        user = User.objects.select_for_update().filter(email=email, is_active=True).first()
        member = memberships_for(user).order_by("pk").first() if user else None
        if not member:
            return invalid()
        validate_password(password, user)
        # Roll back both factors if either fails verification.
        if not consume_recovery(user, recovery_code):
            return invalid()
        if user.totp_confirmed and not consume_totp(user, string(data, "code", 6)):
            raise PermissionDenied("Account recovery could not be verified.")
        user.set_password(password)
        user.save(update_fields=["password"])
        audit(member, "password_recovered")
    return JsonResponse({"status": "password_changed"})


@endpoint("POST")
def replace_authenticator(request):
    """Keep the old factor valid until its replacement has been demonstrated."""
    member = require(request)
    if member.role not in PRIVILEGED_ROLES:
        raise PermissionDenied("This account does not use a required authenticator.")
    if not allow_attempt(request, member.user.email):
        return limited()
    data = payload(request, (), ("password", "code", "new_code"))
    cipher = Fernet(settings.FIELD_ENCRYPTION_KEY)
    with transaction.atomic():
        user = User.objects.select_for_update().get(pk=member.user_id)
        member = require(request)
        if "new_code" not in data:
            if not user.check_password(string(data, "password", 256, trim=False)):
                return invalid()
            if not factor(user, member, string(data, "code", 64)):
                return invalid()
            new_secret = pyotp.random_base32()
            request.session["replacement_factor"] = cipher.encrypt(new_secret.encode()).decode()
            request.session["replacement_expires"] = time.time() + 300
            audit(member, "authenticator_replacement_started")
            return JsonResponse({"enrollment_secret": new_secret})
        pending = request.session.get("replacement_factor")
        if not pending or request.session.get("replacement_expires", 0) < time.time():
            raise PermissionDenied("Start authenticator replacement again.")
        user.totp_ciphertext = pending.encode()
        user.last_totp_step = -1
        if not consume_totp(user, string(data, "new_code", 6)):
            return invalid()
        user.save(update_fields=["totp_ciphertext"])
        user.recovery_codes.filter(used_at__isnull=True).update(used_at=timezone.now())
        codes = recovery_codes(user)
        Membership.objects.filter(user=user).update(session_version=F("session_version") + 1)
        audit(member, "authenticator_replaced")
        logout(request)
        return JsonResponse({"authenticated": False, "recovery_codes": codes})
