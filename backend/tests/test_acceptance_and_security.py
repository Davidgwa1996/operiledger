"""HTTP and service acceptance tests covering permissions, voids, tender changes, settings, CSV safety and DST."""
import io
import json
import secrets
from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

import pyotp
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from PIL import Image

from apps.accounts.factors import enrollment_secret
from apps.accounts.models import Membership, User
from apps.business.models import Business
from apps.catalog.services import create_product
from apps.expenses.models import Category
from apps.inventory.services import receive
from apps.ledger.models import Product
from apps.ledger.posting import day
from apps.ledger.test_posting import run
from apps.notifications.models import Notice
from apps.reconciliation.services import account_create, create_receipt
from apps.reports.controls import cycle_summary, open_cycle
from apps.reports.models import StockCycle
from apps.sales.services import sell

pytestmark = pytest.mark.django_db


def _png_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (16, 16), color=(37, 99, 235)).save(buf, format="PNG")
    return buf.getvalue()


def _client():
    c = Client(enforce_csrf_checks=True)
    assert c.get("/api/v1/auth/session").status_code == 200
    return c


def _post(client, path, data, key=None):
    headers = {"X-CSRFToken": client.cookies["csrftoken"].value}
    if key is not None:
        headers["Idempotency-Key"] = str(key)
    return client.post(f"/api/v1/{path}", json.dumps(data), content_type="application/json", headers=headers)


def _setup_shop():
    owner_pwd = secrets.token_urlsafe(24)
    staff_pwd = secrets.token_urlsafe(24)
    peer_pwd = secrets.token_urlsafe(24)
    owner_user = User.objects.create_user("owner-q@example.test", owner_pwd, name="Owner Q")
    business = Business.objects.create(name="Acceptance Fuel", owner=owner_user, currency="KES", timezone="Africa/Nairobi")
    owner = Membership.objects.create(business=business, user=owner_user, role="owner", status="approved")
    secret = enrollment_secret(owner_user)
    owner_user.totp_confirmed = True
    owner_user.save(update_fields=["totp_confirmed"])

    staff_user = User.objects.create_user("staff-q@example.test", staff_pwd, name="Staff Q")
    staff = Membership.objects.create(business=business, user=staff_user, role="employee", status="approved")
    peer_user = User.objects.create_user("peer-q@example.test", peer_pwd, name="Peer Q")
    peer = Membership.objects.create(business=business, user=peer_user, role="employee", status="approved")

    owner_client = _client()
    assert _post(owner_client, "auth/login", {
        "email": owner_user.email, "password": owner_pwd, "code": pyotp.TOTP(secret).now(),
    }).status_code == 200
    staff_client = _client()
    assert _post(staff_client, "auth/login", {"email": staff_user.email, "password": staff_pwd}).status_code == 200
    peer_client = _client()
    assert _post(peer_client, "auth/login", {"email": peer_user.email, "password": peer_pwd}).status_code == 200
    return owner, staff, peer, owner_client, staff_client, peer_client


