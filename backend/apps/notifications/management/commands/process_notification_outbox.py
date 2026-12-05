from django.core.management.base import BaseCommand, CommandError

from apps.ledger.posting import PostingError
from apps.notifications.services import process_pending


class Command(BaseCommand):
    help = "Deliver a bounded batch of queued notifications and record external delivery failures."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=50)

    def handle(self, **options):
        try:
            result = process_pending(options["limit"])
        except PostingError as exc:
            raise CommandError(exc.detail) from exc
        self.stdout.write(" ".join(f"{key}={value}" for key, value in result.items()))
