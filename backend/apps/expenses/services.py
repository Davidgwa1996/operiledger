from calendar import monthrange
from datetime import date

from django.db import transaction
from django.db.models import Sum

from apps.accounts.access import can
from apps.ledger.posting import ZERO, PostingError, day, fields, identifier, label, money, post

from .models import (
    Budget,
    BudgetRevision,
    Category,
    Claim,
    ClaimDecision,
    Expense,
    ExpenseDraft,
    RecurringTemplate,
    Reimbursement,
)

TREATMENTS = {"operating_expense", "selling_expense", "finance_expense", "tax_expense", "capital_asset", "drawings"}
FUNDING = {"cash", "bank", "mobile_money", "card", "payable"}
BEHAVIOURS = {"fixed", "variable", "mixed", "one_off"}


def choice(value, choices, name):
    if not isinstance(value, str) or value not in choices:
        raise PostingError(f"Invalid {name}.")
    return value


def as_date(value):
    try:
        parsed = date.fromisoformat(value)
    except (ValueError, TypeError) as error:
        raise PostingError("Use an ISO calendar date.") from error
    if parsed.isoformat() != value:
        raise PostingError("Use YYYY-MM-DD.")
    return parsed


def get(context, model, key):
    row = model.objects.filter(business=context["business"], pk=identifier(key, "record")).first()
    if row is None:
        raise PostingError("Record not found.", 404)
    return row


def category(context, data):
    fields(data, ["name", "treatment", "behaviour"])
    name = label(data["name"], "category", 100)
    if Category.objects.filter(business=context["business"], name__iexact=name).exists():
        raise PostingError("Category already exists.", 409)
    return Category.objects.create(business=context["business"], name=name,
        treatment=choice(data["treatment"], TREATMENTS, "accounting treatment"),
        behaviour=choice(data["behaviour"], BEHAVIOURS, "expense behaviour")).pk


def submit_claim(context, data):
    fields(data, ["category_id", "amount", "incurred", "description", "reason", "source"])
    incurred = as_date(data["incurred"])
    if incurred > context["business_date"]:
        raise PostingError("The claim date is in the future.")
    return Claim.objects.create(**context, category=get(context, Category, data["category_id"]),
        amount=money(data["amount"], "amount"), incurred=incurred, description=label(data["description"], "description", 350),
        reason=label(data["reason"], "reason", 350),
        source=choice(data["source"], {"employee", "cash", "bank", "mobile_money", "card"}, "payment source")).id


def decision(context, data):
    if not can(context["actor"], "approve_expenses"):
        raise PostingError("Expense approval permission is required.", 403)
    fields(data, ["claim_id", "status", "reason"], ["approved","category_id"])
    claim = get(context, Claim, data["claim_id"])
    if claim.actor_id == context["actor"].pk:
        raise PostingError("A second authorised reviewer is required.", 403)
    previous = claim.decisions.order_by("-created_at", "-id").first()
    if hasattr(claim, "expense") or hasattr(claim, "existing_link") or (previous and previous.status in {"approved", "partially_approved", "rejected"}):
        raise PostingError("A final decision already exists.", 409)
    status = choice(data["status"], {"under_review", "more_information", "approved", "partially_approved", "rejected"}, "decision")
    approved = money(data["approved"], "approved amount") if status in {"approved", "partially_approved"} and "approved" in data else ZERO
    if (status == "approved" and approved != claim.amount) or (status == "partially_approved" and not ZERO < approved < claim.amount):
        raise PostingError("The approved amount must match the selected decision.")
    if status not in {"approved", "partially_approved"} and ({"approved","category_id"} & set(data)):
        raise PostingError("This decision does not accept an approved amount.")
    category = get(context, Category, data["category_id"]) if "category_id" in data else None
    if category and category.treatment not in TREATMENTS:
        raise PostingError("Choose a supported expense classification.")
    return ClaimDecision.objects.create(**context, claim=claim, status=status, approved=approved,category=category,
                                        reason=label(data["reason"], "reason", 350)).pk


