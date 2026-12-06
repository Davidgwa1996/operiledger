"""Personal account controls; preserve financial references and founder ownership."""
from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import F, Q
from django.http import JsonResponse
from django.utils import timezone

from .access import PRIVILEGED_ROLES, require
from .factors import audit
from .http import endpoint, payload, string
from .models import Invitation, Membership, SecurityEvent, User
from .throttle import allow_attempt
from .views import factor, limited


def requested_event(member, action):
    return SecurityEvent.objects.filter(
        business_id=member.business_id, subject_id=member.user_id, action=action,
    ).order_by("-pk").first()


@endpoint("GET", "POST")
def account(request):
    member = require(request)
    if request.method == "GET":
        requested = requested_event(member, "account_closure_requested")
        erasure = requested_event(member, "personal_erasure_requested")
        return JsonResponse({
            "email": member.user.email, "name": member.user.name, "role": member.role,
            "business": member.business.name, "status": member.status,
            "closure_requested_at": requested.created_at.isoformat() if requested else None,
            "erasure_requested_at": erasure.created_at.isoformat() if erasure else None,
        })
    data = payload(request, ("action", "password"), ("code", "new_password", "confirmation"))
    action = string(data, "action", 32)
    if action not in {"change_password", "sign_out_all", "close_account", "request_closure", "request_erasure"}:
        raise ValidationError("Choose a supported account action.")
    password = string(data, "password", 256, trim=False)
    if not allow_attempt(request, "personal:" + member.user.email):
        return limited()
    with transaction.atomic():
        # Match sign-in lock order: user, then membership. Recheck access after locking.
        user = User.objects.select_for_update().get(pk=member.user_id)
        member = require(request)
        if not user.check_password(password):
            raise PermissionDenied("Your identity could not be verified.")
        if action == "change_password":
            new_password = string(data, "new_password", 256, trim=False)
            validate_password(new_password, user)
            if user.check_password(new_password):
                raise ValidationError("Choose a different password.")
        if action in {"close_account", "request_closure"} and data.get("confirmation") != "CLOSE":
            raise ValidationError("Type CLOSE to confirm.")
        if action == "request_erasure" and data.get("confirmation") != "ERASE":
            raise ValidationError("Type ERASE to confirm.")
        if action == "close_account" and (
            member.role == Membership.Role.OWNER or Membership.objects.filter(user=user).exclude(pk=member.pk).exists()
        ):
            raise ValidationError("This account needs a reviewed closure to protect business ownership and records.")
        if action == "request_closure" and member.role != Membership.Role.OWNER:
            raise ValidationError("Use Close account for your membership.")
        if (member.role in PRIVILEGED_ROLES and not settings.LOCAL_PASSWORD_ONLY
                and not factor(user, member, string(data, "code", 64))):
            raise PermissionDenied("Your identity could not be verified.")
        if action == "request_closure":
            if not requested_event(member, "account_closure_requested"):
                audit(member, "account_closure_requested")
            return JsonResponse({"status": "closure_requested"})
        if action == "request_erasure":
            if not requested_event(member, "personal_erasure_requested"):
                audit(member, "personal_erasure_requested")
            return JsonResponse({"status": "erasure_requested"})
        if action == "change_password":
            user.set_password(new_password)
            user.save(update_fields=["password"])
            audit(member, "personal_password_changed")
        elif action == "close_account":
            now = timezone.now()
            Invitation.objects.filter(
                Q(issued_by=member) | Q(email__iexact=user.email), business_id=member.business_id,
                used_at__isnull=True, revoked_at__isnull=True,
            ).update(revoked_at=now)
            member.status = Membership.Status.REVOKED
            member.permissions = []
            member.session_version += 1
            member.save(update_fields=["status", "permissions", "session_version"])
            user.is_active = False
            user.set_unusable_password()
            user.totp_ciphertext = b""
            user.totp_confirmed = False
            user.last_totp_step = -1
            user.save(update_fields=["is_active", "password", "totp_ciphertext", "totp_confirmed", "last_totp_step"])
            user.recovery_codes.filter(used_at__isnull=True).update(used_at=now)
            audit(member, "personal_account_closed")
        else:
            audit(member, "personal_sessions_revoked")
        if action != "close_account":
            Membership.objects.filter(user=user).update(session_version=F("session_version") + 1)
    logout(request)
    return JsonResponse({"status": "account_closed" if action == "close_account" else "signed_out", "authenticated": False})
