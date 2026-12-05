from django.db import transaction

from apps.accounts.models import Membership
from apps.business.models import Business
from apps.expenses.services import generate_drafts
from apps.ledger.models import OutboxEvent
from apps.ledger.posting import event_fields, log_event
from apps.reports.management import obligations


@transaction.atomic
def due_reminders(business):
    business = Business.objects.select_for_update().get(pk=business.pk)
    owner = Membership.objects.get(business=business, user_id=business.owner_id, role="owner", status="approved")
    context = event_fields(owner)
    today = context["business_date"]
    created = {"recurring": generate_drafts(business), "overdue": 0}
    for suppliers, action in ((False, "overdue_customer"), (True, "overdue_supplier")):
        existing = OutboxEvent.objects.filter(business=business, action=action).values("target")
        overdue = obligations(business, today, suppliers=suppliers).filter(
            due_date__lt=today, outstanding__gt=0).exclude(pk__in=existing).order_by("due_date", "pk")
        for record_id in overdue.values_list("pk", flat=True)[:100]:
            log_event(context, action, record_id)
            created["overdue"] += 1
    return created
