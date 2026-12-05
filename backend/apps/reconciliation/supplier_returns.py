from django.db.models import Sum

from apps.accounts.access import can
from apps.ledger.models import Movement, Product, StockAdjustment
from apps.ledger.posting import ZERO, PostingError, cost_of_sale, fields, label, money, post, value

from .models import MoneyAccount, SupplierInvoice, SupplierRefund, SupplierReturn
from .services import lookup


def return_stock(context, data):
    fields(data, ["invoice_id", "quantity", "credit", "reference", "reason"])
    if not all(can(context["actor"], permission) for permission in ("inventory", "reconcile")):
        raise PostingError("Inventory and reconciliation permissions are required.", 403)
    invoice = lookup(SupplierInvoice, context["business"], data["invoice_id"], "supplier invoice")
    receipt = invoice.stock_receipt
    if not receipt:
        raise PostingError("Choose a supplier invoice linked to purchased stock.")
    reference = label(data["reference"], "supplier credit note", 100)
    if invoice.returns.filter(reference=reference).exists():
        raise PostingError("This credit note was already recorded on the invoice.", 409)
    product = Product.objects.select_for_update().get(business=context["business"], pk=receipt.product_id)
    quantity = value(data["quantity"], "returned base quantity", product.quantity_precision, 12)
    credit = money(data["credit"], "supplier credit")
    earlier = SupplierReturn.objects.filter(invoice__stock_receipt=receipt)
    units = -(earlier.aggregate(n=Sum("adjustment__quantity_delta", default=ZERO))["n"])
    if quantity > receipt.quantity-units or quantity > product.available:
        raise PostingError("Return exceeds the received or available quantity.", 409)
    credits = invoice.returns.aggregate(credited=Sum("credit", default=ZERO), offset=Sum("offset", default=ZERO))
    if credit > invoice.principal-credits["credited"]:
        raise PostingError("Credit notes exceed the invoice amount.", 409)
    paid = invoice.payments.aggregate(n=Sum("amount", default=ZERO))["n"]
    offset = min(credit, invoice.principal-paid-credits["offset"])
    cost = cost_of_sale(product, quantity)
    product.available -= quantity
    product.carrying_value -= cost
    product.save(update_fields=["available", "carrying_value"])
    adjustment = StockAdjustment.objects.create(**context, product=product, kind="supplier_return",
        reason=label(data["reason"], "return reason", 240), quantity_delta=-quantity, value_delta=-cost)
    Movement.objects.create(**context, product=product, adjustment=adjustment, quantity_delta=-quantity, value_delta=-cost, reason="supplier_return")
    returned = SupplierReturn.objects.create(**context, invoice=invoice, adjustment=adjustment, reference=reference, credit=credit, offset=offset)
    post(context, "supplier_return", returned.pk, [("inventory",-cost), ("payable",offset),
         ("supplier_receivable",credit-offset), ("purchase_return_variance",cost-credit)])
    return returned.pk


def receive_refund(context, data):
    fields(data, ["return_id", "account_id", "amount", "reference"])
    if not can(context["actor"], "reconcile"):
        raise PostingError("Reconciliation permission is required.", 403)
    returned = lookup(SupplierReturn, context["business"], data["return_id"], "supplier return")
    account = lookup(MoneyAccount, context["business"], data["account_id"], "money account")
    amount = money(data["amount"], "received refund")
    reference = label(data["reference"], "observed refund reference", 100)
    paid = returned.refunds.aggregate(n=Sum("amount", default=ZERO))["n"]
    if amount > returned.credit-returned.offset-paid:
        raise PostingError("Refund exceeds the outstanding supplier credit.", 409)
    if SupplierRefund.objects.filter(account=account, reference=reference).exists():
        raise PostingError("This refund reference was already recorded.", 409)
    row = SupplierRefund.objects.create(**context, returned=returned, account=account, reference=reference, amount=amount)
    post(context, "supplier_refund", row.pk, [(account.ledger_account, amount), ("supplier_receivable", -amount)])
    return row.pk
