from django.http import HttpResponse, JsonResponse

from apps.accounts.access import can, require
from apps.ledger.posting import PostingError
from apps.ledger.views import api, mutation, page
from apps.reports.statements import dates

from . import queries, services, shifts, statements
from .models import CashCount, MoneyAccount, MoneyTransfer, ReceiptMatch, Shift, StatementImport


def endpoint(operation, action, permission="reconcile", render=None):
    @api(["POST"])
    def view(request):
        actor = require(request, permission, recent=permission == "reconcile")
        pk, fresh = mutation(request, actor, operation, action)
        result = {"id": str(pk)}
        if render:
            result.update(render(actor.business, pk))
        return JsonResponse(result, status=201 if fresh else 200)
    return view


def preview_result(business, batch_id):
    batch = StatementImport.objects.get(business=business, pk=batch_id)
    return {"rows": statements.inspect_batch(batch), "confirmed": hasattr(batch, "statementconfirmation")}


accounts = endpoint("money_account", services.account_create)
receipts = endpoint("verified_receipt", services.create_receipt)
reverse_match = endpoint("match_reversal", services.reverse_match)
timing = endpoint("settlement_timing", services.defer_settlement)
transfers = endpoint("money_transfer", services.transfer)
counts = endpoint("cash_count", services.count_cash)
statement_preview = endpoint("statement_preview", statements.preview, render=preview_result)
statement_confirmation = endpoint("statement_confirm", statements.confirm)
shift_open = endpoint("shift_open", shifts.open_shift, "shifts")
shift_close = endpoint("shift_close", shifts.close_shift, "shifts")
shift_signoff = endpoint("shift_signoff", shifts.signoff)


@api(["GET", "POST"])
def matches(request):
    member = require(request, "reconcile", recent=request.method == "POST")
    if request.method == "POST":
        pk, fresh = mutation(request, member, "receipt_match", services.allocate)
        return JsonResponse({"id": str(pk)}, status=201 if fresh else 200)
    start, end = dates(request.GET, member.business)
    records = ReceiptMatch.objects.filter(business=member.business, business_date__range=(start, end)).order_by("-created_at", "pk")
    rows, following = page(request, records.values("id", "receipt__reference", "payment_id", "payment__sale_id",
        "payment__repayment_id", "amount", "business_date", "revision", "reversal__business_date", "reversal__reason"))
    return JsonResponse({"matches": rows, "next_offset": following})


@api(["GET"])
def imports(request):
    member = require(request, "reconcile")
    queryset = StatementImport.objects.filter(business=member.business).select_related("statementconfirmation").order_by("-created_at", "pk")
    rows, next_offset = page(request, queryset)
    return JsonResponse({"imports": [{"id":r.id,"account_id":r.account_id,"digest":r.content_digest,"mapping":r.mapping,
        "created_at":r.created_at,"confirmed":hasattr(r,"statementconfirmation")} for r in rows], "next_offset":next_offset})


@api(["GET"])
def original_statement(request, batch_id):
    member = require(request, "exports", recent=True)
    if not can(member, "reconcile"):
        raise PostingError("Reconciliation access is required.", 403)
    batch = services.lookup(StatementImport, member.business, batch_id, "statement")
    response = HttpResponse(statements.original_csv(batch), content_type="text/plain; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="statement-{batch.id}.txt"'
    return response


def shift_row(shift):
    close = getattr(shift, "shiftclose", None)
    signoff = getattr(shift, "shiftsignoff", None)
    row = {"id": shift.id, "actor_id": shift.actor_id, "account_id": shift.account_id,
           "opening_cash": shift.opening_cash, "business_date": shift.business_date,
           "status": "open" if shift.is_open else "signed_off" if signoff else "closed"}
    if close:
        row.update(physical=close.physical, expected=close.expected, variance=close.physical-close.expected)
    return row


@api(["GET"])
def overview(request):
    member = require(request, "shifts")
    business = member.business
    manager = can(member, "reconcile")
    accounts_qs = MoneyAccount.objects.filter(business=business).select_related("ledger_account").order_by("name")
    shifts_qs = Shift.objects.filter(business=business).select_related("shiftclose", "shiftsignoff").order_by("-created_at")
    if not manager:
        return JsonResponse({
            "accounts": list(accounts_qs.filter(method="cash").values("id","name","method")[:100]),
            "shifts": [shift_row(s) for s in shifts_qs.filter(actor=member)[:50]],
        })
    start, end = dates(request.GET, business)
    payments = queries.period_payments(business, start, end)
    receipts_qs = queries.period_receipts(business, start, end)
    payment_page, next_payment_offset = page(request, payments.filter(unmatched__gt=0))
    receipt_page, next_receipt_offset = page(request, receipts_qs)
    pay_rows = []
    for payment in payment_page:
        source = services.origin(payment)
        pay_rows.append({"id": payment.id, "method": payment.effective_method, "reference": payment.effective_reference,
                         "source": "sale" if payment.sale_id else "credit_repayment",
                         "sale_id": payment.sale_id or payment.repayment.obligation.sale_id, "amount": payment.amount,
                         "remaining": payment.unmatched, "business_date": source.business_date, "self_reported": source.actor_id == member.pk})
    rec_rows = []
    for receipt in receipt_page:
        remaining = receipt.gross - receipt.applied
        candidates = [str(p["id"]) for p in pay_rows if p["method"] == receipt.account.method and p["reference"] and
                      p["reference"] == receipt.reference and p["remaining"] == remaining and
                      0 <= (receipt.observed_date - p["business_date"]).days <= 7]
        rec_rows.append({"id": receipt.id, "account_id": receipt.account_id, "reference": receipt.reference, "amount": receipt.gross,
                         "fee": receipt.fee, "remaining": remaining, "observed_date": receipt.observed_date, "suggested_payment_ids": candidates})
    return JsonResponse({
        "accounts": [{"id": a.id, "method": a.method, "name": a.name, "default": a.default,
                      "opening_balance": a.opening_balance, "balance": services.balance(a)} for a in accounts_qs[:100]],
        "payments": pay_rows, "receipts": rec_rows,
        "next_payment_offset": next_payment_offset, "next_receipt_offset": next_receipt_offset,
        "summary": queries.collection_totals(payments, receipts_qs, end),
        "counts": [{"id": c.id, "reference": c.reference, "account_id": c.account_id, "physical": c.physical,
                    "expected": c.expected, "variance": c.physical-c.expected} for c in CashCount.objects.filter(business=business).order_by("-created_at")[:50]],
        "transfers": list(MoneyTransfer.objects.filter(business=business).order_by("-created_at").values("id","source_id","destination_id","amount","reference")[:50]),
        "shifts": [shift_row(s) for s in shifts_qs[:50]],
    })
