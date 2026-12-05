from django.db.models import Sum

from apps.expenses.models import Expense
from apps.ledger.models import StockReceipt
from apps.ledger.posting import ZERO, PostingError, fields, label, money, post

from .models import MoneyAccount, Supplier, SupplierInvoice, SupplierPayment
from .services import balance, date_value, lookup


def create_supplier(context, data):
    fields(data, ["name"])
    name = label(data["name"], "supplier name", 120)
    if Supplier.objects.filter(business=context["business"], name__iexact=name).exists():
        raise PostingError("Supplier already exists.", 409)
    return Supplier.objects.create(**context, name=name).pk


def create_invoice(context, data):
    fields(data, ["supplier_id", "reference", "due_date"], ["receipt_id", "expense_id", "amount", "issued_date"])
    business = context["business"]
    supplier = lookup(Supplier, business, data["supplier_id"], "supplier")
    if ("receipt_id" in data) == ("expense_id" in data):
        raise PostingError("Link the invoice to a single existing payable expense or purchase.")
    if "receipt_id" in data:
        receipt = lookup(StockReceipt, business, data["receipt_id"], "receipt")
        if receipt.kind != "purchase":
            raise PostingError("Only purchases establish supplier obligations.")
        source = {"stock_receipt": receipt}
        source_value = receipt.purchase_cost + receipt.landed_cost
    else:
        expense = lookup(Expense, business, data["expense_id"], "expense")
        if expense.funding != "payable" or getattr(getattr(expense,"existing_link",None),"employee_liability",False):
            raise PostingError("Select a payable expense.")
        source = {"expense": expense}
        source_value = expense.amount
    existing = SupplierInvoice.objects.filter(business=business, **source).aggregate(v=Sum("principal"))["v"] or ZERO
    principal = money(data["amount"], "invoice amount") if "amount" in data else source_value - existing
    if not ZERO < principal <= source_value - existing:
        raise PostingError("Supplier invoices cannot exceed the existing payable.", 409)
    reference = label(data["reference"], "invoice reference", 100)
    issued = date_value(data.get("issued_date", context["business_date"].isoformat()))
    due = date_value(data["due_date"])
    if due < issued or issued > context["business_date"]:
        raise PostingError("Check invoice and due dates.")
    if SupplierInvoice.objects.filter(supplier=supplier, reference=reference).exists():
        raise PostingError("Supplier invoice reference already used.", 409)
    return SupplierInvoice.objects.create(**context, **source, supplier=supplier, principal=principal, reference=reference,
                                          issued_date=issued, due_date=due).pk


def pay_supplier(context, data):
    fields(data, ["invoice_id","account_id","amount","reference"])
    invoice = lookup(SupplierInvoice,context["business"],data["invoice_id"],"invoice")
    account = lookup(MoneyAccount,context["business"],data["account_id"],"account")
    amount = money(data["amount"],"payment amount")
    settled = invoice.payments.aggregate(v=Sum("amount"))["v"] or ZERO
    settled += invoice.returns.aggregate(v=Sum("offset", default=ZERO))["v"]
    if amount > invoice.principal - settled or amount > balance(account):
        raise PostingError("Payment exceeds the obligation or verified account balance.", 409)
    reference = label(data["reference"],"payment reference",100)
    if SupplierPayment.objects.filter(account=account,reference=reference).exists():
        raise PostingError("Payment reference already used for this account.",409)
    payment = SupplierPayment.objects.create(**context,invoice=invoice,account=account,amount=amount,reference=reference)
    post(context,"supplier_payment",payment.pk,[("payable",amount),(account.ledger_account,-amount)])
    return payment.pk
