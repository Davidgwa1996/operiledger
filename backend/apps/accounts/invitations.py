"""Email-bound, single-use team invitations. Legacy tokens remain pending-review only."""
import hmac
import secrets
from datetime import timedelta
from html import escape
from time import time
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth import login
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.utils import timezone

from . import signup
from .access import MANAGER_GRANTS, OWNER_ROLES, PRIVILEGED_ROLES, can, demo_member, password_only_auth, require
from .factors import audit, digest, recovery_codes
from .http import endpoint, payload, string
from .models import Invitation, Membership, User
from .throttle import allow_attempt
from .views import limited, session_document


def allowed(issuer, role):
    if not issuer.user.is_active or not can(issuer, "employees"):
        return False
    if role == Membership.Role.CO_OWNER:
        return issuer.role == Membership.Role.OWNER
    if role == Membership.Role.MANAGER:
        return issuer.role in OWNER_ROLES
    return role == Membership.Role.EMPLOYEE


def origin(request):
    configured = settings.INVITATION_PUBLIC_ORIGIN
    if not configured:
        candidate = request.build_absolute_uri("/").rstrip("/")
        if not settings.SESSION_COOKIE_SECURE and urlsplit(candidate).hostname in {"localhost", "127.0.0.1"}:
            return candidate
        raise ValidationError("Set INVITATION_PUBLIC_ORIGIN to the application HTTPS address.")
    try:
        parsed = urlsplit(configured)
    except ValueError as exc:
        raise ValidationError("Invalid invitation website address.") from exc
    if (parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password
            or parsed.path not in {"", "/"} or parsed.query or parsed.fragment):
        raise ValidationError("Invalid invitation website address.")
    candidate = configured.rstrip("/")
    if (settings.SESSION_COOKIE_SECURE or parsed.hostname not in {"localhost", "127.0.0.1"}) and (
        parsed.scheme != "https" or candidate not in settings.CSRF_TRUSTED_ORIGINS
    ):
        raise ValidationError("Invitation website must be an approved HTTPS origin.")
    return candidate


def email_ready():
    return bool(settings.OWNER_SIGNUP_PROVIDER in {"brevo", "resend"}
                and settings.OWNER_SIGNUP_EMAIL_KEY and settings.OWNER_SIGNUP_FROM)


def delivery_status(email, subject, message, html=None):
    if not email_ready():
        return "not_configured"
    if not signup.reserve_delivery():
        return "daily_limit"
    try:
        if html:
            signup.send_message(email, subject, message, html=html)
        else:
            signup.send_message(email, subject, message)
    except signup.EmailDeliveryError as exc:
        return str(exc)
    except OSError:
        return "connection_failed"
    return "accepted"


def row(invite):
    return {"id": invite.pk, "email": invite.email, "role": invite.role,
            "expires_at": invite.expires_at.isoformat(), "permissions": invite.grants}


