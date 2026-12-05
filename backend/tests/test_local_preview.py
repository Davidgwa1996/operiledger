from datetime import timedelta
from decimal import Decimal
from io import StringIO
from secrets import token_urlsafe
from unittest.mock import patch

import pyotp
import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client
from django.utils import timezone

from apps.accounts.factors import enrollment_secret
from apps.accounts.management.commands.seed_demo import ADDRESSES, Command, seed
from apps.accounts.models import Membership, RecoveryCode
from apps.ledger.models import Journal, Product, Sale
from apps.ledger.posting import day
from apps.reports.management import management_summary
from apps.reports.statements import statement
from apps.reports.views import rows_for


@pytest.mark.django_db(transaction=True)
def test_demo_is_atomic_repeatable_and_reports_tie_to_postings():
    with pytest.raises(CommandError, match="local Compose"):
        call_command("seed_demo", stdout=StringIO())
    shop, created = seed()
    assert created and seed() == (shop, False)
    assert Sale.objects.filter(business=shop).count() == 1
    assert Journal.objects.filter(business=shop, sealed=True).count() == 6
    assert all(not m.user.has_usable_password() for m in Membership.objects.filter(business=shop))
    owner = Membership.objects.get(business=shop, user__email=ADDRESSES["owner"])
    today = day(shop)
    data = statement(shop, today, today)
    pnl = data["profit_loss"]
    assert (pnl["net_revenue"], pnl["cogs"], pnl["gross_profit"], pnl["operating_expenses"], pnl["operating_profit"]) == (
        180000, 155000, 25000, 12000, 13000,
    )
    diesel = Product.objects.get(business=shop, sku="DEMO-DIESEL")
    assert (diesel.available, diesel.carrying_value) == (9000, 1395000)
    management = management_summary(owner, today, today, data["trial_balance"])
    assert (management["gross_sales"], management["supplier_payables"], management["total_payables"]) == (180000, 1550000, 1562000)
    assert (management["pending_claims"], management["upcoming_obligations"]) == (1, 1)
    assert management["collections"]["variance"] == Decimal("-2000.00") and management["last_cash_count"] is None
    _, purchases = rows_for(shop, "purchase-prices", today, today)
    receipt = purchases.get(reference="DEMO-DELIVERY-1")
    assert (receipt["net_unit_price"], receipt["landed_unit_cost"]) == (150, 155)
    assert rows_for(shop, "supplier-ageing", today, today)[1].get()["age_band"] == "Current"
    call_command("verify_ledger", stdout=StringIO())


@pytest.mark.django_db(transaction=True)
def test_private_preview_activation_authenticates_both_roles_once():
    shop, _ = seed()
    def login(client, payload):
        return client.post("/api/v1/auth/login", payload, content_type="application/json",
                           headers={"X-CSRFToken":client.cookies["csrftoken"].value})
    for role, email in ADDRESSES.items():
        member = Membership.objects.select_related("user").get(business=shop, user__email=email)
        password = token_urlsafe(32)
        secret = enrollment_secret(member.user) if role == "owner" else None
        instant = timezone.now()
        inputs = [password, password, *([pyotp.TOTP(secret).at(instant)] if secret else [])]
        with patch("django.utils.timezone.now", return_value=instant), patch("getpass.getpass", side_effect=inputs):
            Command(stdout=StringIO()).activate(shop, role)
        with patch("getpass.getpass", side_effect=AssertionError("Account already activated")):
            Command(stdout=StringIO()).activate(shop, role)
        assert RecoveryCode.objects.filter(user=member.user).count() == 8
        client = Client(enforce_csrf_checks=True)
        client.get("/api/v1/auth/session")
        payload = {"email":email, "password":password}
        if secret:
            assert login(client, payload).json()["mfa_required"]
            later = instant + timedelta(seconds=31)
            payload["code"] = pyotp.TOTP(secret).at(later)
            with patch("django.utils.timezone.now", return_value=later):
                assert login(client, payload).json()["role"] == role
        else:
            assert login(client, payload).json()["role"] == role
        assert client.get("/api/v1/dashboard/").status_code == 200