def record_expense(context, data):
    if not can(context["actor"], "approve_expenses" if "claim_id" in data else "expenses"):
        raise PostingError("Expense posting permission is required.", 403)
    if "claim_id" in data:
        fields(data, ["claim_id"], ["account_id"])
        claim = get(context, Claim, data["claim_id"])
        approval = claim.decisions.order_by("-created_at", "-id").first()
        if claim.actor_id==context["actor"].pk:
            raise PostingError("A second authorised person must post this claim.",403)
        if hasattr(claim, "expense") or hasattr(claim,"existing_link") or not approval or approval.status not in {"approved", "partially_approved"}:
            raise PostingError("The claim must be approved and may be posted once.", 409)
        category, amount, incurred, description = approval.category or claim.category, approval.approved, claim.incurred, claim.description
        funding = "reimbursement" if claim.source == "employee" else claim.source
        start = end = incurred
    else:
        fields(data, ["category_id", "amount", "incurred", "description", "funding"], ["period_start", "period_end", "account_id"])
        category = get(context, Category, data["category_id"])
        amount, incurred = money(data["amount"], "expense amount"), as_date(data["incurred"])
        description = label(data["description"], "description", 350)
        funding = choice(data["funding"], FUNDING, "funding account")
        start = as_date(data.get("period_start", incurred.isoformat()))
        end = as_date(data.get("period_end", incurred.isoformat()))
        claim = None
    if category.treatment == "inventory_acquisition":
        raise PostingError("Finalise acquisition costs with the stock receipt before releasing stock.", 409)
    from apps.reports.controls import assert_open
    assert_open(context["business"], [incurred])
    if end < start or incurred > context["business_date"]:
        raise PostingError("Invalid expense dates.")
    expense = Expense.objects.create(**context, category=category, claim=claim, incurred=incurred, description=description,
        treatment=category.treatment, funding=funding, amount=amount, period_start=start, period_end=end)
    from apps.reconciliation.services import funding_control
    control = funding_control(context, funding, data.get("account_id"))
    post(context, "expense", expense.id, [(category.treatment, amount), (control, -amount)])
    return expense.pk


def reimburse(context, data):
    if not can(context["actor"], "approve_expenses"):
        raise PostingError("Expense approval permission is required.", 403)
    fields(data, ["expense_id", "amount", "account", "reference"], ["account_id"])
    expense = get(context, Expense, data["expense_id"])
    account = choice(data["account"], {"cash", "bank", "mobile_money"}, "payment account")
    amount = money(data["amount"], "payment amount")
    settled = expense.reimbursements.aggregate(total=Sum("amount"))["total"] or ZERO
    existing_link=getattr(expense,"existing_link",None)
    liable = expense.funding=="reimbursement" or (existing_link and existing_link.employee_liability)
    claimant=expense.claim if expense.claim_id else existing_link.claim if existing_link else None
    if claimant and claimant.actor_id==context["actor"].pk:
        raise PostingError("A second authorised person must settle the employee obligation.",403)
    if not liable or amount > expense.amount - settled:
        raise PostingError("The amount exceeds an outstanding employee obligation.", 409)
    reference=label(data["reference"],"reference",100)
    if Reimbursement.objects.filter(business=context["business"],account=account,reference=reference).exists():
        raise PostingError("Reimbursement payment reference already used for this method.",409)
    payment = Reimbursement.objects.create(**context, expense=expense, amount=amount, account=account,
        reference=reference)
    from apps.reconciliation.services import funding_control
    control = funding_control(context, account, data.get("account_id"))
    post(context, "reimbursement", payment.id, [("reimbursement", amount), (control, -amount)])
    return payment.pk


def budget(context, data):
    fields(data, ["category_id", "month", "amount"])
    month = as_date(data["month"])
    if month.day != 1:
        raise PostingError("Use the first date of the budget month.")
    record, _ = Budget.objects.update_or_create(business=context["business"], category=get(context, Category, data["category_id"]),
        month=month, defaults={"amount": money(data["amount"], "budget", allow_zero=True)})
    return BudgetRevision.objects.create(**context, budget=record, amount=record.amount).pk


def template(context, data):
    fields(data, ["category_id", "first_date", "amount", "description"])
    first_date = as_date(data["first_date"])
    return RecurringTemplate.objects.create(**context, category=get(context, Category, data["category_id"]),
        description=label(data["description"], "description", 350), amount=money(data["amount"], "amount"),
        first_month=first_date.replace(day=1), due_day=first_date.day).pk


def generate_drafts(business=None):
    created = 0
    templates = RecurringTemplate.objects.select_related("business", "actor")
    if business is not None:
        templates = templates.filter(business=business)
    for item in templates.iterator():
        today = day(item.business)
        due = today.replace(day=min(item.due_day, monthrange(today.year, today.month)[1]))
        if item.first_month <= due <= today:
            from apps.ledger.posting import event_fields, log_event

            with transaction.atomic():
                draft, new = ExpenseDraft.objects.get_or_create(business=item.business, template=item, due_date=due)
                if new:
                    log_event(event_fields(item.actor), "recurring_draft", draft.pk)
                    created += 1
    return created