@endpoint("POST")
def create(request):
    data = payload(request, ("email", "role", "delivery"), ("permissions",))
    email = string(data, "email", 254).lower()
    validate_email(email)
    role = string(data, "role", 10)
    delivery = string(data, "delivery", 10)
    if delivery not in {"copy", "email"}:
        raise ValidationError("Choose copy link or send email.")
    actor = require(request, "employees", recent=True)
    if demo_member(actor):
        raise PermissionDenied("Use the test workspace sharing link.")
    if not email_ready():
        raise ValidationError("Configure the email provider before issuing verified invitations.")
    website = origin(request)
    if not allowed(actor, role):
        raise PermissionDenied("You may not invite that role.")
    grants = data.get("permissions", [])
    if (not isinstance(grants, list) or not all(isinstance(g, str) and g in MANAGER_GRANTS for g in grants)
            or (role != Membership.Role.MANAGER and grants)):
        raise ValidationError("Choose supported administrator permissions.")
    if not allow_attempt(request, "team-invite:" + str(actor.pk), account_limit=20):
        return limited()
    with transaction.atomic():
        actor = require(request, "employees", recent=True)
        if not allowed(actor, role):
            raise PermissionDenied("You may not invite that role.")
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("This email already has an account. Use an unregistered email for this release.")
        token = secrets.token_urlsafe(32)
        expires = timezone.now() + timedelta(days=2)
        # Prevent multiple simultaneously valid invitations from the same issuer/email.
        Invitation.objects.filter(business=actor.business, issued_by=actor, email=email,
                                  used_at__isnull=True, revoked_at__isnull=True).update(revoked_at=timezone.now())
        invite = Invitation.objects.create(business=actor.business, issued_by=actor, email=email,
                                           role=role, digest=digest("invitation", token), expires_at=expires,
                                           verified_flow=True, grants=sorted(set(grants)))
        audit(actor, "invited", invitee_role=role, invitation_id=invite.pk)
    link = website + "/join#invite=" + token
    delivery_result = "copy_only"
    if delivery == "email":
        label = {"co_owner": "Co-owner", "manager": "Administrator", "employee": "Employee"}[role]
        inviter = actor.user.name or "Business management"
        message = (f"{inviter} has invited you to {actor.business.name} as {label}.\n\n"
                   f"Accept invitation: {link}\n\nThe link expires in 48 hours. Verify your email and create a password. "
                   "If unexpected, ignore it. Never forward an invitation.")
        html = (f"<h2>Join {escape(actor.business.name)} on OperiLedger</h2><p>Role: {label}</p>"
                f"<p>Invited by: {escape(inviter)}</p>"
                f'<p><a href="{escape(link, quote=True)}" style="background:#2563eb;color:#fff;padding:12px;'
                'border-radius:6px;text-decoration:none">Accept invitation</a></p>'
                '<p>This private link expires in 48 hours. Verify your email and create your password. '
                'If unexpected, ignore this message. Never forward the invitation.</p>')
        delivery_result = delivery_status(email, "Accept your OperiLedger invitation", message, html=html)
    return JsonResponse({**row(invite), "link": link, "email_sent": delivery_result == "accepted",
                         "email_delivery": delivery_result}, status=201)


def visible(actor):
    query = Invitation.objects.filter(business_id=actor.business_id, verified_flow=True,
                                      used_at__isnull=True, revoked_at__isnull=True, expires_at__gt=timezone.now())
    if actor.role != Membership.Role.OWNER:
        query = query.exclude(role=Membership.Role.CO_OWNER)
        if actor.role not in OWNER_ROLES:
            query = query.filter(role=Membership.Role.EMPLOYEE, issued_by=actor)
    return query


@endpoint("GET")
def list_pending(request):
    actor = require(request, "employees")
    return JsonResponse({"results": [row(i) for i in visible(actor).order_by("-pk")[:100]]})


@endpoint("POST")
@transaction.atomic
def revoke(request, invite_id):
    actor = require(request, "employees", recent=True)
    payload(request, ())
    invite = visible(actor).select_for_update().filter(pk=invite_id).first()
    if not invite:
        return JsonResponse({"detail": "Invitation not found."}, status=404)
    invite.revoked_at = timezone.now()
    invite.save(update_fields=["revoked_at"])
    audit(actor, "invitation_revoked", invitation_id=invite.pk)
    return JsonResponse({"status": "revoked"})


def valid_invite(token):
    invite = Invitation.objects.select_related("issued_by__user", "issued_by__business").filter(
        digest=digest("invitation", token), verified_flow=True, used_at__isnull=True,
        revoked_at__isnull=True, expires_at__gt=timezone.now(),
    ).first()
    if not invite or not allowed(invite.issued_by, invite.role):
        raise ValidationError("Invitation unavailable or expired. Ask your owner for a new one.")
    return invite


def anonymous(request):
    if request.user.is_authenticated:
        raise PermissionDenied("Sign out before accepting an invitation.")


@endpoint("POST")
def preview(request):
    anonymous(request)
    data = payload(request, ("token",))
    token = string(data, "token", 80)
    if not allow_attempt(request, "team-preview:" + digest("invite-limit", token), account_limit=20):
        return limited()
    invite = valid_invite(token)
    return JsonResponse({"business": invite.business.name, "role": invite.role, "email": invite.email,
                         "invited_by": invite.issued_by.user.name or "Business management",
                         "expires_at": invite.expires_at.isoformat()})


