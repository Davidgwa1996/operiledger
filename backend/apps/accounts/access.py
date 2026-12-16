import time

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import connection

from .models import Membership

EMPLOYEE_PERMISSIONS = frozenset({"sales", "claims", "messages", "shifts", "observations"})
MANAGER_GRANTS = frozenset({
    "inventory", "reports", "expenses", "approve_expenses", "reconcile", "investigations",
    "employees", "corrections", "periods", "cycles", "exports", "credit", "settings", "discounts",
})


DEMO_EMAIL_SUFFIX = "@sandbox.operiledger.invalid"


def demo_identity(user):
    return user.email.startswith("guest-") and user.email.endswith(DEMO_EMAIL_SUFFIX) and not user.has_usable_password()


def demo_member(member):
    return demo_identity(member.user) and demo_identity(member.business.owner)


OWNER_ROLES = (Membership.Role.OWNER, Membership.Role.CO_OWNER)
PRIVILEGED_ROLES = (*OWNER_ROLES, Membership.Role.MANAGER)


def password_only_auth():
    """Use the server policy, not a client-supplied authentication flag."""
    return settings.LOCAL_PASSWORD_ONLY or settings.PASSWORD_ONLY_AUTH


def permissions_for(member):
    if member.role == Membership.Role.OWNER and member.business.owner_id == member.user_id:
        return EMPLOYEE_PERMISSIONS | MANAGER_GRANTS
    if member.role == Membership.Role.CO_OWNER:
        return EMPLOYEE_PERMISSIONS | MANAGER_GRANTS
    if member.role == Membership.Role.MANAGER:
        if demo_member(member):
            return EMPLOYEE_PERMISSIONS
        return EMPLOYEE_PERMISSIONS | (MANAGER_GRANTS & set(member.permissions))
    if member.role == Membership.Role.EMPLOYEE:
        return EMPLOYEE_PERMISSIONS
    return frozenset()


def can(member, permission):
    return member.status == Membership.Status.APPROVED and permission in permissions_for(member)


def require(request, permission=None, recent=False):
    if not request.user.is_authenticated or not request.user.is_active:
        raise PermissionDenied("Sign in to continue.")
    members = Membership.objects.select_related("business__owner", "user")
    if connection.in_atomic_block:
        members = members.select_for_update(of=("self",), no_key=True)
    member = members.filter(
        pk=request.session.get("membership_id"), user_id=request.user.pk,
        user__is_active=True, status=Membership.Status.APPROVED,
    ).first()
    if not member or member.session_version != request.session.get("membership_version"):
        raise PermissionDenied("Sign in with an approved account.")
    if demo_identity(member.user) or demo_identity(member.business.owner) or request.session.get("public_demo"):
        if not (settings.PUBLIC_DEMO_ENABLED and request.session.get("public_demo") is True and demo_member(member)):
            raise PermissionDenied("This test session is no longer available.")
        if permission and not can(member, permission):
            raise PermissionDenied("Your test role does not have this permission.")
        return member
    privileged = member.role in PRIVILEGED_ROLES
    local_password = password_only_auth() and request.session.get("local_password_only") is True
    if privileged and not local_password and (not member.user.totp_confirmed or not request.session.get("mfa_verified_at")):
        raise PermissionDenied("Authenticator verification is required.")
    if member.role == Membership.Role.OWNER and member.business.owner_id != member.user_id:
        raise PermissionDenied("Original owner verification failed.")
    if permission and not can(member, permission):
        raise PermissionDenied("Your account does not have this permission.")
    verified_at = request.session.get("mfa_verified_at" if privileged and not local_password else "reauth_at", 0)
    if recent and not (0 <= time.time() - verified_at <= 600):
        raise PermissionDenied("Confirm your identity again to continue.")
    return member
