from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Membership
from apps.expenses.models import ClaimDecision, Expense, Reimbursement
from apps.investigations.models import Investigation, Message
from apps.ledger.models import OutboxEvent
from apps.ledger.posting import PostingError

from .models import Delivery, Notice, NoticePreference

# Routes are fixed application paths. Sensitive fields stay on the protected detail API.
EVENTS = {
    "sale": ("Sale recorded", "sales", "/sales"),
    "stock_receipt": ("Stock received", "inventory", "/inventory"),
    "price": ("Selling price changed", "inventory", "/inventory"),
    "claim": ("Expense claim submitted", "expenses", "/expenses"),
    "claim_decision": ("Expense claim reviewed", "expenses", "/expenses"),
    "expense": ("Expense posted", "expenses", "/expenses"),
    "reimbursement": ("Employee reimbursement recorded", "expenses", "/expenses"),
    "investigation": ("Investigation opened", "investigations", "/investigations"),
    "investigation_message": ("Investigation reply received", "investigations", "/investigations"),
    "investigation_status": ("Investigation status changed", "investigations", "/investigations"),
    "quantity_correction": ("Sale correction recorded", "corrections", "/sales"),
    "sale_return": ("Customer return approved", "corrections", "/sales"),
    "sale_void": ("Sale voided", "corrections", "/sales"),
    "tender_change": ("Reported payment reclassified", "corrections", "/sales"),
    "match_reversal": ("Receipt allocation reversed", "corrections", "/reconciliation"),
    "overdue_customer": ("Customer repayment overdue", "payments", "/reports?register=receivable-ageing"),
    "overdue_supplier": ("Supplier invoice overdue", "payments", "/reports?register=supplier-ageing"),
    "refund": ("Refund paid", "corrections", "/sales"),
    "low_stock": ("Stock at or below reorder level", "inventory", "/inventory"),
    "large_sale": ("Sale reached the configured alert amount", "sales", "/sales"),
    "stock_adjustment": ("Stock adjustment posted", "inventory", "/inventory"),
    "stock_observation": ("Physical count submitted", "inventory", "/inventory"),
    "credit_repayment": ("Customer repayment reported", "payments", "/reconciliation"),
    "security": ("Business account security event", "security", "/team"),
    "registration": ("Membership awaiting approval", "security", "/team"),
    "recurring_draft": ("Recurring expense draft available", "expenses", "/expenses"),
}


def recipients(event):
    members = set(Membership.objects.filter(
        business_id=event.business_id, role__in=["owner", "co_owner"], status="approved",
    ).values_list("user_id", flat=True))
    case = None
    if event.action == "investigation":
        case = Investigation.objects.filter(id=event.target, business_id=event.business_id).select_related("assignee").first()
    elif event.action in ("investigation_message", "investigation_status"):
        msg = Message.objects.filter(id=event.target, business_id=event.business_id).select_related("investigation__assignee").first()
        case = msg.investigation if msg else None
    if case:
        members.add(case.assignee.user_id)
        members.add(case.actor.user_id)
    if event.action == "claim_decision":
        person = ClaimDecision.objects.filter(id=event.target, business_id=event.business_id).values_list("claim__actor__user_id", flat=True).first()
        members.add(person)
    if event.action == "reimbursement":
        members.add(Reimbursement.objects.filter(id=event.target, business_id=event.business_id).values_list(
            "expense__claim__actor__user_id", flat=True).first())
    if event.action == "expense":
        members.add(Expense.objects.filter(id=event.target, business_id=event.business_id).values_list("claim__actor__user_id", flat=True).first())
    return Membership.objects.filter(business_id=event.business_id, user_id__in=list(members), status="approved")


def deliver_in_app(event):
    title, category, target = EVENTS.get(event.action, ("Business activity recorded", "operations", "/"))
    for member in recipients(event):
        muted = NoticePreference.objects.filter(member=member, business=event.business,
                                               muted_categories__contains=[category]).exists()
        notice, _ = Notice.objects.get_or_create(
            business=event.business, event=event, recipient=member,
            defaults={"title": title, "category": category, "target": target, "read_at": timezone.now() if muted else None,
                      "severity": "attention" if category in ("security", "investigations", "corrections") else "info"},
        )
        for channel in ("email", "push"):
            if not muted and event.business.notification_preferences.get(channel) is True:
                Delivery.objects.get_or_create(
                    business=event.business, notice=notice, channel=channel,
                    defaults={"next_attempt": timezone.now()},
                )
    if event.delivered_at is None:
        event.delivered_at = timezone.now()
        event.save(update_fields=["delivered_at"])


def unavailable(delivery):
    raise ConnectionError("External delivery unavailable")


@transaction.atomic
def process_pending(limit=50, transport=unavailable):
    if type(limit) is not int or not 1 <= limit <= 250:
        raise PostingError("Batch size must be 1–250.")
    unprocessed = OutboxEvent.objects.select_for_update(skip_locked=True).filter(delivered_at__isnull=True).order_by("created_at")[:limit]
    for event in unprocessed:
        deliver_in_app(event)
    pending = Delivery.objects.select_for_update(skip_locked=True).filter(
        status__in=["pending", "retry"], next_attempt__lte=timezone.now(),
    ).order_by("next_attempt")[:limit]
    result = {"delivered": 0, "retry": 0, "failed": 0}
    for delivery in pending:
        delivery.attempts += 1
        try:
            transport(delivery)
            delivery.status = "delivered"
            delivery.error_code = ""
        except (ConnectionError, TimeoutError, OSError):
            delivery.status = "failed" if delivery.attempts >= 3 else "retry"
            delivery.error_code = "channel_unavailable"
            delivery.next_attempt = timezone.now() + timedelta(minutes=2 ** delivery.attempts)
        delivery.save(update_fields=["attempts", "status", "error_code", "next_attempt"])
        result[delivery.status] += 1
    return result
