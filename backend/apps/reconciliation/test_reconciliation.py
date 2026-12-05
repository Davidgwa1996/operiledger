from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

import pytest
from django.db import IntegrityError, transaction
from django.test import Client
from django.utils import timezone

from apps.accounts.models import Membership, User
from apps.business.models import Business
from apps.catalog.services import create_product
from apps.expenses import services as expenses
from apps.ledger.models import CreditObligation, Journal, JournalLine, ReportedPayment, Sale
from apps.ledger.posting import PostingError, day, event_fields
from apps.ledger.test_posting import run
from apps.sales.credit import create_customer, repay
from apps.sales.services import sell

from . import services, shifts, statements
from .models import CashCount, MoneyAccount, ReceiptMatch, ShiftClose, StatementImport, StatementRow, VerifiedReceipt


@pytest.fixture
def people(db):
    owner = User.objects.create_user("owner@treasury.test", uuid4().hex, totp_confirmed=True)
    shop = Business.objects.create(owner=owner, name="Synthetic till")
    boss = Membership.objects.create(business=shop, user=owner, role="owner", status="approved")
    clerk = Membership.objects.create(business=shop, user=User.objects.create_user("clerk@treasury.test"), status="approved")
    return boss, clerk


def account(owner, name="Main till", method="cash", amount="0"):
    return MoneyAccount.objects.get(pk=run(owner, services.account_create, {"name": name, "method": method, "opening_balance": amount}))


def sale(owner, employee, amount, method="cash", reference=""):
    product = run(owner, create_product, {"sku": uuid4().hex, "name": "Service", "tracks_stock": False, "price": amount, "unit": "hours"})
    sale_id = run(employee, sell, {"items":[{"product_id":str(product),"quantity":"1","price_version":1}],
                                  "payments":[{"method":method,"amount":amount,"reference":reference}]})
    return Sale.objects.get(pk=sale_id).payments.get()


def client_for(member):
    client = Client()
    client.force_login(member.user)
    active = client.session
    active.update({"membership_id":member.id,"membership_version":member.session_version,"mfa_verified_at":1})
    active.save()
    return client


def observe(boss, account, amount, reference):
    return run(boss, services.create_receipt, {"account_id":str(account.pk),"amount":amount,
        "reference":reference,"observed_date":day(boss.business).isoformat()})


def test_g_short_collection_and_double_verification(people):
    boss, clerk = people
    cash = account(boss)
    payment = sale(boss, clerk, "180000")
    receipt = observe(boss, cash, "178000", "COUNT-17")
    match = {"receipt_id":str(receipt),"payment_id":str(payment.pk),"amount":"178000"}
    run(boss, services.allocate, match)
    with pytest.raises(PostingError):
        run(boss, services.allocate, match)
    assert ReceiptMatch.objects.count() == 1
    result = client_for(boss).get("/api/v1/reconciliation/")
    assert result.status_code == 200
    summary = result.json()["summary"]
    assert (summary["expected"], summary["verified"], summary["variance"]) == ("180000.00","178000.00","-2000.00")
    assert services.balance(cash) == 178000
    employee_view = client_for(clerk).get("/api/v1/reconciliation/").json()
    assert "summary" not in employee_view and "balance" not in employee_view["accounts"][0]
    own_report = sale(boss,boss,"500")
    own_receipt = observe(boss,cash,"500","OWN")
    with pytest.raises(PostingError,match="separate authorised"):
        run(boss,services.allocate,{"receipt_id":str(own_receipt),"payment_id":str(own_report.id),"amount":"500"})


def test_allocation_correction_preserves_prior_period_and_independent_receipt(people):
    from .models import MatchReversal
    from .queries import period_payments, period_receipts
    boss, clerk = people
    cash = account(boss)
    yesterday = timezone.now() - timedelta(days=1)
    with patch("django.utils.timezone.now", return_value=yesterday):
        original_day = day(boss.business)
        payment = sale(boss, clerk, "100")
        receipt = observe(boss, cash, "90", "Observed cash")
        pair = {"payment_id": str(payment.id), "receipt_id": str(receipt)}
        original = run(boss, services.allocate, {**pair, "amount":"80"})
    payload = {"match_id": str(original), "reason": "Count assigned to the wrong amount"}
    with pytest.raises(PostingError, match="permissions"):
        run(clerk, services.reverse_match, payload)
    key = uuid4()
    reverse = run(boss, services.reverse_match, payload, key)
    assert run(boss, services.reverse_match, payload, key) == reverse
    with pytest.raises(PostingError, match="already reversed"):
        run(boss, services.reverse_match, payload)
    assert services.matched(payment) == 0
    assert period_receipts(boss.business, original_day, original_day).get().applied == 80
    assert period_payments(boss.business, original_day, original_day).get().verified_amount == 80
    later = run(boss, services.allocate, {**pair, "amount": "90"})
    assert ReceiptMatch.objects.get(pk=later).revision == 2
    assert services.balance(cash) == 90 and services.expected_cash(cash) == 100
    final_day = day(boss.business)
    assert period_payments(boss.business, original_day, final_day).get().verified_amount == 90
    assert period_receipts(boss.business, original_day, final_day).get().applied == 90
    results = client_for(boss).get("/api/v1/reconciliation/matches/", {"start":original_day,"end":final_day}).json()["matches"]
    assert [row["revision"] for row in results] == [2, 1]
    assert results[1]["reversal__reason"] == payload["reason"]
    assert client_for(clerk).get("/api/v1/reconciliation/matches/").status_code == 403
    with pytest.raises(IntegrityError), transaction.atomic():
        MatchReversal.objects.filter(pk=reverse).update(reason="replace")
    assert JournalLine.objects.get(journal__source="match_reversal",account__code="clearing").debit == 80


