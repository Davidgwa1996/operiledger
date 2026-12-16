"""Passwordless fictional workspaces, explicitly enabled only for testing."""
import time
from uuid import uuid4

from django.conf import settings
from django.contrib.auth import login
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction
from django.http import JsonResponse

from apps.business.models import Business
from apps.catalog.services import create_product
from apps.catalog.units import seed
from apps.ledger.posting import execute

from .access import DEMO_EMAIL_SUFFIX, demo_member, require
from .factors import audit
from .http import endpoint, payload, string
from .models import Membership, User
from .throttle import allow_attempt
from .views import limited, session_document

SALT = "operiledger.public-demo-team.v1"
LINK_AGE = 48 * 60 * 60
MAX_WORKSPACES = 200
MAX_MEMBERS = 30
ROLES = {Membership.Role.OWNER, Membership.Role.EMPLOYEE, Membership.Role.MANAGER}


def enabled():
    if not settings.PUBLIC_DEMO_ENABLED:
        raise PermissionDenied("Public testing is disabled.")


def guest(name):
    return User.objects.create_user(f"guest-{uuid4().hex}{DEMO_EMAIL_SUFFIX}", name=name)


def team_owner(token):
    try:
        data = signing.loads(token, salt=SALT, max_age=LINK_AGE)
    except signing.BadSignature as exc:
        raise ValidationError("This test link is invalid or expired. Ask the test owner for a new link.") from exc
    member = Membership.objects.select_related("user", "business__owner").filter(
        pk=data["owner"], business_id=data["business"], role=Membership.Role.OWNER,
        status=Membership.Status.APPROVED, session_version=data["version"], user__is_active=True,
    ).first()
    if not member or not demo_member(member):
        raise ValidationError("This test workspace is unavailable.")
    return member


def sample_stock(owner):
    for sku, name, unit, qty, cost, selling in [
        ("DEMO-DIESEL", "Diesel", "litres", "1000", "150", "180"),
        ("DEMO-PETROL", "Petrol", "litres", "500", "155", "190"),
        ("DEMO-OIL", "Premium T1 (sample)", "pieces", "33", "350", "500"),
    ]:
        execute(owner, uuid4(), "product", {
            "sku": sku, "name": name, "unit": unit, "price": selling,
            "initial_stock": {"kind": "opening", "quantity": qty, "purchase_unit_price": cost},
        }, create_product)


@endpoint("POST")
def preview(request):
    enabled()
    data = payload(request, ("link",))
    owner = team_owner(string(data, "link", 2048))
    return JsonResponse({"business": owner.business.name, "owner": owner.user.name})


@endpoint("POST")
def share(request):
    enabled()
    owner = require(request, "employees")
    if owner.role != Membership.Role.OWNER or not demo_member(owner):
        raise PermissionDenied("Only a test workspace owner can share it.")
    token = signing.dumps({"owner": owner.pk, "business": owner.business_id,
                           "version": owner.session_version}, salt=SALT)
    return JsonResponse({"link": token, "expires_in_hours": 48})


@endpoint("POST")
def join(request):
    enabled()
    if request.user.is_authenticated:
        raise PermissionDenied("Sign out before entering another test workspace.")
    data = payload(request, ("name", "role"), ("business_name", "link"))
    name = string(data, "name", 120)
    role = string(data, "role", 10)
    if role not in ROLES:
        raise ValidationError("Choose owner, manager or employee.")
    if not allow_attempt(request, "public-demo-join", account_limit=100):
        return limited()
    with transaction.atomic():
        # Bound public provisioning, including concurrent new workspace requests.
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", [624881017])
        if "link" in data:
            if role == Membership.Role.OWNER:
                raise ValidationError("Create your own test business to join as owner.")
            owner = team_owner(string(data, "link", 2048))
            business = owner.business
            if Membership.objects.filter(business=business).count() >= MAX_MEMBERS:
                raise ValidationError("This test workspace is full.")
            user = guest(name)
            member = Membership.objects.create(business=business, user=user, role=role, status="approved")
        else:
            if Business.objects.filter(owner__email__endswith=DEMO_EMAIL_SUFFIX).count() >= MAX_WORKSPACES:
                raise ValidationError("The public test workspace limit has been reached.")
            user = guest(name)
            founder = user if role == Membership.Role.OWNER else guest("Sample business owner")
            business_name = string(data, "business_name", 120) if "business_name" in data else "Sample fuel & retail"
            business = Business.objects.create(owner=founder, name=business_name + " · TEST",
                                               category="Fuel and retail", currency="KES", timezone="Africa/Nairobi")
            owner = Membership.objects.create(business=business, user=founder, role="owner", status="approved")
            seed(business)
            sample_stock(owner)
            member = owner if founder == user else Membership.objects.create(
                business=business, user=user, role=role, status="approved",
            )
        audit(member, "public_demo_joined")
    # Cookie-bound identity: no reusable password, email, or account takeover.
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    request.session["membership_id"] = member.pk
    request.session["membership_version"] = member.session_version
    request.session["public_demo"] = True
    request.session["reauth_at"] = time.time()
    request.session.set_expiry(0)
    return JsonResponse(session_document(member), status=201)
