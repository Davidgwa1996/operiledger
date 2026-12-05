import getpass
import sys

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import IntegrityError, connection, transaction

from apps.accounts.factors import audit, consume_totp, enrollment_secret, recovery_codes
from apps.accounts.models import Membership, User
from apps.business.models import Business


class Command(BaseCommand):
    help = "Create the first business and its MFA-protected original owner in a private interactive terminal."

    def handle(self, *args, **options):
        if not sys.stdin.isatty() or not self.stdout.isatty():
            raise CommandError("Open a private interactive terminal with a TTY to enrol the owner.")
        if Business.objects.exists():
            raise CommandError("The original business has already been created.")
        email = input("Owner email: ").strip().lower()
        name = input("Business name: ").strip()
        currency = input("Currency [KES]: ").strip().upper() or "KES"
        zone = input("IANA timezone [Africa/Nairobi]: ").strip() or "Africa/Nairobi"
        password = getpass.getpass("Owner password: ")
        if password != getpass.getpass("Confirm password: "):
            raise CommandError("Password confirmation did not match.")
        try:
            validate_email(email)
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_advisory_xact_lock(%s)", [624881015])
                if Business.objects.exists():
                    raise CommandError("The original business has already been created.")
                user = User(email=email, name=email.split("@")[0])
                user.full_clean(exclude=["password", "totp_ciphertext"])
                validate_password(password, user)
                user.set_password(password)
                user.save()
                business = Business(name=name, currency=currency, timezone=zone, owner=user)
                business.full_clean(exclude=["operating_hours", "financial_settings", "inventory_settings", "notification_preferences"])
                business.save()
                from apps.catalog.units import seed
                seed(business)
                member = Membership.objects.create(
                    business=business, user=user, role=Membership.Role.OWNER, status=Membership.Status.APPROVED,
                )
                self.stdout.write("In your authenticator, add OperiLedger as a time-based six-digit account.")
                self.stdout.write("Private setup key: " + enrollment_secret(user))
                if not consume_totp(user, getpass.getpass("Current authenticator code: ").strip()):
                    raise CommandError("Authenticator verification failed. Setup was rolled back.")
                codes = recovery_codes(user)
                audit(member, "original_owner_bootstrapped")
            self.stdout.write("Save these single-use recovery codes in your password manager:")
            self.stdout.write("\n".join(codes))
            self.stdout.write("Owner created. Sign in with the next authenticator code.")
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages)) from exc
        except IntegrityError as exc:
            raise CommandError("Owner setup conflicts with an existing record.") from exc
