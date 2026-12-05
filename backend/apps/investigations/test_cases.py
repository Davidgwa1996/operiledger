import io
import time
from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.utils import timezone
from PIL import Image

from apps.accounts.models import Membership, User
from apps.catalog.services import create_product
from apps.expenses.services import record_expense
from apps.inventory.services import receive
from apps.ledger.models import Sale
from apps.ledger.posting import execute
from apps.ledger.test_posting import company, order, run
from apps.notifications.models import Delivery, Notice
from apps.notifications.services import process_pending
from apps.sales.services import sell

from .models import Evidence

pytestmark = pytest.mark.django_db


def login(member):
    browser = Client()
    browser.force_login(member.user)
    session = browser.session
    session["membership_id"] = member.pk
    session["membership_version"] = member.session_version
    session["mfa_verified_at"] = time.time()
    session.save()
    return browser


def post(browser, path, data, key=None):
    return browser.post("/api/v1/" + path, data, content_type="application/json",
                        headers={"Idempotency-Key": str(key or uuid4())})


def employee(shop):
    return Membership.objects.create(business=shop, user=User.objects.create_user(f"{uuid4()}@staff.test"), status="approved")


def test_purchase_and_operating_expense_documents_follow_parent_permissions():
    owner = company()
    owner.user.totp_confirmed = True
    owner.user.save(update_fields=["totp_confirmed"])
    business = owner.business
    admin, cashier = login(owner), login(employee(business))
    sku = run(owner, create_product, {"sku":"DOC", "name":"Fuel", "price":"180", "unit":"litres"})
    receipt = run(owner, receive, {"product_id":str(sku), "kind":"purchase", "quantity":"10", "purchase_cost":"1500"})
    expense = run(owner, record_expense, {"incurred":timezone.localdate().isoformat(), "funding":"payable",
        "amount":"120", "category_id":str(business.expense_categories.get(name="Rent").pk), "description":"Rental"})
    saved = []
    image = io.BytesIO()
    Image.new("RGB", (10, 10), "blue").save(image, "PNG")
    def attach(field, record_id, key):
        return admin.post("/api/v1/evidence/", {field:str(record_id), "file":SimpleUploadedFile(
            "invoice.png", image.getvalue(), content_type="image/png")}, headers={"Idempotency-Key":key})
    for field, pk, endpoint, collection in (("receipt_id", receipt, "stock-receipts", "receipts"),
                                            ("expense_id", expense, "expenses", "expenses")):
        key = str(uuid4())
        response = attach(field, pk, key)
        assert response.status_code == 201
        assert attach(field, pk, key).json()["id"] == response.json()["id"]
        proof = response.json()["id"]
        saved.append(proof)
        assert admin.get(f"/api/v1/{endpoint}/").json()[collection][0]["evidence_ids"] == [proof]
        assert admin.get(f"/api/v1/evidence/{proof}/").content.startswith(b"\xff\xd8")
        assert cashier.get(f"/api/v1/evidence/{proof}/").status_code == 404
    assert len(set(saved)) == 2


def test_k_historical_investigation_replies_and_private_evidence(monkeypatch):
    owner = company()
    owner.user.totp_confirmed = True
    owner.user.save(update_fields=["totp_confirmed"])
    staff = employee(owner.business)
    outsider = employee(owner.business)
    old = timezone.now() - timedelta(days=2)
    with monkeypatch.context() as clock:
        clock.setattr(timezone, "now", lambda: old)
        product = str(run(owner, create_product, {"sku": "s", "name": "Service", "price": "50",
                      "unit": "sessions", "tracks_stock": False}))
        sale = run(staff, sell, order(product, "100", "5000"))
        run(staff, sell, order(product, "1", "50"))
    admin, assigned, another = login(owner), login(staff), login(outsider)
    data = {"source_type": "sale", "source_id": str(sale), "assignee_id": staff.pk, "question": "Explain the shortfall"}
    case = post(admin, "investigations/", data)
    assert case.status_code == 201, case.content
    path = f"investigations/{case.json()['id']}/"
    assert another.get("/api/v1/" + path).status_code == 404
    assert assigned.get("/api/v1/sales/").json()["sales"] == []
    assert assigned.get("/api/v1/dashboard/").json()["revenue"] == "0.00"
    assert assigned.get("/api/v1/" + path).json()["question"] == data["question"]
    assert post(assigned, path + "messages/", {"text": "See the counted receipt."}).status_code == 201
    assert admin.get("/api/v1/" + path).json()["status"] == "response_received"
    assert post(assigned, path + "status/", {"status": "resolved", "reason": "Checked"}).status_code == 403
    stream = io.BytesIO()
    Image.new("RGB", (16, 16), "white").save(stream, format="PNG")
    def upload(raw, filename="receipt.png"):
        return assigned.post("/api/v1/evidence/", {"investigation_id": case.json()["id"],
            "file": SimpleUploadedFile(filename, raw, content_type="image/png")}, headers={"Idempotency-Key": str(uuid4())})
    assert upload(b"not an image").status_code == 400
    assert upload(b"x" * (2 * 1024 * 1024 + 1)).status_code in (400, 413)
    response = upload(stream.getvalue())
    assert response.status_code == 201, response.content
    evidence_path = f"/api/v1/evidence/{response.json()['id']}/"
    assert another.get(evidence_path).status_code == 404
    allowed = assigned.get(evidence_path)
    assert allowed.status_code == 200 and "no-store" in allowed.headers["Cache-Control"]
    assert allowed.content.startswith(b"\xff\xd8") and bytes(Evidence.objects.get().ciphertext) != allowed.content
    assert post(admin, path + "status/", {"status": "resolved", "reason": "Account reconciled"}).status_code == 201
    assert assigned.get(evidence_path).status_code == 404
    assert Sale.objects.get(id=sale).total == 5000
    assert post(admin, path + "status/", {"status": "reopened", "reason": "Further detail needed"}).status_code == 201
    assert assigned.get("/api/v1/" + path).status_code == 200


def test_y_external_failure_preserves_sale_and_in_app_notice():
    owner = company()
    product = str(run(owner, create_product, {"sku": "svc", "name": "Service", "price": "50",
        "unit": "sessions", "tracks_stock": False}))
    owner.business.notification_preferences = {"email": True}
    owner.business.save(update_fields=["notification_preferences"])
    sale, _ = execute(owner, uuid4(), "sale", order(product, "1", "50"), sell)
    notice = Notice.objects.get(event__target=sale, recipient=owner)
    assert notice.title == "Sale recorded" and notice.read_at is None
    for attempt in range(3):
        Delivery.objects.filter(notice=notice).update(next_attempt=timezone.now() - timedelta(seconds=1))
        process_pending()
        job = Delivery.objects.get(notice=notice)
        assert job.attempts == attempt + 1 and job.error_code == "channel_unavailable"
    assert job.status == "failed"
    assert Notice.objects.filter(pk=notice.pk).exists() and Sale.objects.filter(pk=sale, total=50).exists()
