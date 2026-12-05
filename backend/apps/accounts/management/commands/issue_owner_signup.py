from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email

from apps.accounts.signup import issue_token


class Command(BaseCommand):
    help = "Issue a private, local-only email verification code for a fictional owner."

    def handle(self, *args, **options):
        if settings.OWNER_SIGNUP_MODE != "local" or settings.SETTINGS_MODULE != "config.settings.development":
            raise CommandError("Local development registration only.")
        if not self.stdout.isatty():
            raise CommandError("Use a private interactive terminal.")
        email = input("Fictional owner email: ").strip().lower()
        try:
            validate_email(email)
        except ValidationError as exc:
            raise CommandError("Invalid email.") from exc
        self.stdout.write("Private verification code (expires in 20 minutes):")
        self.stdout.write(issue_token(email))