def test_i_transfer_between_named_accounts_preserves_profit(people):
    boss, _ = people
    cash = account(boss, amount="10000")
    bank = account(boss, "Primary bank", "bank")
    other = account(boss, "Reserve bank", "bank")
    data = {"source_id":str(cash.pk),"destination_id":str(bank.pk),"amount":"10000","reference":"bank deposit"}
    key = uuid4()
    assert run(boss,services.transfer,data,key) == run(boss,services.transfer,data,key)
    assert (services.balance(cash),services.balance(bank)) == (0,10000)
    run(boss,services.transfer,{"source_id":str(bank.pk),"destination_id":str(other.pk),"amount":"2500","reference":"reserve"})
    assert (services.balance(bank),services.balance(other)) == (7500,2500)
    assert not JournalLine.objects.filter(account__code__in=["operating_expense","revenue"]).exists()


def test_j_cash_count_shift_and_independent_signoff(people):
    boss,clerk=people
    cash=account(boss,amount="10000")
    opening={"account_id":str(cash.pk),"opening_cash":"10000"}
    shift=run(clerk,shifts.open_shift,opening)
    with pytest.raises(PostingError,match="active shift"):
        run(clerk,shifts.open_shift,opening)
    sale(boss,clerk,"60000")
    category=run(boss,expenses.category,{"name":"Synthetic till cleaning","treatment":"operating_expense","behaviour":"variable"})
    run(boss,expenses.record_expense,{"category_id":str(category),"description":"Cleaning","amount":"5000",
        "funding":"cash","incurred":day(boss.business).isoformat()})
    count=CashCount.objects.get(pk=run(boss,services.count_cash,{"account_id":str(cash.pk),"physical_amount":"63000","reference":"count"}))
    assert count.expected == 65000 and count.physical-count.expected == -2000
    close=ShiftClose.objects.get(pk=run(clerk,shifts.close_shift,{"shift_id":str(shift),"physical_cash":"63000"}))
    assert close.expected == 65000 and close.physical-close.expected == -2000
    with pytest.raises(PostingError):
        run(clerk,shifts.signoff,{"shift_id":str(shift),"note":"self"})
    run(boss,shifts.signoff,{"shift_id":str(shift),"note":"Difference recorded for follow-up"})


def test_v_duplicate_statements_and_ambiguous_reference(people):
    boss,clerk=people
    bank=account(boss,"Bank","bank")
    for _ in range(2):
        sale(boss,clerk,"500",method="bank",reference="ABC")
    today=day(boss.business).isoformat()
    data={"account_id":str(bank.pk),"mapping":{"date":"Date","reference":"Ref","amount":"Gross"},
          "csv":f"Date,Ref,Gross\n{today},ABC,500\n{today},ABC,500\n"}
    batch=StatementImport.objects.get(pk=run(boss,statements.preview,data))
    assert run(boss,statements.preview,data) == batch.pk
    assert [r["status"] for r in statements.inspect_batch(batch)] == ["new","duplicate"]
    assert not VerifiedReceipt.objects.exists()
    run(boss,statements.confirm,{"import_id":str(batch.pk)})
    run(boss,statements.confirm,{"import_id":str(batch.pk)})
    assert StatementRow.objects.count()==1 and VerifiedReceipt.objects.count()==1
    record=client_for(boss).get("/api/v1/reconciliation/").json()["receipts"][0]
    assert len(record["suggested_payment_ids"])==2 and not ReceiptMatch.objects.exists()
    with pytest.raises(PostingError):
        run(boss,statements.preview,{**data,"mapping":{"date":"missing"}})
    changed=StatementImport.objects.get(pk=run(boss,statements.preview,{**data,"csv":f"Date,Ref,Gross\n{today},ABC,600\n"}))
    with pytest.raises(PostingError,match="conflicts"):
        run(boss,statements.confirm,{"import_id":str(changed.pk)})
    assert Journal.objects.filter(source="verified_receipt").count()==1


