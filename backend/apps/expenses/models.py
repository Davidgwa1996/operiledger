from django.db import models
from django.db.models import Q

from apps.ledger.models import PROTECT, Event, TenantRecord, money


class Category(TenantRecord):
    business = models.ForeignKey("business.Business", on_delete=PROTECT, related_name="expense_categories")
    name = models.CharField(max_length=100)
    treatment = models.CharField(max_length=32)
    behaviour = models.CharField(max_length=12)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["business", "name"], name="unique_expense_category")]


class Claim(Event):
    category = models.ForeignKey(Category, on_delete=PROTECT)
    amount = money()
    incurred = models.DateField()
    description = models.CharField(max_length=350)
    reason = models.CharField(max_length=350)
    source = models.CharField(max_length=16)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="positive_claim")]
        indexes = [models.Index(fields=["business", "actor", "business_date"])]


class ClaimDecision(Event):
    claim = models.ForeignKey(Claim, related_name="decisions", on_delete=PROTECT)
    status = models.CharField(max_length=24)
    approved = money(default=0)
    reason = models.CharField(max_length=350)
    category = models.ForeignKey(Category, null=True, on_delete=PROTECT)


class Expense(Event):
    category = models.ForeignKey(Category, on_delete=PROTECT)
    claim = models.OneToOneField(Claim, null=True, on_delete=PROTECT)
    incurred = models.DateField()
    description = models.CharField(max_length=350)
    treatment = models.CharField(max_length=32)
    funding = models.CharField(max_length=20)
    amount = money()
    period_start = models.DateField()
    period_end = models.DateField()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="positive_expense"),
            models.CheckConstraint(condition=Q(period_end__gte=models.F("period_start")), name="valid_expense_period"),
        ]


class Reimbursement(Event):
    expense = models.ForeignKey(Expense, related_name="reimbursements", on_delete=PROTECT)
    amount = money()
    account = models.CharField(max_length=20)
    reference = models.CharField(max_length=100)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="positive_reimbursement")]


class Budget(TenantRecord):
    category = models.ForeignKey(Category, on_delete=PROTECT)
    month = models.DateField()
    amount = money()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["category", "month"], name="unique_monthly_budget"),
            models.CheckConstraint(condition=Q(amount__gte=0), name="budget_nonnegative"),
        ]


class BudgetRevision(Event):
    budget = models.ForeignKey(Budget, on_delete=PROTECT)
    amount = money()


class LandedCharge(TenantRecord):
    receipt = models.ForeignKey("ledger.StockReceipt", related_name="charges", on_delete=PROTECT)
    description = models.CharField(max_length=100)
    amount = money()

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="positive_landed_charge")]


class RecurringTemplate(Event):
    category = models.ForeignKey(Category, on_delete=PROTECT)
    description = models.CharField(max_length=350)
    amount = money()
    first_month = models.DateField()
    due_day = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(due_day__gte=1, due_day__lte=31, amount__gt=0), name="valid_recurring_template")]


class ExpenseDraft(TenantRecord):
    template = models.ForeignKey(RecurringTemplate, on_delete=PROTECT)
    due_date = models.DateField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["template", "due_date"], name="single_recurring_reminder")]


class ClaimReply(Event):
    claim = models.ForeignKey(Claim, related_name="replies", on_delete=PROTECT)
    message = models.CharField(max_length=1000)


class ExistingExpenseLink(Event):
    claim = models.OneToOneField(Claim, related_name="existing_link", on_delete=PROTECT)
    expense = models.OneToOneField(Expense, related_name="existing_link", on_delete=PROTECT)
    reason = models.CharField(max_length=350)
    employee_liability = models.BooleanField(default=False)


class DraftReview(Event):
    draft = models.OneToOneField(ExpenseDraft, related_name="review", on_delete=PROTECT)
    action = models.CharField(max_length=10)
    reason = models.CharField(max_length=350)
    expense = models.OneToOneField(Expense, null=True, on_delete=PROTECT)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(action="post", expense__isnull=False) |
                           Q(action="dismiss", expense__isnull=True), name="draft_review_action_valid")]


class ExpenseReclassification(Event):
    expense = models.ForeignKey(Expense, related_name="reclassifications", on_delete=PROTECT)
    previous_category = models.ForeignKey(Category, related_name="+", on_delete=PROTECT)
    category = models.ForeignKey(Category, related_name="+", on_delete=PROTECT)
    reason = models.CharField(max_length=350)
