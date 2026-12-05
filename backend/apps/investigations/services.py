from datetime import date

from apps.accounts.access import can
from apps.accounts.models import Membership
from apps.expenses.models import Expense
from apps.ledger.models import ReportedPayment, Sale
from apps.ledger.posting import PostingError, fields, identifier, label

from .models import Investigation, Message

SOURCES = {"sale": Sale, "expense": Expense, "payment": ReportedPayment}
FINAL = {"closed", "resolved"}
TRANSITIONS = {
    "open": {"awaiting_response", "under_review", "resolved"},
    "awaiting_response": {"under_review", "resolved"},
    "response_received": {"awaiting_response", "under_review", "resolved"},
    "under_review": {"awaiting_response", "resolved"},
    "resolved": {"closed", "reopened"},
    "closed": {"reopened"},
    "reopened": {"awaiting_response", "under_review", "resolved"},
}


def visible(member):
    qs = Investigation.objects.filter(business=member.business)
    if not can(member, "investigations"):
        qs = qs.filter(assignee=member).exclude(status__in=FINAL)
    return qs


def by_id(member, raw, lock=False):
    qs = visible(member)
    if lock:
        qs = qs.select_for_update()
    case = qs.filter(pk=identifier(raw, "investigation")).first()
    if case is None:
        raise PostingError("Investigation unavailable.", 404)
    return case


def open_case(context, payload):
    fields(payload, ["source_type", "source_id", "assignee_id", "question"], ["priority", "due_date"])
    if not can(context["actor"], "investigations"):
        raise PostingError("Investigation management permission is required.", 403)
    kind = payload["source_type"]
    if not isinstance(kind, str) or kind not in SOURCES:
        raise PostingError("Select a supported transaction type.")
    source = SOURCES[kind].objects.filter(business=context["business"], pk=identifier(payload["source_id"], "transaction")).first()
    if source is None:
        raise PostingError("Transaction unavailable.", 404)
    priority = payload.get("priority", "normal")
    if priority not in ("normal", "high", "urgent"):
        raise PostingError("Unknown priority.")
    assignee_id = payload["assignee_id"]
    if type(assignee_id) is not int or not 0 < assignee_id < 2**63:
        raise PostingError("Invalid assignee.")
    assignee = Membership.objects.filter(pk=assignee_id, business=context["business"], status="approved").first()
    if not assignee:
        raise PostingError("Assignee unavailable.", 404)
    try:
        due = date.fromisoformat(payload["due_date"]) if payload.get("due_date") else None
    except (ValueError, TypeError) as exc:
        raise PostingError("Use an ISO due date.") from exc
    question = label(payload["question"], "question", 1000)
    return Investigation.objects.create(
        **context, **{kind: source}, assignee=assignee, question=question, priority=priority, due_date=due,
    ).id


def reply(context, payload):
    fields(payload, ["investigation_id", "text"])
    case = by_id(context["actor"], payload["investigation_id"], lock=True)
    if case.status in FINAL:
        raise PostingError("Reopen this investigation before replying.", 409)
    text = label(payload["text"], "message", 2000)
    if can(context["actor"], "investigations"):
        case.status = "awaiting_response"
    else:
        case.status = "response_received"
    case.save(update_fields=["status"])
    return Message.objects.create(**context, investigation=case, kind=case.status, text=text).id


def transition(context, payload):
    fields(payload, ["investigation_id", "status", "reason"])
    if not can(context["actor"], "investigations"):
        raise PostingError("Investigation management permission is required.", 403)
    case = by_id(context["actor"], payload["investigation_id"], lock=True)
    status = payload["status"]
    if not isinstance(status, str) or status not in TRANSITIONS[case.status]:
        raise PostingError("This status change is unavailable.", 409)
    reason = label(payload["reason"], "reason", 1000)
    case.status = status
    case.save(update_fields=["status"])
    return Message.objects.create(**context, investigation=case, kind=status, text=reason).id


def case_data(case):
    source = next(k for k in SOURCES if getattr(case, k + "_id") is not None)
    return {
        "id": str(case.id), "source_type": source, "source_id": str(getattr(case, source + "_id")),
        "assignee_id": case.assignee_id, "question": case.question, "priority": case.priority,
        "status": case.status, "due_date": case.due_date, "created_at": case.created_at,
    }


def message_data(msg):
    return {"id": str(msg.id), "text": msg.text, "kind": msg.kind, "created_at": msg.created_at,
            "author": msg.actor.user.name or msg.actor.user.email}
