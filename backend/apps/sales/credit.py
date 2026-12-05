from datetime import timedelta

from django.db.models import Sum

from apps.accounts.access import can
from apps.ledger.models import CreditCustomer, CreditObligation, CreditRepayment
from apps.ledger.posting import ZERO, PostingError, fields, identifier, label, money, post
from apps.returns.models import SaleReturn


def create_customer(context, payload):
    fields(payload, ["name", "credit_limit", "terms_days"])
    if not can(context["actor"], "credit"):
        raise PostingError("Credit approval permission is required.", 403)
    terms = payload["terms_days"]
    if type(terms) is not int or not 0 <= terms <= 365:
        raise PostingError("Credit terms must be 0–365 whole days.")
    return CreditCustomer.objects.create(
        **context, name=label(payload["name"], "customer name", 120),
        credit_limit=money(payload["credit_limit"], "credit limit"), terms_days=terms,
    ).id


def authorise_credit(context, customer_id, principal):
    if principal == 0 and customer_id is None:
        return None
    if principal <= 0:
        raise PostingError("Report the exact amount received. Specify a credit customer only for outstanding debt.")
    if not customer_id:
        raise PostingError("Short payments require an approved credit customer.")
    customer = CreditCustomer.objects.select_for_update().filter(
        business=context["business"], id=identifier(customer_id, "customer"),
    ).first()
    if customer is None:
        raise PostingError("Approved credit terms unavailable.", 404)
    issued = customer.obligations.aggregate(total=Sum("principal"))["total"] or ZERO
    paid = CreditRepayment.objects.filter(obligation__customer=customer).aggregate(total=Sum("amount"))["total"] or ZERO
    credits = SaleReturn.objects.filter(item__sale__credit__customer=customer).aggregate(total=Sum("credit_offset", default=ZERO))["total"]
    if principal + issued - paid - credits > customer.credit_limit:
        raise PostingError("Sale exceeds the approved customer credit limit.", 409)
    return customer


def record_credit(context, sale, customer, principal):
    CreditObligation.objects.create(**context, sale=sale, customer=customer, principal=principal,
                                    due_date=context["business_date"] + timedelta(days=customer.terms_days))


def repay(context, payload):
    from .services import prepare_payments

    fields(payload, ["obligation_id", "amount", "method"], ["reference"])
    if not can(context["actor"], "credit"):
        raise PostingError("Credit management permission is required.", 403)
    obligation = CreditObligation.objects.select_for_update().filter(
        business=context["business"], id=identifier(payload["obligation_id"], "credit obligation"),
    ).first()
    if obligation is None:
        raise PostingError("Credit obligation unavailable.", 404)
    payment, = prepare_payments(context["business"], [
        {key: val for key, val in payload.items() if key != "obligation_id"},
    ])
    paid = obligation.repayments.aggregate(total=Sum("amount"))["total"] or ZERO
    credits = SaleReturn.objects.filter(item__sale_id=obligation.sale_id).aggregate(total=Sum("credit_offset", default=ZERO))["total"]
    if payment.amount > obligation.principal - paid - credits:
        raise PostingError("Repayment exceeds the outstanding obligation.", 409)
    repayment = CreditRepayment.objects.create(**context, obligation=obligation, amount=payment.amount)
    payment.repayment = repayment
    payment.save(force_insert=True)
    post(context, "credit_repayment", repayment.id, [("clearing", payment.amount), ("receivable", -payment.amount)])
    return repayment.id
