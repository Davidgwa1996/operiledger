"""Provision a fictional tenant in the local Compose database."""
import getpass
import sys
from datetime import timedelta
from uuid import uuid4

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from apps.accounts.factors import audit, consume_totp, enrollment_secret, recovery_codes
from apps.accounts.models import Membership, SecurityEvent, User
from apps.business.models import Business
from apps.catalog.services import create_product, update_product
from apps.expenses.services import record_expense, submit_claim
from apps.inventory.services import receive
from apps.ledger.models import ReportedPayment
from apps.ledger.posting import day, execute
from apps.reconciliation import services as treasury
from apps.reconciliation.suppliers import create_supplier
from apps.reports.controls import open_cycle
from apps.sales.services import sell

ADDRESSES = {role: f"{role}@demo.operiledger.invalid" for role in ("owner", "employee")}
MARKER = "local_preview_created"


def require_local_database():
    db = connection.settings_dict
    if (settings.SETTINGS_MODULE, db["HOST"], db["NAME"], db["USER"]) != (
        "config.settings.development", "db", "operiledger_local", "operiledger",
    ):
        raise CommandError("Demo setup requires the local Compose development database.")


@transaction.atomic
def seed():
    # Serialise two launches, including an initial run before either identity exists.
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [624881016])
    existing = SecurityEvent.objects.filter(action=MARKER, business__owner__email=ADDRESSES["owner"]).first()
    if existing:
        return existing.business, False
    if User.objects.filter(email__in=ADDRESSES.values()).exists():
        raise CommandError("A reserved demo identity is already in use. Existing accounts were preserved.")
    owner = User.objects.create_user(ADDRESSES["owner"], name="Demo owner")
    clerk = User.objects.create_user(ADDRESSES["employee"], name="Demo cashier")
    shop = Business.objects.create(name="Kijani Fuel · Fictional demo", owner=owner, category="Fuel station")
    boss = Membership.objects.create(user=owner, business=shop, role="owner", status="approved")
    staff = Membership.objects.create(user=clerk, business=shop, role="employee", status="approved")
    today = day(shop)

    def post(actor, operation, service, **payload):
        return str(execute(actor, uuid4(), operation, payload, service)[0])

    diesel = post(boss, "product", create_product, sku="DEMO-DIESEL", name="Diesel", unit="litres", price="180")
    post(boss, "product_update", update_product, product_id=diesel, tank_capacity="15000")
    petrol = post(boss, "product", create_product, sku="DEMO-PETROL", name="Petrol", unit="litres", price="195")
    post(boss, "stock_receipt", receive, product_id=petrol, kind="opening", quantity="2000",
         purchase_cost="320000", reference="DEMO-OPEN-1")
    post(boss, "open_cycle", open_cycle, product_id=diesel, name="Diesel delivery and sales")
    supplier = post(boss, "supplier", create_supplier, name="Fictional Valley Fuels")
    post(boss, "stock_receipt", receive, product_id=diesel, kind="purchase", quantity="10000",
         purchase_cost="1500000", reference="DEMO-DELIVERY-1",
         charges=[{"description": "Inbound transport", "amount": "40000"}, {"description": "Handling", "amount": "10000"}],
         supplier_invoice={"supplier_id": supplier, "reference": "DEMO-INV-1",
                           "due_date": (today + timedelta(days=14)).isoformat()})
    sale = post(staff, "sale", sell, items=[{"product_id": diesel, "quantity": "1000", "price_version": 1}],
                payments=[{"method": "cash", "amount": "180000"}])
    cash = post(boss, "money_account", treasury.account_create, method="cash", name="Demo till", opening_balance="0")
    receipt = post(boss, "verified_receipt", treasury.create_receipt, account_id=cash, reference="DEMO-COUNT-1",
                   amount="178000", observed_date=today.isoformat())
    payment = ReportedPayment.objects.get(business=shop, sale_id=sale)
    post(boss, "receipt_match", treasury.allocate, receipt_id=receipt, payment_id=str(payment.pk), amount="178000")
    category = str(shop.expense_categories.get(name="Maintenance").pk)
    post(boss, "expense", record_expense, category_id=category, incurred=today.isoformat(), amount="12000",
         description="Forecourt maintenance", funding="payable")
    post(staff, "claim", submit_claim, category_id=category, amount="500", incurred=today.isoformat(),
         description="Replacement gloves", reason="Forecourt cleaning", source="employee")
    audit(boss, MARKER)
    return shop, True


class Command(BaseCommand):
    help = "Seed the fictional local fuel business. Optionally activate one demo login in a private terminal."

    def add_arguments(self, parser):
        parser.add_argument("--activate", choices=ADDRESSES)

    def handle(self, *args, **options):
        require_local_database()
        shop, created = seed()
        self.stdout.write("Fictional demo created." if created else "Fictional demo already exists.")
        role = options["activate"]
        if role:
            if not sys.stdin.isatty() or not self.stdout.isatty():
                raise CommandError("Run activation in a private interactive terminal.")
            self.activate(shop, role)

    @transaction.atomic
    def activate(self, shop, role):
        member = Membership.objects.select_related("user").select_for_update().get(
            business=shop, user__email=ADDRESSES[role], role=role, status="approved", user__is_active=True,
        )
        user = member.user
        if user.has_usable_password():
            self.stdout.write(f"Already activated. Sign in as {user.email}.")
            return
        password = getpass.getpass(f"Choose a private password for {user.email}: ")
        if password != getpass.getpass("Confirm password: "):
            raise CommandError("The passwords differ. Activation rolled back.")
        try:
            validate_password(password, user)
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from error
        if role == "owner":
            self.stdout.write("Add this setup key to your authenticator for the fictional demo owner:")
            self.stdout.write(enrollment_secret(user))
            if not consume_totp(user, getpass.getpass("Current six-digit code: ").strip()):
                raise CommandError("Authenticator verification failed. Activation rolled back.")
        user.set_password(password)
        user.save(update_fields=["password"])
        codes = recovery_codes(user)
        audit(member, "local_preview_activated")
        transaction.on_commit(lambda: self.stdout.write(
            f"Activated {user.email}. Store your single-use recovery codes privately:\n" + "\n".join(codes)
        ))
