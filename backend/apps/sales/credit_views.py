from django.http import JsonResponse

from apps.accounts.access import can, require
from apps.ledger.models import CreditCustomer, CreditRepayment
from apps.ledger.posting import day
from apps.ledger.views import api, mutation, page
from apps.reports.management import obligations as outstanding_obligations

from .credit import create_customer, repay


@api(["GET", "POST"])
def customers(request):
    creating = request.method == "POST"
    member = require(request, permission="credit" if creating else "sales", recent=creating)
    qs = CreditCustomer.objects.filter(business=member.business)
    if creating:
        pk, new = mutation(request, member, "credit_customer", create_customer)
        row = qs.get(pk=pk)
        return JsonResponse({"id": str(row.id), "name": row.name, "credit_limit": str(row.credit_limit),
                             "terms_days": row.terms_days}, status=201 if new else 200)
    if search := request.GET.get("q"):
        qs = qs.filter(name__icontains=search[:120])
    rows, next_offset = page(request, qs.order_by("name", "id"))
    data = []
    for row in rows:
        entry = {"id": str(row.id), "name": row.name}
        if can(member, "credit"):
            entry.update(credit_limit=str(row.credit_limit), terms_days=row.terms_days)
        data.append(entry)
    return JsonResponse({"customers": data, "next_offset": next_offset})


@api(["GET"])
def obligations(request):
    member = require(request, permission="credit")
    today = day(member.business)
    debts = outstanding_obligations(member.business, today, suppliers=False).select_related("customer")
    rows, next_offset = page(request, debts.order_by("due_date", "id"))
    data = []
    for row in rows:
        remaining = row.outstanding
        days = max(0, (today - row.due_date).days) if remaining else 0
        data.append({"id": str(row.id), "sale_id": str(row.sale_id), "customer_id": str(row.customer_id),
                     "customer": row.customer.name, "principal": str(row.principal), "outstanding": str(remaining),
                     "due_date": row.due_date, "days_overdue": days})
    return JsonResponse({"obligations": data, "next_offset": next_offset})


@api(["POST"])
def repayments(request):
    member = require(request, permission="credit")
    pk, new = mutation(request, member, "credit_repayment", repay)
    row = CreditRepayment.objects.select_related("payment").get(business=member.business, id=pk)
    return JsonResponse({"id": str(row.id), "obligation_id": str(row.obligation_id), "amount": str(row.amount),
                         "payment_id": str(row.payment.id), "status": "reported"}, status=201 if new else 200)