def test_q_employee_permission_boundaries_and_private_claims():
    owner, _staff, _peer, owner_client, staff_client, peer_client = _setup_shop()
    product_id = str(run(owner, create_product, {"sku": "PMS", "name": "Petrol", "unit": "litres", "price": "180"}))
    run(owner, receive, {"product_id": product_id, "kind": "opening", "quantity": "100", "purchase_cost": "15000"})

    # Peer posts a private claim and a sale.
    cat_id = str(Category.objects.filter(business=owner.business).exclude(treatment="inventory_acquisition").first().id)
    today = day(owner.business).isoformat()
    assert _post(peer_client, "claims/", {
        "category_id": cat_id, "amount": "450.00", "incurred": today,
        "description": "Peer private claim", "reason": "Travel", "source": "employee",
    }, uuid4()).status_code == 201
    assert _post(peer_client, "sales/", {
        "items": [{"product_id": product_id, "quantity": "5", "price_version": 1}],
        "payments": [{"method": "cash", "amount": "900.00", "reference": ""}],
    }, uuid4()).status_code == 201

    # Employee cannot read confidential costs, journals, reports, official expense ledger, or other staff sales/claims.
    dash = staff_client.get("/api/v1/dashboard/").json()
    assert "cogs" not in dash and "gross_profit" not in dash and "inventory_value" not in dash
    assert staff_client.get("/api/v1/journals/").status_code == 403
    assert staff_client.get("/api/v1/reports/").status_code == 403
    assert staff_client.get("/api/v1/reports/records/expenses/?format=csv").status_code == 403
    assert staff_client.get("/api/v1/expenses/").status_code == 403
    assert staff_client.get("/api/v1/business/profile/").status_code == 403

    assert _post(staff_client, "products/", {"sku": "X", "name": "X", "unit": "litres", "price": "10"}, uuid4()).status_code == 403
    assert _post(staff_client, "prices/", {"product_id": product_id, "price": "190", "price_version": 1}, uuid4()).status_code == 403
    assert _post(staff_client, "stock-receipts/", {
        "product_id": product_id, "kind": "purchase", "quantity": "10", "purchase_cost": "100",
    }, uuid4()).status_code == 403
    assert _post(staff_client, "reconciliation/receipts/", {
        "account_id": str(uuid4()), "reference": "R1", "amount": "900", "observed_date": today,
    }, uuid4()).status_code == 403

    assert staff_client.get("/api/v1/claims/").json()["claims"] == []
    assert staff_client.get("/api/v1/sales/").json()["sales"] == []
    assert owner_client.get("/api/v1/claims/").json()["claims"][0]["description"] == "Peer private claim"


