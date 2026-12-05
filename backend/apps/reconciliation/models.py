from django.db import models
from django.db.models import Q

from apps.ledger.models import PROTECT, Event, TenantRecord, money


class MoneyAccount(Event):
    name = models.CharField(max_length=100)
    method = models.CharField(max_length=20)
    ledger_account = models.OneToOneField("ledger.Account", on_delete=PROTECT)
    opening_balance = money(default=0)
    default = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["business", "name"], name="treasury_account_name"),
            models.UniqueConstraint(fields=["business", "method"], condition=Q(default=True), name="treasury_default_method"),
            models.CheckConstraint(condition=Q(opening_balance__gte=0), name="opening_money_nonnegative"),
        ]


class VerifiedReceipt(Event):
    account = models.ForeignKey(MoneyAccount, on_delete=PROTECT)
    observed_date = models.DateField()
    reference = models.CharField(max_length=100)
    gross = money()
    fee = money(default=0)
    statement_row = models.OneToOneField("StatementRow", on_delete=PROTECT, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["account", "reference"], name="verified_external_ref"),
            models.CheckConstraint(condition=Q(gross__gt=0, fee__gte=0, fee__lt=models.F("gross")), name="receipt_positive_net"),
        ]


class ReceiptMatch(Event):
    receipt = models.ForeignKey(VerifiedReceipt, related_name="matches", on_delete=PROTECT)
    payment = models.ForeignKey("ledger.ReportedPayment", related_name="matches", on_delete=PROTECT)
    amount = money()
    revision = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="positive_receipt_allocation"),
            models.UniqueConstraint(fields=["receipt", "payment", "revision"], name="allocation_pair_revision"),
            models.UniqueConstraint(fields=["business", "id"], name="allocation_tenant_id"),
        ]


class MatchReversal(Event):
    match = models.OneToOneField(ReceiptMatch, related_name="reversal", on_delete=PROTECT)
    reason = models.CharField(max_length=240)


class MoneyTransfer(Event):
    source = models.ForeignKey(MoneyAccount, related_name="+", on_delete=PROTECT)
    destination = models.ForeignKey(MoneyAccount, related_name="+", on_delete=PROTECT)
    amount = money()
    reference = models.CharField(max_length=100)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0) & ~Q(source=models.F("destination")), name="valid_money_transfer"),
            models.UniqueConstraint(fields=["business", "reference"], name="money_transfer_reference"),
        ]


class SettlementTiming(Event):
    payment = models.OneToOneField("ledger.ReportedPayment", related_name="timing", on_delete=PROTECT)
    due_date = models.DateField()
    reason = models.CharField(max_length=240)


class CashCount(Event):
    account = models.ForeignKey(MoneyAccount, on_delete=PROTECT)
    physical = money()
    expected = money()
    reference = models.CharField(max_length=100)


class StatementImport(Event):
    account = models.ForeignKey(MoneyAccount, on_delete=PROTECT)
    content_digest = models.CharField(max_length=64)
    encrypted_csv = models.BinaryField()
    mapping = models.JSONField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["account", "content_digest"], name="csv_digest_once")]


class StatementConfirmation(Event):
    batch = models.OneToOneField(StatementImport, on_delete=PROTECT)


class StatementRow(TenantRecord):
    batch = models.ForeignKey(StatementImport, on_delete=PROTECT, related_name="rows")
    ordinal = models.PositiveIntegerField()
    account = models.ForeignKey(MoneyAccount, on_delete=PROTECT)
    reference = models.CharField(max_length=100)
    observed_date = models.DateField()
    amount = money()
    fee = money(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["batch", "ordinal"], name="statement_row_once"),
            models.UniqueConstraint(fields=["account", "reference"], name="statement_reference_once"),
        ]


class Shift(Event):
    account = models.ForeignKey(MoneyAccount, on_delete=PROTECT)
    opening_cash = money()
    opening_expected = money()
    is_open = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["business", "actor"], condition=Q(is_open=True), name="one_active_cashier_shift"),
            models.UniqueConstraint(fields=["account"], condition=Q(is_open=True), name="one_active_cashbox_shift"),
        ]


class ShiftClose(Event):
    shift = models.OneToOneField(Shift, on_delete=PROTECT)
    expected = money()
    physical = money()


class ShiftSignoff(Event):
    shift = models.OneToOneField(Shift, on_delete=PROTECT)
    note = models.CharField(max_length=240)


class Supplier(Event):
    name = models.CharField(max_length=120)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["business", "name"], name="supplier_name_per_tenant")]


class SupplierInvoice(Event):
    supplier = models.ForeignKey(Supplier, on_delete=PROTECT, related_name="invoices")
    stock_receipt = models.ForeignKey("ledger.StockReceipt", null=True, on_delete=PROTECT)
    expense = models.ForeignKey("expenses.Expense", null=True, on_delete=PROTECT)
    principal = money()
    reference = models.CharField(max_length=100)
    issued_date = models.DateField()
    due_date = models.DateField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["supplier","reference"], name="supplier_invoice_unique"),
            models.CheckConstraint(condition=Q(principal__gt=0, due_date__gte=models.F("issued_date")),
                                   name="supplier_invoice_valid"),
            models.CheckConstraint(condition=Q(stock_receipt__isnull=True, expense__isnull=False)
                                   | Q(stock_receipt__isnull=False, expense__isnull=True), name="supplier_invoice_source"),
        ]


class SupplierPayment(Event):
    invoice = models.ForeignKey(SupplierInvoice, on_delete=PROTECT, related_name="payments")
    account = models.ForeignKey(MoneyAccount, on_delete=PROTECT)
    reference = models.CharField(max_length=100)
    amount = money()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["account","reference"], name="supplier_settlement_reference"),
            models.CheckConstraint(condition=Q(amount__gt=0), name="positive_supplier_settlement"),
        ]


class SupplierReturn(Event):
    invoice = models.ForeignKey(SupplierInvoice, on_delete=PROTECT, related_name="returns")
    adjustment = models.OneToOneField("ledger.StockAdjustment", on_delete=PROTECT)
    credit = money()
    offset = money()
    reference = models.CharField(max_length=100)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["business", "id"], name="supplier_return_tenant_id"),
            models.UniqueConstraint(fields=["invoice", "reference"], name="supplier_return_note_once"),
            models.CheckConstraint(condition=Q(credit__gt=0, offset__gte=0, offset__lte=models.F("credit")), name="supplier_return_values"),
        ]


class SupplierRefund(Event):
    returned = models.ForeignKey(SupplierReturn, on_delete=PROTECT, related_name="refunds")
    account = models.ForeignKey(MoneyAccount, on_delete=PROTECT)
    amount = money()
    reference = models.CharField(max_length=100)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["account", "reference"], name="supplier_refund_ref_once"),
            models.CheckConstraint(condition=Q(amount__gt=0), name="supplier_refund_positive"),
        ]
