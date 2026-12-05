import secrets
from datetime import timedelta

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.utils import timezone

from .access import MANAGER_GRANTS, can, require
from .factors import audit, digest, recovery_codes
from .http import endpoint, payload, string
from .models import Invitation, Membership, User
from .throttle import allow_attempt
from .views import limited


def member_document(member):
    return {
        "id": member.pk, "email": member.user.email, "name": member.user.name,
        "role": member.role, "status": member.status, "permissions": sorted(member.permissions),
    }


@endpoint("POST")
@transaction.atomic
def invite(request):
    actor = require(request, "employees", recent=True)
    data = payload(request, ("email", "role"))
    email = string(data, "email", 254).lower()
    validate_email(email)
    role = string(data, "role", 10)
    if role not in (Membership.Role.EMPLOYEE, Membership.Role.MANAGER):
        raise ValidationError("Choose the employee or manager role.")
    if role == Membership.Role.MANAGER and actor.role != Membership.Role.OWNER:
        raise PermissionDenied("Only the original owner may invite a manager.")
    token = secrets.token_urlsafe(32)
    expires = timezone.now() + timedelta(days=2)
    Invitation.objects.create(
        business=actor.business, issued_by=actor, email=email, role=role,
        digest=digest("invitation", token), expires_at=expires,
    )
    audit(actor, "invited", invitee_role=role)
    return JsonResponse({"token": token, "expires_at": expires.isoformat()}, status=201)


@endpoint("POST")
def register(request):
    data = payload(request, ("token", "name", "password"))
    token = string(data, "token", 80)
    name = string(data, "name", 120)
    password = string(data, "password", 256, trim=False)
    if not allow_attempt(request, "invite:" + digest("invite-limit", token)):
        return limited()
    with transaction.atomic():
        invite = Invitation.objects.select_for_update().filter(
            digest=digest("invitation", token), used_at__isnull=True, expires_at__gt=timezone.now(),
        ).first()
        if not invite or not can(invite.issued_by, "employees") or not invite.issued_by.user.is_active:
            raise ValidationError("This invitation is unavailable.")
        user = User(email=invite.email, name=name)
        validate_password(password, user)
        try:
            with transaction.atomic():
                user = User.objects.create_user(email=invite.email, password=password, name=name)
        except IntegrityError as exc:
            raise ValidationError("This invitation cannot create an account.") from exc
        member = Membership.objects.create(business_id=invite.business_id, user=user, role=invite.role)
        invite.used_at = timezone.now()
        invite.save(update_fields=["used_at"])
        audit(member, "membership_requested")
        codes = recovery_codes(user)
        return JsonResponse({"status": member.status, "recovery_codes": codes}, status=201)


@endpoint("GET")
def directory(request):
    actor = require(request, "employees")
    members = Membership.objects.select_related("user").filter(business_id=actor.business_id)
    if actor.role != Membership.Role.OWNER:
        members = members.filter(role=Membership.Role.EMPLOYEE)
    page = Paginator(members.order_by("pk"), 50).get_page(request.GET.get("page", 1))
    return JsonResponse({
        "results": [member_document(member) for member in page],
        "count": page.paginator.count, "next_page": page.next_page_number() if page.has_next() else None,
    })


TRANSITIONS = {
    "pending": {"approved", "rejected", "revoked"},
    "approved": {"suspended", "revoked"},
    "suspended": {"approved", "revoked"},
    "rejected": {"pending", "revoked"},
    "revoked": set(),
}


@endpoint("POST")
@transaction.atomic
def update_member(request, member_id):
    actor = require(request, "employees", recent=True)
    data = payload(request, ("status",), ("permissions",))
    target = Membership.objects.select_for_update(of=("self",)).select_related("user").filter(
        business_id=actor.business_id, pk=member_id,
    ).first()
    if not target:
        return JsonResponse({"detail": "Member not found."}, status=404)
    if target.user_id in (actor.user_id, actor.business.owner_id) or target.role == Membership.Role.OWNER:
        raise PermissionDenied("You cannot administer your own or the original owner's membership.")
    if target.role == Membership.Role.MANAGER and actor.role != Membership.Role.OWNER:
        raise PermissionDenied("Only the original owner may administer managers.")
    status = string(data, "status", 10)
    if status != target.status and status not in TRANSITIONS[target.status]:
        raise ValidationError("Invalid account status transition.")
    previous = {"status": target.status, "permissions": list(target.permissions)}
    if "permissions" in data:
        grants = data["permissions"]
        if target.role != Membership.Role.MANAGER or actor.role != Membership.Role.OWNER:
            raise PermissionDenied("Only the original owner may assign manager permissions.")
        if not isinstance(grants, list) or not all(isinstance(g, str) and g in MANAGER_GRANTS for g in grants):
            raise ValidationError("Choose supported permissions.")
        target.permissions = sorted(set(grants))
    if target.status != status or target.permissions != previous["permissions"]:
        target.status = status
        target.session_version += 1
        target.save(update_fields=["status", "permissions", "session_version"])
        audit(actor, "membership_changed", subject=target.user, previous=previous, status=status, permissions=target.permissions)
    return JsonResponse(member_document(target))
