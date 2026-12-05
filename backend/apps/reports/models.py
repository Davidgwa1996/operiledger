from django.db import models
from django.db.models import Q

from apps.ledger.models import PROTECT, Event, money, quantity


class ClosedPeriod(Event):
    start = models.DateField()
    end = models.DateField()
    note = models.CharField(max_length=350)
    warnings = models.JSONField()
    statement = models.JSONField()

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(start__lte=models.F("end")), name="period_date_order")]
        indexes = [models.Index(fields=["business", "start", "end"])]


class ReopenedPeriod(Event):
    period = models.OneToOneField(ClosedPeriod, on_delete=PROTECT, related_name="reopening")
    reason = models.CharField(max_length=350)


class StockCycle(Event):
    product = models.ForeignKey("ledger.Product", on_delete=PROTECT)
    name = models.CharField(max_length=120)
    opening_quantity = quantity()
    opening_value = money()
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["business", "product"], condition=Q(active=True),
                                              name="one_active_cycle_per_stock_balance")]


class CycleClose(Event):
    cycle = models.OneToOneField(StockCycle, related_name="closure", on_delete=PROTECT)
    quantity = quantity()
    value = money()
    note = models.CharField(max_length=350)
    summary = models.JSONField()


class Allocation(Event):
    cycle = models.ForeignKey(StockCycle, related_name="allocations", on_delete=PROTECT)
    expense = models.ForeignKey("expenses.Expense", on_delete=PROTECT, related_name="allocations")
    amount = money()
    method = models.CharField(max_length=20)
    explanation = models.CharField(max_length=350)
    numerator = models.DecimalField(max_digits=24, decimal_places=6, null=True)
    denominator = models.DecimalField(max_digits=24, decimal_places=6, null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["cycle", "expense"], name="one_allocation_per_cycle_expense"),
                       models.CheckConstraint(condition=Q(amount__gt=0), name="positive_cycle_allocation")]
