from django.http import JsonResponse
from django.urls import path
from django.utils import timezone

from apps.accounts.access import require
from apps.ledger.posting import PostingError, fields, money
from apps.ledger.views import api, body, page

from .models import Notice, NoticePreference
from .services import EVENTS


@api(["GET"])
def notifications(request):
    member = require(request)
    qs = Notice.objects.filter(business=member.business, recipient=member)
    count = qs.filter(read_at=None).count()
    if request.GET.get("unread") == "1":
        qs = qs.filter(read_at=None)
    rows, next_offset = page(request, qs.select_related("event").order_by("-event__created_at", "id"))
    return JsonResponse({"notifications": [{
        "id": row.id, "category": row.category, "title": row.title, "target": row.target,
        "severity": row.severity, "read": row.read_at is not None, "created_at": row.event.created_at,
    } for row in rows], "next_offset": next_offset, "unread_count": count})


@api(["POST"])
def read(request, notice_id):
    member = require(request)
    data = body(request)
    fields(data, ["read"])
    if type(data["read"]) is not bool:
        raise PostingError("Specify the desired read state.")
    notice = Notice.objects.select_for_update().filter(business=member.business, recipient=member, id=notice_id).first()
    if notice is None:
        raise PostingError("Notification unavailable.", 404)
    if (notice.read_at is not None) != data["read"]:
        notice.read_at = timezone.now() if data["read"] else None
        notice.save(update_fields=["read_at"])
    return JsonResponse({"id": str(notice.id), "read": notice.read_at is not None})


urlpatterns = [
    path("notifications/", notifications),
    path("notifications/<uuid:notice_id>/read/", read),
]


@api(["GET", "POST"])
def preferences(request):
    member = require(request)
    allowed = sorted({category for _, category, _ in EVENTS.values()} - {"security"} | {"operations"})
    if request.method == "POST":
        data = body(request)
        fields(data, ["muted_categories"])
        values = data["muted_categories"]
        if not isinstance(values, list) or any(type(v) is not str or v not in allowed for v in values):
            raise PostingError("Choose supported notification categories.")
        row, _ = NoticePreference.objects.update_or_create(business=member.business, member=member,
            defaults={"muted_categories": sorted(set(values))})
    else:
        row = NoticePreference.objects.filter(member=member, business=member.business).first()
    return JsonResponse({"muted_categories": row.muted_categories if row else [], "categories": allowed})


urlpatterns.append(path("notifications/preferences/", preferences))


@api(["GET", "POST"])
def thresholds(request):
    from uuid import uuid4

    from apps.business.models import Business
    from apps.ledger.models import PostingAudit
    from apps.ledger.posting import event_fields

    member = require(request, "settings", recent=request.method == "POST")
    business = Business.objects.select_for_update().get(pk=member.business_id)
    if request.method == "POST":
        data = body(request)
        fields(data, ["large_sale_threshold"])
        raw = data["large_sale_threshold"]
        threshold = str(money(raw, "large sale threshold")) if raw is not None else None
        business.financial_settings = {**business.financial_settings, "large_sale_threshold": threshold}
        business.save(update_fields=["financial_settings"])
        PostingAudit.objects.create(**event_fields(member), action="large_sale_threshold_updated", target=uuid4())
    return JsonResponse({"large_sale_threshold": business.financial_settings.get("large_sale_threshold")})


urlpatterns.append(path("notifications/thresholds/", thresholds))


@api(["POST"])
def reminders(request):
    from .reminders import due_reminders
    member = require(request, "settings")
    fields(body(request), [])
    return JsonResponse(due_reminders(member.business))


urlpatterns.append(path("notifications/reminders/", reminders))
