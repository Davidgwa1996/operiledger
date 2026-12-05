from django.http import JsonResponse
from django.urls import path

from apps.accounts.access import require
from apps.accounts.models import Membership
from apps.ledger.posting import fields
from apps.ledger.views import api, body, mutation, page

from . import services
from .evidence import download, upload


@api(["GET", "POST"])
def cases(request):
    writing = request.method == "POST"
    member = require(request, "investigations" if writing else "messages")
    if writing:
        pk, new = mutation(request, member, "investigation", services.open_case)
        return JsonResponse(services.case_data(services.by_id(member, pk)), status=201 if new else 200)
    rows, next_offset = page(request, services.visible(member).order_by("-created_at", "id"))
    return JsonResponse({"investigations": [services.case_data(row) for row in rows], "next_offset": next_offset})


@api(["GET"])
def assignees(request):
    member = require(request, "investigations")
    rows, next_offset = page(request, Membership.objects.filter(
        business=member.business, status="approved",
    ).select_related("user").order_by("user__name", "id"))
    return JsonResponse({"members": [{"id": row.id, "name": row.user.name or row.user.email} for row in rows],
                         "next_offset": next_offset})


@api(["GET"])
def detail(request, case_id):
    member = require(request, "messages")
    case = services.by_id(member, case_id)
    result = services.case_data(case)
    rows, next_offset = page(request, case.messages.select_related("actor__user").order_by("created_at", "id"))
    result.update(messages=[services.message_data(row) for row in rows], next_offset=next_offset,
                  evidence=list(case.evidence.order_by("created_at").values("id", "created_at")[:100]))
    return JsonResponse(result)


@api(["POST"])
def messages(request, case_id):
    member = require(request, "messages")
    data = body(request)
    fields(data, ["text"])
    data["investigation_id"] = str(case_id)
    services.by_id(member, case_id)
    pk, new = mutation(request, member, "investigation_message", services.reply, data)
    return JsonResponse({"id": str(pk)}, status=201 if new else 200)


@api(["POST"])
def status(request, case_id):
    member = require(request, "investigations")
    data = body(request)
    fields(data, ["status", "reason"])
    data["investigation_id"] = str(case_id)
    pk, new = mutation(request, member, "investigation_status", services.transition, data)
    return JsonResponse({"id": str(pk)}, status=201 if new else 200)


urlpatterns = [
    path("investigations/", cases), path("investigations/assignees/", assignees),
    path("investigations/<uuid:case_id>/", detail),
    path("investigations/<uuid:case_id>/messages/", messages), path("investigations/<uuid:case_id>/status/", status),
    path("evidence/", upload), path("evidence/<uuid:evidence_id>/", download),
]
