from django.db import models
from django.db.models import Q

from apps.ledger.models import PROTECT, Event, money, quantity


class SaleReturn(Event):
    item = models.ForeignKey("ledger.SaleItem", on_delete=PROTECT, related_name="returns")
    quantity = quantity()
    amount = money()
    credit_offset = money(default=0)
    cost = money()
    disposition = models.CharField(max_length=12)
    reason = models.CharField(max_length=240)
    restock = models.OneToOneField("ledger.StockAdjustment", null=True, on_delete=PROTECT)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(quantity__gt=0, amount__gt=0, cost__gte=0), name="valid_return_amounts"),
                       models.CheckConstraint(condition=Q(credit_offset__gte=0, credit_offset__lte=models.F("amount")), name="return_credit_offset_valid")]
        indexes = [models.Index(fields=["business", "business_date"])]


class Refund(Event):
    returned = models.ForeignKey(SaleReturn, related_name="refunds", on_delete=PROTECT)
    account = models.ForeignKey("reconciliation.MoneyAccount", on_delete=PROTECT)
    amount = money()
    reference = models.CharField(max_length=100)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="positive_refund"),
            models.UniqueConstraint(fields=["business", "account", "reference"], name="unique_refund_reference"),
        ]


class TenderChange(Event):
    payment = models.OneToOneField("ledger.ReportedPayment", related_name="tender_change", on_delete=PROTECT)
    method = models.CharField(max_length=20)
    reference = models.CharField(max_length=100, blank=True)
    reason = models.CharField(max_length=240)


class SaleVoid(Event):
    sale = models.OneToOneField("ledger.Sale", related_name="void_record", on_delete=PROTECT)
    replacement = models.OneToOneField("ledger.Sale", related_name="replacement_of", null=True, on_delete=PROTECT)
    kind = models.CharField(max_length=16)
    reason = models.CharField(max_length=240)


class VoidRestock(Event):
    void = models.ForeignKey(SaleVoid, related_name="restorations", on_delete=PROTECT)
    item = models.OneToOneField("ledger.SaleItem", on_delete=PROTECT)
    adjustment = models.OneToOneField("ledger.StockAdjustment", on_delete=PROTECT)
