from django.core.management.base import BaseCommand

from apps.accounts.models import SecurityEvent


class Command(BaseCommand):
    help = "List recorded closure and erasure requests for authorised review. No records are changed."

    def handle(self, *args, **options):
        events = SecurityEvent.objects.filter(
            action__in=["account_closure_requested", "personal_erasure_requested"],
        ).order_by("created_at")
        for event in events.iterator():
            self.stdout.write(f"Request {event.pk} ({event.action}): business={event.business_id} "
                              f"user={event.subject_id} at {event.created_at.isoformat()}")
        self.stdout.write(f"Recorded requests: {events.count()}. Review ownership, retention and obligations before closure.")