@endpoint("POST")
def start(request):
    anonymous(request)
    data = payload(request, ("token", "email"))
    token = string(data, "token", 80)
    email = string(data, "email", 254).lower()
    if not allow_attempt(request, "team-code:" + digest("invite-limit", token), account_limit=3):
        return limited()
    invite = valid_invite(token)
    if email != invite.email:
        raise ValidationError("Use the email address that your owner invited.")
    code = signup.generate_email_code()
    nonce = secrets.token_urlsafe(24)
    request.session.pop("team_invite_challenge", None)
    delivery_result = delivery_status(email, "Verify your OperiLedger invitation", f"Your verification code is {code}. "
                                      "Enter it in the same browser within 20 minutes. Do not share it.")
    if delivery_result == "daily_limit":
        return JsonResponse({"detail": "Today's email limit has been reached. Try tomorrow."}, status=429)
    if delivery_result != "accepted":
        return JsonResponse({"detail": "Email delivery unavailable. Ask your owner or try later."}, status=503)
    request.session["team_invite_challenge"] = {"id": invite.pk, "nonce": nonce,
        "hash": digest("team-code", f"{invite.pk}:{nonce}:{code}"), "expires": int(time()) + 1200}
    return JsonResponse({"status": "verification_requested", "role": invite.role,
                         "business": invite.business.name})


@endpoint("POST")
def accept(request):
    anonymous(request)
    data = payload(request, ("token", "email", "code", "password"), ("name", "open_workspace"))
    if "open_workspace" in data and type(data["open_workspace"]) is not bool:
        raise ValidationError("Invalid workspace option.")
    token = string(data, "token", 80)
    email = string(data, "email", 254).lower()
    code = string(data, "code", 6)
    password = string(data, "password", 256, trim=False)
    if not allow_attempt(request, "team-accept:" + digest("invite-limit", token), account_limit=5):
        return limited()
    invite = valid_invite(token)
    challenge = request.session.get("team_invite_challenge", {})
    if (email != invite.email or challenge.get("id") != invite.pk or challenge.get("expires", 0) <= time()
            or len(code) != 6 or not code.isascii() or not code.isdigit()
            or not hmac.compare_digest(challenge.get("hash", ""),
                                       digest("team-code", f"{invite.pk}:{challenge.get('nonce')}:{code}"))):
        raise ValidationError("Incorrect or expired email verification code.")
    with transaction.atomic():
        # Same lock order as invitation issue/revoke and membership changes.
        issuer = Membership.objects.select_for_update(of=("self",)).select_related("user", "business").get(pk=invite.issued_by_id)
        invite = Invitation.objects.select_for_update().get(pk=invite.pk)
        if (invite.used_at or invite.revoked_at or invite.expires_at <= timezone.now()
                or not allowed(issuer, invite.role) or invite.email != email):
            raise ValidationError("Invitation unavailable. Ask your owner for a new one.")
        name = string(data, "name", 120) if data.get("open_workspace") or data.get("name") else email.split("@", 1)[0][:120]
        validate_password(password, User(email=email, name=name))
        try:
            with transaction.atomic():
                user = User.objects.create_user(email=email, password=password, name=name)
        except IntegrityError as exc:
            raise ValidationError("This email already has an account. Ask your owner for assistance.") from exc
        member = Membership.objects.create(business_id=invite.business_id, user=user, role=invite.role,
                                           status=Membership.Status.APPROVED, permissions=invite.grants)
        invite.used_at = timezone.now()
        invite.save(update_fields=["used_at"])
        audit(issuer, "invitation_accepted", subject=user, invitation_id=invite.pk, role=member.role)
        codes = recovery_codes(user)
        result = {"status": "approved", "recovery_codes": codes}
        if data.get("open_workspace") and (password_only_auth() or member.role not in PRIVILEGED_ROLES):
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            request.session["membership_id"] = member.pk
            request.session["membership_version"] = member.session_version
            request.session["mfa_verified_at"] = 0
            request.session["local_password_only"] = password_only_auth()
            request.session["reauth_at"] = time()
            result["session"] = session_document(member)
            audit(member, "signed_in")
    request.session.pop("team_invite_challenge", None)
    return JsonResponse(result, status=201)
