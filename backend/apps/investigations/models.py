from django.db import models
from django.db.models import Q

from apps.ledger.models import PROTECT, Event


class Investigation(Event):
    assignee = models.ForeignKey("accounts.Membership", related_name="assigned_cases", on_delete=PROTECT)
    sale = models.ForeignKey("ledger.Sale", null=True, on_delete=PROTECT)
    expense = models.ForeignKey("expenses.Expense", null=True, on_delete=PROTECT)
    payment = models.ForeignKey("ledger.ReportedPayment", null=True, on_delete=PROTECT)
    question = models.CharField(max_length=1000)
    priority = models.CharField(max_length=10, default="normal")
    due_date = models.DateField(null=True)
    status = models.CharField(max_length=24, default="open")

    class Meta:
        constraints = [models.CheckConstraint(
            condition=Q(sale__isnull=False, expense__isnull=True, payment__isnull=True)
            | Q(sale__isnull=True, expense__isnull=False, payment__isnull=True)
            | Q(sale__isnull=True, expense__isnull=True, payment__isnull=False),
            name="investigation_single_source",
        )]
        indexes = [models.Index(fields=["business", "assignee", "status"])]


class Message(Event):
    investigation = models.ForeignKey(Investigation, related_name="messages", on_delete=PROTECT)
    kind = models.CharField(max_length=24)
    text = models.CharField(max_length=2000)


class Evidence(Event):
    investigation = models.ForeignKey(Investigation, null=True, related_name="evidence", on_delete=PROTECT)
    claim = models.ForeignKey("expenses.Claim", null=True, related_name="evidence", on_delete=PROTECT)
    expense = models.ForeignKey("expenses.Expense", null=True, related_name="evidence", on_delete=PROTECT)
    receipt = models.ForeignKey("ledger.StockReceipt", null=True, related_name="evidence", on_delete=PROTECT)
    ciphertext = models.BinaryField()
    stored_bytes = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64)

    class Meta:
        constraints = [models.CheckConstraint(
            condition=Q(investigation__isnull=False, claim__isnull=True, expense__isnull=True, receipt__isnull=True)
            | Q(investigation__isnull=True, claim__isnull=False, expense__isnull=True, receipt__isnull=True)
            | Q(investigation__isnull=True, claim__isnull=True, expense__isnull=False, receipt__isnull=True)
            | Q(investigation__isnull=True, claim__isnull=True, expense__isnull=True, receipt__isnull=False),
            name="evidence_single_source",
        )]