def test_void_tender_change_and_dashboard_reconciliation_cycle_parity():
    owner, staff, _, owner_client, _staff_client, _ = _setup_shop()
    p1 = str(run(owner, create_product, {"sku": "DSL", "name": "Diesel", "unit": "litres", "price": "180"}))
    p2 = str(run(owner, create_product, {"sku": "OIL", "name": "Engine Oil", "unit": "litres", "price": "500"}))
    run(owner, receive, {"product_id": p1, "kind": "opening", "quantity": "100", "purchase_cost": "15000"})
    run(owner, receive, {"product_id": p2, "kind": "opening", "quantity": "20", "purchase_cost": "6000"})
    cash_acct = str(run(owner, account_create, {"name": "Till", "method": "cash", "opening_balance": "0"}))
    momo_acct = str(run(owner, account_create, {"name": "Till MoMo", "method": "mobile_money", "opening_balance": "0"}))
    cycle_id = str(run(owner, open_cycle, {"product_id": p1, "name": "Cycle 1"}))

    # Staff records valid sale and duplicate sale, plus a mislabelled cash sale.
    run(staff, sell, {
        "items": [{"product_id": p1, "quantity": "10", "price_version": 1}],
        "payments": [{"method": "cash", "amount": "1800.00"}],
    })
    s_dup = str(run(staff, sell, {
        "items": [{"product_id": p1, "quantity": "5", "price_version": 1}],
        "payments": [{"method": "cash", "amount": "900.00"}],
    }))
    s_mislabeled = str(run(staff, sell, {
        "items": [{"product_id": p1, "quantity": "2", "price_version": 1}],
        "payments": [{"method": "cash", "amount": "360.00"}],
    }))

    # Owner voids s_dup as duplicate never_delivered.
    void_res = _post(owner_client, "sale-voids/", {
        "sale_id": s_dup, "kind": "duplicate", "stock_status": "never_delivered", "reason": "Double tap",
    }, uuid4())
    assert void_res.status_code == 201

    # Owner reclassifies s_mislabeled payment from cash to mobile_money.
    sales_list = owner_client.get("/api/v1/sales/").json()["sales"]
    mislabeled_row = next(row for row in sales_list if row["id"] == s_mislabeled)
    pay_id = mislabeled_row["payments"][0]["id"]
    tc_res = _post(owner_client, "tender-changes/", {
        "payment_id": pay_id, "method": "mobile_money", "reference": "MPESA-360", "reason": "Paid via MoMo",
    }, uuid4())
    assert tc_res.status_code == 201

    # Dashboard excludes s_dup from sales_count, revenue, cogs, gross_profit, and quantities_sold.
    dash = owner_client.get("/api/v1/dashboard/").json()
    assert dash["sales_count"] == 2
    assert Decimal(dash["revenue"]) == Decimal("2160.00")
    assert Decimal(dash["cogs"]) == Decimal("1800.00")
    assert Decimal(dash["gross_profit"]) == Decimal("360.00")
    dsl_qty = next(q for q in dash["quantities_sold"] if q["product_id"] == p1)
    assert Decimal(dsl_qty["quantity"]) == Decimal("12.000")

    # Reconciliation excludes s_dup and allows matching s_mislabeled against mobile_money receipt.
    today = day(owner.business).isoformat()
    rec_data = owner_client.get(f"/api/v1/reconciliation/?start={today}&end={today}").json()
    assert Decimal(rec_data["summary"]["expected"]) == Decimal("2160.00")
    assert all(p["sale_id"] != s_dup for p in rec_data["payments"])
    reclassified_pay = next(p for p in rec_data["payments"] if p["id"] == pay_id)
    assert reclassified_pay["method"] == "mobile_money"
    assert reclassified_pay["reference"] == "MPESA-360"

    momo_receipt = str(run(owner, create_receipt, {
        "account_id": momo_acct, "observed_date": today, "reference": "MPESA-360", "amount": "360.00",
    }))
    assert _post(owner_client, "reconciliation/matches/", {
        "receipt_id": momo_receipt, "payment_id": pay_id, "amount": "360.00",
    }, uuid4()).status_code == 201

    # Stock cycle excludes voided sale and does not count void restock as inventory gain.
    summary = cycle_summary(StockCycle.objects.get(pk=cycle_id))
    assert Decimal(summary["net_revenue"]) == Decimal("2160.00")
    assert Decimal(summary["cogs"]) == Decimal("1800.00")
    assert Decimal(summary["inventory_gains"]) == Decimal("0.00")
    assert Decimal(summary["quantity_sold"]) == Decimal("12.000")

    # Wrong-product replacement void replaces p1 sale with p2 sale cleanly.
    s_wrong = str(run(staff, sell, {
        "items": [{"product_id": p1, "quantity": "1", "price_version": 1}],
        "payments": [{"method": "cash", "amount": "180.00"}],
    }))
    replace_res = _post(owner_client, "sale-voids/", {
        "sale_id": s_wrong, "kind": "wrong_product", "stock_status": "never_delivered", "reason": "Sold oil not diesel",
        "replacement": {
            "items": [{"product_id": p2, "quantity": "1", "price_version": 1}],
            "payments": [{"method": "cash", "amount": "500.00"}],
        },
    }, uuid4())
    assert replace_res.status_code == 201
    assert replace_res.json()["replacement_id"] is not None
    # Verify cash till expected excludes voided sales and reclassified mobile_money sale.
    from apps.reconciliation.models import MoneyAccount
    from apps.reconciliation.services import expected_cash
    assert expected_cash(MoneyAccount.objects.get(pk=cash_acct)) == Decimal("2300.00")


