"""Relational posting records. PostgreSQL guards are installed by the ledger migration."""
import uuid

from django.db import models
from django.db.models import Q
from django.utils import timezone

PROTECT = models.PROTECT


def money(**kwargs):
    return models.DecimalField(max_digits=20, decimal_places=2, **kwargs)


def quantity(**kwargs):
    return models.DecimalField(max_digits=18, decimal_places=6, **kwargs)


class TenantRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    business = models.ForeignKey("business.Business", on_delete=PROTECT)

    class Meta:
        abstract = True


class Event(TenantRecord):
    actor = models.ForeignKey("accounts.Membership", on_delete=PROTECT)
    created_at = models.DateTimeField(default=timezone.now)
    business_date = models.DateField()

    class Meta:
        abstract = True


class Account(TenantRecord):
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=100)
    category = models.CharField(max_length=20)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["business", "code"], name="account_business_code")]


class Journal(Event):
    source = models.CharField(max_length=32)
    source_id = models.UUIDField()
    reversal_of = models.OneToOneField("self", null=True, blank=True, on_delete=PROTECT)
    sealed = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["business", "source", "source_id"], name="journal_source_once")]
        indexes = [models.Index(fields=["business", "business_date"])]


class JournalLine(TenantRecord):
    journal = models.ForeignKey(Journal, related_name="lines", on_delete=PROTECT)
    account = models.ForeignKey(Account, on_delete=PROTECT)
    debit = money(default=0)
    credit = money(default=0)

    class Meta:
        constraints = [models.CheckConstraint(
            condition=Q(debit__gt=0, credit=0) | Q(credit__gt=0, debit=0),
            name="journal_line_one_positive_side",
        )]


class Unit(TenantRecord):
    name = models.CharField(max_length=40)
    symbol = models.CharField(max_length=24)
    dimension = models.CharField(max_length=32)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["business", "name"], name="unit_business_name"),
            models.UniqueConstraint(fields=["business", "symbol"], name="unit_business_symbol"),
        ]


class UnitConversion(TenantRecord):
    source = models.ForeignKey(Unit, on_delete=PROTECT, related_name="conversions_from")
    destination = models.ForeignKey(Unit, on_delete=PROTECT, related_name="conversions_to")
    factor = models.DecimalField(max_digits=24, decimal_places=12)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(factor__gt=0) & ~Q(source=models.F("destination")), name="valid_unit_conversion"),
            models.UniqueConstraint(fields=["source", "destination"], name="one_unit_conversion"),
        ]


class Product(TenantRecord):
    sku = models.CharField(max_length=64)
    name = models.CharField(max_length=120)
    unit = models.CharField(max_length=40)
    unit_definition = models.ForeignKey(Unit, null=True, on_delete=PROTECT)
    barcode = models.CharField(max_length=64, blank=True)
    reorder_threshold = quantity(null=True, blank=True)
    tank_capacity = quantity(null=True, blank=True)
    quantity_precision = models.PositiveSmallIntegerField(default=3)
    tracks_stock = models.BooleanField(default=True)
    active = models.BooleanField(default=True)
    price = models.DecimalField(max_digits=18, decimal_places=4)
    price_version = models.PositiveIntegerField(default=1)
    available = quantity(default=0)
    carrying_value = money(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["business", "sku"], name="sku_per_business"),
            models.UniqueConstraint(fields=["business", "barcode"], condition=~Q(barcode=""), name="barcode_per_business"),
            models.CheckConstraint(condition=Q(reorder_threshold__isnull=True) | Q(reorder_threshold__gte=0), name="valid_reorder_threshold"),
            models.CheckConstraint(condition=Q(tank_capacity__isnull=True) | Q(tracks_stock=True, tank_capacity__gt=0, tank_capacity__gte=models.F("available")), name="valid_tank_capacity"),
            models.CheckConstraint(condition=Q(quantity_precision__lte=6, price__gt=0, available__gte=0, carrying_value__gte=0), name="valid_product_balance"),
            models.CheckConstraint(condition=Q(available__gt=0) | Q(carrying_value=0), name="no_empty_stock_value"),
            models.CheckConstraint(condition=Q(tracks_stock=True) | Q(available=0, carrying_value=0), name="no_service_inventory"),
        ]


class PriceChange(Event):
    product = models.ForeignKey(Product, on_delete=PROTECT)
    price = models.DecimalField(max_digits=18, decimal_places=4)
    version = models.PositiveIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["product", "version"], name="price_version_once")]


class PurchaseBatch(Event):
    reference = models.CharField(max_length=100)
    shared_cost = money(default=0)
    allocation_method = models.CharField(max_length=24, default="purchase_value")


class StockReceipt(Event):
    product = models.ForeignKey(Product, on_delete=PROTECT)
    kind = models.CharField(max_length=16)
    quantity = quantity()
    purchase_cost = money()
    purchase_discount = money(default=0)
    landed_cost = money(default=0)
    reference = models.CharField(max_length=100, blank=True)
    batch = models.ForeignKey(PurchaseBatch, null=True, on_delete=PROTECT, related_name="receipts")
    purchase_date = models.DateField(null=True)
    note = models.CharField(max_length=240, blank=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(quantity__gt=0, purchase_cost__gt=0, landed_cost__gte=0), name="receipt_positive_values"),
                       models.CheckConstraint(condition=Q(purchase_discount__gte=0), name="receipt_discount_nonnegative")]


class Sale(Event):
    currency = models.CharField(max_length=3)
    total = money()
    cogs = money()
    note = models.CharField(max_length=240, blank=True)

    class Meta:
        indexes = [models.Index(fields=["business", "actor", "business_date"]), models.Index(fields=["business", "business_date"])]
        constraints = [models.CheckConstraint(condition=Q(total__gt=0, cogs__gte=0), name="sale_positive_values")]