def test_previous_day_credit_repayment_is_independently_matched_once(people):
    boss, clerk = people
    clerk.role = "manager"
    clerk.permissions = ["credit"]
    clerk.save(update_fields=["role","permissions"])
    cash = account(boss)
    product = run(boss,create_product,{"name":"Synthetic service","sku":"CONSULT","unit":"hours","price":"1000","tracks_stock":False})
    customer = run(boss,create_customer,{"name":"Synthetic customer","credit_limit":"1500","terms_days":10})
    yesterday = timezone.now() - timedelta(days=1)
    with patch("apps.ledger.posting.timezone.now", return_value=yesterday):
        run(boss,sell,{"items":[{"product_id":str(product),"quantity":"1","price_version":1}],"payments":[],"customer_id":str(customer)})
    obligation = CreditObligation.objects.get()
    from apps.notifications.models import Notice
    from apps.notifications.reminders import due_reminders
    assert due_reminders(boss.business)["overdue"] == 0
    with patch("django.utils.timezone.now", return_value=timezone.now()+timedelta(days=12)):
        assert due_reminders(boss.business)["overdue"] == 1
        assert Notice.objects.get(event__action="overdue_customer").recipient == boss
    run(clerk,repay,{"obligation_id":str(obligation.id),"method":"cash","amount":"400"})
    payment=ReportedPayment.objects.get()
    receipt=observe(boss,cash,"400","PRIOR-DAY-DEBT")
    run(boss,services.allocate,{"receipt_id":str(receipt),"payment_id":str(payment.pk),"amount":"400"})
    summary=client_for(boss).get("/api/v1/reconciliation/").json()["summary"]
    assert summary["earlier_credit_repayments"] == summary["expected"] == summary["verified"] == "400.00"
    assert summary["variance"] == "0.00"
    assert Journal.objects.filter(source="sale").count()==1
    assert services.balance(cash) == 400


def test_documented_settlement_window_excludes_valid_outstanding_payment(people):
    boss,clerk=people
    payment=sale(boss,clerk,"400",method="card",reference="CARD-PENDING")
    run(boss,services.defer_settlement,{"payment_id":str(payment.pk),"due_date":(day(boss.business)+timedelta(days=2)).isoformat(),
                                       "reason":"Acquirer pays two business days after sale"})
    summary=client_for(boss).get("/api/v1/reconciliation/").json()["summary"]
    assert summary["reported"] == summary["deferred"] == "400.00"
    assert summary["expected"] == summary["variance"] == "0.00"


def test_cross_tenant_receipt_and_stale_or_employee_authorization(people):
    boss, clerk = people
    cash = account(boss)
    second_user = User.objects.create_user("owner@separate.test")
    other_business = Business.objects.create(name="Other synthetic business",owner=second_user)
    other = Membership.objects.create(user=second_user,business=other_business,role="owner",status="approved")
    data = {"account_id":str(cash.pk), "reference":"X", "amount":"100", "observed_date":day(boss.business).isoformat()}
    with pytest.raises(PostingError, match="unavailable"):
        run(other, services.create_receipt, data)
    with pytest.raises(IntegrityError), transaction.atomic():
        VerifiedReceipt.objects.create(**event_fields(other),account=cash,reference="X",gross=100,observed_date=day(boss.business))
    for member in (boss,clerk):
        response=client_for(member).post("/api/v1/reconciliation/receipts/",data=data,content_type="application/json",
                                         headers={"Idempotency-Key":str(uuid4())})
        assert response.status_code == 403
    assert not VerifiedReceipt.objects.exists()


def test_closed_observation_date_rejects_backdated_receipt_and_statement(people):
    from apps.reports.controls import close_period
    boss, _ = people
    cash = account(boss)
    previous = (day(boss.business)-timedelta(days=1)).isoformat()
    run(boss,close_period,{"start":previous,"end":previous,"reason":"Supervisor reviewed the day"})
    with pytest.raises(PostingError,match="closed"):
        run(boss,services.create_receipt,{"account_id":str(cash.pk),"amount":"40","reference":"late","observed_date":previous})
    data={"account_id":str(cash.pk),"mapping":{"date":"date","reference":"ref","amount":"amount"},
          "csv":f"date,ref,amount\n{previous},late,40\n"}
    preview=run(boss,statements.preview,data)
    with pytest.raises(PostingError,match="closed"):
        run(boss,statements.confirm,{"import_id":str(preview)})
    assert not VerifiedReceipt.objects.exists() and not StatementRow.objects.exists()


def test_close_review_detects_uncorroborated_employee_payment(people):
    from apps.reports.controls import close_period, close_warnings
    boss, clerk = people
    sale(boss,clerk,"70")
    date=day(boss.business)
    assert close_warnings(boss.business,date,date)["unverified_payments"] == 1
    with pytest.raises(PostingError,match="override"):
        run(boss,close_period,{"start":date.isoformat(),"end":date.isoformat(),"reason":"Review"})
