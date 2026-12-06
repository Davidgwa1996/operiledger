import hashlib
import re
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.http import HttpResponse, JsonResponse
from django.urls import path

from apps.accounts.access import require
from apps.investigations.evidence import MAX_INPUT, clean_image
from apps.ledger.models import Journal, Product
from apps.ledger.posting import PostingError, execute, fields, label
from apps.ledger.views import api, mutation

from .currencies import CURRENCIES
from .models import BusinessLogo, Location, validate_timezone

DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
TIME = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")


def currency_locked(business):
    return Journal.objects.filter(business=business).exists() or Product.objects.filter(business=business).exists()


def update_profile(context, data):
    fields(data, ["name", "category", "timezone", "currency", "operating_hours"])
    business = context["business"]
    business.name = label(data["name"], "business name", 160)
    business.category = label(data["category"], "category", 100, optional=True)
    business.timezone = label(data["timezone"], "timezone", 64)
    try:
        validate_timezone(business.timezone)
    except ValidationError as exc:
        raise PostingError("Use a valid IANA timezone.") from exc
    if data["currency"] != business.currency:
        if context["actor"].role not in ("owner", "co_owner"):
            raise PostingError("Only a business owner may change currency.", 403)
        if data["currency"] not in CURRENCIES:
            raise PostingError("Select a supported two-decimal currency.")
        if currency_locked(business):
            raise PostingError("Existing product prices or financial records require a formal currency migration.", 409)
        business.currency = data["currency"]
    hours = data["operating_hours"]
    if not isinstance(hours, dict) or set(hours) - set(DAYS):
        raise PostingError("Operating hours require weekday keys.")
    for interval in hours.values():
        if not isinstance(interval, list) or len(interval) != 2 or not all(
            isinstance(value,str) and TIME.fullmatch(value) for value in interval
        ):
            raise PostingError("Enter two local times in HH:MM format for each open day.")
    business.operating_hours = hours
    business.save(update_fields=["name", "category", "timezone", "currency", "operating_hours"])
    return uuid4()


@api(["GET", "POST"])
def profile(request):
    member = require(request, "settings", recent=request.method == "POST")
    if request.method == "POST":
        pk, fresh = mutation(request, member, "business_profile", update_profile)
        return JsonResponse({"id":pk}, status=201 if fresh else 200)
    business = member.business
    return JsonResponse({"name":business.name, "category":business.category, "currency":business.currency,
        "currencies":sorted(set(CURRENCIES) | {business.currency}), "timezone":business.timezone,
        "currency_locked":currency_locked(business),
        "operating_hours":business.operating_hours, "has_logo":BusinessLogo.objects.filter(business=business).exists(),
        "locations":list(business.locations.order_by("name").values_list("name",flat=True))})


@api(["GET", "POST"])
def logo(request):
    member = require(request, "settings" if request.method == "POST" else None, recent=request.method == "POST")
    if request.method == "GET":
        value = BusinessLogo.objects.filter(business=member.business).values_list("image",flat=True).first()
        if value is None:
            raise PostingError("No logo configured.", 404)
        response = HttpResponse(bytes(value),content_type="image/jpeg")
        response["Cache-Control"] = "private, no-store"
        return response
    if request.content_type != "multipart/form-data" or set(request.FILES) != {"file"}:
        raise PostingError("Choose one JPEG or PNG brand image.")
    file = request.FILES["file"]
    if not 0 < file.size <= MAX_INPUT:
        raise PostingError("Use an image of at most 2 MiB.", 413)
    raw = file.read(MAX_INPUT + 1)
    image = clean_image(raw)
    def save(context, unused):
        BusinessLogo.objects.update_or_create(business=context["business"], defaults={"image":image})
        return uuid4()
    pk, fresh = execute(member, request.headers.get("Idempotency-Key"), "business_logo",
                        {"sha256":hashlib.sha256(raw).hexdigest()}, save)
    return JsonResponse({"id":pk},status=201 if fresh else 200)


@api(["POST"])
def locations(request):
    member = require(request, "settings", recent=True)
    def add(context, data):
        fields(data, ["name"])
        name = label(data["name"], "location", 120)
        _, fresh = Location.objects.get_or_create(business=context["business"],name=name)
        if not fresh:
            raise PostingError("This location already exists.", 409)
        return uuid4()
    pk, fresh = mutation(request, member, "location_added", add)
    return JsonResponse({"id":pk},status=201 if fresh else 200)


urlpatterns = [path("business/profile/", profile), path("business/logo/", logo), path("business/locations/", locations)]