class SaleItem(TenantRecord):
    sale = models.ForeignKey(Sale, related_name="items", on_delete=PROTECT)
    product = models.ForeignKey(Product, on_delete=PROTECT)
    name = models.CharField(max_length=120)
    unit = models.CharField(max_length=40)
    quantity = quantity()
    price = models.DecimalField(max_digits=18, decimal_places=4)
    total = money()
    discount = money(default=0)
    cogs = money()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["sale", "product"], name="one_product_per_sale"),
            models.CheckConstraint(condition=Q(discount__gte=0), name="sale_discount_nonnegative"),
            models.CheckConstraint(condition=Q(quantity__gt=0, price__gt=0, total__gt=0, cogs__gte=0), name="sale_item_positive_values"),
        ]


class CreditCustomer(Event):
    name = models.CharField(max_length=120)
    credit_limit = money()
    terms_days = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [models.CheckConstraint(
            condition=Q(credit_limit__gt=0, terms_days__lte=365),
            name="valid_credit_customer_terms",
        )]


class CreditObligation(Event):
    sale = models.OneToOneField(Sale, on_delete=PROTECT, related_name="credit")
    customer = models.ForeignKey(CreditCustomer, on_delete=PROTECT, related_name="obligations")
    principal = money()
    due_date = models.DateField()

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(principal__gt=0), name="positive_credit_principal")]
        indexes = [models.Index(fields=["business", "due_date"])]


class CreditRepayment(Event):
    obligation = models.ForeignKey(CreditObligation, on_delete=PROTECT, related_name="repayments")
    amount = money()

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="positive_credit_repayment")]


class ReportedPayment(TenantRecord):
    sale = models.ForeignKey(Sale, null=True, blank=True, related_name="payments", on_delete=PROTECT)
    repayment = models.OneToOneField(CreditRepayment, null=True, blank=True, related_name="payment", on_delete=PROTECT)
    method = models.CharField(max_length=20)
    reference = models.CharField(max_length=100, blank=True)
    amount = money()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="reported_payment_positive"),
            models.CheckConstraint(condition=Q(sale__isnull=False, repayment__isnull=True)
                                   | Q(sale__isnull=True, repayment__isnull=False), name="payment_has_one_origin"),
        ]


class QuantityCorrection(Event):
    """Current-period adjustment for a documented quantity never delivered."""
    item = models.OneToOneField(SaleItem, on_delete=PROTECT, related_name="quantity_correction")
    payment = models.ForeignKey(ReportedPayment, on_delete=PROTECT, related_name="quantity_corrections")
    reason = models.CharField(max_length=240)
    corrected_quantity = quantity()
    quantity_restored = quantity()
    revenue_reduction = money()
    cost_restored = money()

    class Meta:
        constraints = [models.CheckConstraint(
            condition=Q(corrected_quantity__gte=0, quantity_restored__gt=0, revenue_reduction__gt=0, cost_restored__gte=0),
            name="valid_quantity_correction",
        )]


class Observation(Event):
    product = models.ForeignKey(Product, on_delete=PROTECT)
    counted = quantity()
    book_quantity = quantity()
    note = models.CharField(max_length=240, blank=True)


class StockAdjustment(Event):
    product = models.ForeignKey(Product, on_delete=PROTECT)
    observation = models.OneToOneField(Observation, null=True, on_delete=PROTECT)
    kind = models.CharField(max_length=16)
    reason = models.CharField(max_length=240)
    quantity_delta = quantity()
    value_delta = money()


class Movement(Event):
    product = models.ForeignKey(Product, on_delete=PROTECT)
    receipt = models.OneToOneField(StockReceipt, null=True, blank=True, on_delete=PROTECT)
    sale_item = models.OneToOneField(SaleItem, null=True, blank=True, on_delete=PROTECT)
    correction = models.OneToOneField(QuantityCorrection, null=True, blank=True, on_delete=PROTECT)
    adjustment = models.OneToOneField(StockAdjustment, null=True, blank=True, on_delete=PROTECT)
    quantity_delta = quantity()
    value_delta = money()
    reason = models.CharField(max_length=40)

    class Meta:
        constraints = [models.CheckConstraint(
            condition=(Q(adjustment__isnull=True) & (
                       Q(receipt__isnull=False, sale_item__isnull=True, correction__isnull=True, quantity_delta__gt=0, value_delta__gt=0)
                       | Q(receipt__isnull=True, sale_item__isnull=False, correction__isnull=True, quantity_delta__lt=0, value_delta__lte=0)
                       | Q(receipt__isnull=True, sale_item__isnull=True, correction__isnull=False, quantity_delta__gt=0, value_delta__gte=0)))
                       | (Q(adjustment__isnull=False, receipt__isnull=True, sale_item__isnull=True, correction__isnull=True)
                          & (Q(quantity_delta__gt=0, value_delta__gte=0) | Q(quantity_delta__lt=0, value_delta__lte=0))),
            name="valid_stock_movement_source",
        )]


class PostingRequest(Event):
    key = models.UUIDField()
    operation = models.CharField(max_length=32)
    digest = models.CharField(max_length=64)
    result_id = models.UUIDField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["business", "actor", "key"], name="request_key_per_actor")]


class PostingAudit(Event):
    action = models.CharField(max_length=40)
    target = models.UUIDField()


class OutboxEvent(Event):
    action = models.CharField(max_length=40)
    target = models.UUIDField()
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["business", "action", "target"], name="one_notification_per_event")]