def test_business_profile_currency_lock_logo_threshold_csv_and_zero_residual():
    owner, staff, _, owner_client, staff_client, _ = _setup_shop()

    # Update currency before any posting.
    assert _post(owner_client, "business/profile/", {
        "name": "Operi Fuel Ltd", "category": "Fuel", "timezone": "Africa/Nairobi",
        "currency": "USD", "operating_hours": {"Mon": ["07:00", "20:00"]},
    }, uuid4()).status_code == 201

    # Upload PNG logo -> session reports has_logo=True, GET returns image/jpeg, invalid executable rejected.
    bad_upload = SimpleUploadedFile("bad.exe", b"MZ\x90\x00notanimage", content_type="image/png")
    assert owner_client.post("/api/v1/business/logo/", {"file": bad_upload}, headers={
        "X-CSRFToken": owner_client.cookies["csrftoken"].value, "Idempotency-Key": str(uuid4()),
    }).status_code == 400
    good_logo = SimpleUploadedFile("logo.png", _png_bytes(), content_type="image/png")
    assert owner_client.post("/api/v1/business/logo/", {"file": good_logo}, headers={
        "X-CSRFToken": owner_client.cookies["csrftoken"].value, "Idempotency-Key": str(uuid4()),
    }).status_code == 201
    assert owner_client.get("/api/v1/auth/session").json()["business"]["has_logo"] is True
    logo_res = staff_client.get("/api/v1/business/logo/")
    assert logo_res.status_code == 200 and logo_res["Content-Type"] == "image/jpeg"
    assert "no-store" in logo_res["Cache-Control"]

    # Configure large-sale threshold and post product + stock + sale -> triggers notification & locks currency.
    assert _post(owner_client, "notifications/thresholds/", {"large_sale_threshold": "500.00"}).status_code == 200
    p = str(run(owner, create_product, {"sku": "F1", "name": "Fuel", "unit": "litres", "price": "180"}))
    run(owner, receive, {"product_id": p, "kind": "opening", "quantity": "4", "purchase_cost": "100"})
    # Currency cannot change after journal posting.
    assert _post(owner_client, "business/profile/", {
        "name": "Operi Fuel Ltd", "category": "Fuel", "timezone": "Africa/Nairobi",
        "currency": "KES", "operating_hours": {"Mon": ["07:00", "20:00"]},
    }, uuid4()).status_code == 409

    # Sell 1, then 3 -> exact zero residual on carrying_value and large_sale notification created.
    run(staff, sell, {"items": [{"product_id": p, "quantity": "1", "price_version": 1}],
                      "payments": [{"method": "cash", "amount": "180.00"}]})
    run(staff, sell, {"items": [{"product_id": p, "quantity": "3", "price_version": 1}],
                      "payments": [{"method": "cash", "amount": "540.00"}]})
    prod = Product.objects.get(pk=p)
    assert prod.available == Decimal("0.000") and prod.carrying_value == Decimal("0.00")
    from django.core.management import call_command
    call_command("process_notification_outbox")
    assert Notice.objects.filter(business=owner.business, recipient=owner, category="sales").exists()

    # Expense CSV export requires recent auth and escapes spreadsheet formula injection.
    cat_id = str(Category.objects.filter(business=owner.business, treatment="operating_expense").first().id)
    today = day(owner.business).isoformat()
    assert _post(owner_client, "expenses/", {
        "category_id": cat_id, "amount": "25.00", "incurred": today,
        "description": "=cmd|' /C calc'!A0", "funding": "payable",
    }, uuid4()).status_code == 201
    s = owner_client.session
    s["mfa_verified_at"] -= 601
    s.save()
    assert owner_client.get(f"/api/v1/reports/records/expenses/?start={today}&end={today}&format=csv").status_code == 403
    s = owner_client.session
    s["mfa_verified_at"] = datetime.now(UTC).timestamp()
    s.save()
    csv_res = owner_client.get(f"/api/v1/reports/records/expenses/?start={today}&end={today}&format=csv")
    assert csv_res.status_code == 200
    assert "'=cmd|' /C calc'!A0" in csv_res.content.decode("utf-8")


def test_dst_boundary_business_date():
    owner, _, _, _, _, _ = _setup_shop()
    owner.business.timezone = "America/New_York"
    owner.business.save(update_fields=["timezone"])
    # 2026-11-01 is US fall-back DST day; 05:30 UTC is 01:30 EDT (still Nov 1), 04:30 UTC is 00:30 EDT (Nov 1).
    with patch("django.utils.timezone.now", return_value=datetime(2026, 11, 1, 4, 30, tzinfo=UTC)):
        assert day(owner.business).isoformat() == "2026-11-01"
    with patch("django.utils.timezone.now", return_value=datetime(2026, 11, 1, 3, 59, tzinfo=UTC)):
        assert day(owner.business).isoformat() == "2026-10-31"
    # Both occurrences of 01:30 during the autumn fold belong to the same trading day.
    for hour in (5, 6):
        assert day(owner.business, datetime(2026,11,1,hour,30,tzinfo=UTC)).isoformat() == "2026-11-01"
    # The spring transition jumps from 01:59 to 03:00 local time.
    assert day(owner.business, datetime(2026,3,8,6,59,tzinfo=UTC)).isoformat() == "2026-03-08"
    assert day(owner.business, datetime(2026,3,8,7,0,tzinfo=UTC)).isoformat() == "2026-03-08"
