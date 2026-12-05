from decimal import localcontext

from django.db.models import F, Q, Sum

from apps.accounts.access import can
from apps.ledger.models import CreditObligation, Movement, Product, QuantityCorrection, SaleItem, StockAdjustment
from apps.ledger.posting import (
    ZERO,
    PostingError,
    cash_round,
    fields,
    identifier,
    label,
    money,
    post,
    retained_revenue,
    validate_stock_capacity,
    value,
)
from apps.reconciliation.models import MoneyAccount, ReceiptMatch
from apps.reconciliation.services import balance, lookup

from .models import Refund, SaleReturn


def authorise(context):
    if not can(context["actor"], "corrections"):
        raise PostingError("Financial corrections permission is required.", 403)


def accept_return(context, payload):
    authorise(context)
    fields(payload, ["sale_id", "product_id", "quantity", "disposition", "reason"])
    item = SaleItem.objects.select_related("sale", "product").filter(
        business=context["business"], sale_id=identifier(payload["sale_id"], "sale"),
        product_id=identifier(payload["product_id"], "product"),
    ).first()
    if not item:
        raise PostingError("Sale line unavailable.", 404)
    if hasattr(item.sale, "void_record"):
        raise PostingError("The sale is already void.", 409)
    obligation = CreditObligation.objects.filter(sale=item.sale).first()
    if obligation and not can(context["actor"], "credit"):
        raise PostingError("Credit management permission is required for this return.", 403)
    product = Product.objects.select_for_update().get(pk=item.product_id, business=context["business"])
    correction = QuantityCorrection.objects.filter(item=item).first()
    net_qty = correction.corrected_quantity if correction else item.quantity
    net_amount = item.total - (correction.revenue_reduction if correction else ZERO)
    net_cost = item.cogs - (correction.cost_restored if correction else ZERO)
    totals = item.returns.aggregate(qty=Sum("quantity"), amount=Sum("amount"), cost=Sum("cost"))
    qty = value(payload["quantity"], "return quantity", product.quantity_precision, 12)
    remaining = net_qty - (totals["qty"] or ZERO) - qty
    if remaining < 0:
        raise PostingError("Return exceeds the remaining sold quantity.", 409)
    with localcontext() as ctx:
        ctx.prec = 64
        amount = net_amount - (totals["amount"] or ZERO) - retained_revenue(item, remaining)
        cost = net_cost - (totals["cost"] or ZERO) - cash_round(net_cost * remaining / net_qty)
    if amount <= 0:
        raise PostingError("Return amount rounds to zero.")
    past = SaleReturn.objects.filter(item__sale=item.sale).aggregate(refunds=Sum(F("amount")-F("credit_offset"), default=ZERO),
                                                                  credited=Sum("credit_offset", default=ZERO))
    offset = ZERO
    if obligation:
        paid = obligation.repayments.aggregate(total=Sum("amount", default=ZERO))["total"]
        offset = min(amount, obligation.principal-paid-past["credited"])
    verified = ReceiptMatch.objects.filter(Q(payment__sale=item.sale) | Q(payment__repayment__obligation__sale=item.sale),
        reversal__isnull=True).aggregate(total=Sum("amount", default=ZERO))["total"]
    if amount-offset > verified-past["refunds"]:
        raise PostingError("Return exceeds the independently verified collection available for refund.", 409)
    state = payload["disposition"]
    if state not in (("sellable", "damaged") if product.tracks_stock else ("service",)):
        raise PostingError("Record an inspected item condition, or select service for a service reversal.")
    reason = label(payload["reason"], "reason", 240)
    movement = None
    if state == "sellable":
        product.available += qty
        product.carrying_value = cash_round(product.carrying_value + cost)
        validate_stock_capacity(product)
        product.save(update_fields=["available", "carrying_value"])
        movement = StockAdjustment.objects.create(**context, product=product, kind="customer_return",
            reason=reason, quantity_delta=qty, value_delta=cost)
        Movement.objects.create(**context, product=product, adjustment=movement, quantity_delta=qty, value_delta=cost, reason="customer_return")
    row = SaleReturn.objects.create(**context, item=item, quantity=qty, amount=amount, credit_offset=offset, cost=cost, reason=reason,
                                   disposition=state, restock=movement)
    entries = [("revenue", amount), ("receivable", -offset), ("refund_payable", offset-amount)]
    if cost:
        entries += [("inventory" if state == "sellable" else "stock_loss", cost), ("cogs", -cost)]
    post(context, "sale_return", row.id, entries)
    return row.id


def issue_refund(context, payload):
    authorise(context)
    if not can(context["actor"], "reconcile"):
        raise PostingError("Money account authority is required for a refund payment.", 403)
    fields(payload, ["return_id", "account_id", "amount", "reference"])
    returned = lookup(SaleReturn, context["business"], payload["return_id"], "return")
    account = lookup(MoneyAccount, context["business"], payload["account_id"], "account")
    amount = money(payload["amount"], "refund")
    reference = label(payload["reference"], "refund reference", 100)
    paid = returned.refunds.aggregate(v=Sum("amount"))["v"] or ZERO
    if amount > returned.amount - returned.credit_offset - paid or amount > balance(account):
        raise PostingError("Refund exceeds the outstanding liability or available verified funds.", 409)
    if Refund.objects.filter(business=context["business"], account=account, reference=reference).exists():
        raise PostingError("Refund reference already used.", 409)
    row = Refund.objects.create(**context, returned=returned, account=account, amount=amount, reference=reference)
    post(context, "refund", row.id, [("refund_payable", amount), (account.ledger_account, -amount)])
    return row.id
