from django.core.management.base import BaseCommand

from apps.business.models import Business
from apps.notifications.reminders import due_reminders


class Command(BaseCommand):
    help = "Create due expense drafts and overdue payment notices for each business."

    def handle(self, **options):
        recurring = overdue = 0
        for business in Business.objects.all().iterator():
            result = due_reminders(business)
            recurring += result["recurring"]
            overdue += result["overdue"]
        self.stdout.write(f"Created {recurring} recurring drafts and {overdue} overdue notices.")
