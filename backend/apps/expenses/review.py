from apps.accounts.access import can
from apps.ledger.posting import PostingError, fields, label, post
from apps.reports.controls import assert_open

from .models import (
    Category,
    Claim,
    ClaimReply,
    DraftReview,
    ExistingExpenseLink,
    Expense,
    ExpenseDraft,
    ExpenseReclassification,
)
from .services import TREATMENTS, decision, get, record_expense


def reply(context, data):
    fields(data, ["claim_id","message"])
    claim = get(context,Claim,data["claim_id"])
    latest = claim.decisions.order_by("-created_at","-pk").first()
    if claim.actor_id != context["actor"].pk:
        raise PostingError("This claim is outside your access.", 404)
    if not latest or latest.status != "more_information":
        raise PostingError("Replies require an open request for information.", 409)
    return ClaimReply.objects.create(**context,claim=claim,message=label(data["message"],"message",1000)).id


def approve_post(context, data):
    fields(data, ["claim_id","status","reason","approved"], ["category_id","account_id"])
    if data["status"] not in ("approved","partially_approved"):
        raise PostingError("Choose a full or partial approval.")
    decision(context, {key:val for key,val in data.items() if key != "account_id"})
    return record_expense(context, {key:val for key,val in data.items() if key in {"claim_id","account_id"}})


def link(context, data):
    if not can(context["actor"], "approve_expenses"):
        raise PostingError("Expense approval permission is required.", 403)
    fields(data, ["claim_id","expense_id","reason"])
    claim = get(context,Claim,data["claim_id"])
    expense = get(context,Expense,data["expense_id"])
    latest = claim.decisions.order_by("-created_at","-pk").first()
    personal = claim.source == "employee"
    if claim.actor_id == context["actor"].pk:
        raise PostingError("An independent reviewer must link this claim.",403)
    if not latest or latest.status not in {"approved","partially_approved"} or hasattr(claim,"expense") or hasattr(claim,"existing_link"):
        raise PostingError("A final unposted approval is required.",409)
    current = expense.reclassifications.order_by("-created_at","-pk").first()
    category_id = current.category_id if current else expense.category_id
    if (expense.claim_id or hasattr(expense,"existing_link") or expense.amount != latest.approved or
        expense.incurred != claim.incurred or category_id != (latest.category_id or claim.category_id)):
        raise PostingError("Select an unlinked expense matching the approved amount, date and category.",409)
    if personal:
        from apps.reconciliation.models import SupplierInvoice
        if expense.funding != "payable" or SupplierInvoice.objects.filter(expense=expense).exists():
            raise PostingError("An employee-paid claim can only reassign an unsettled unallocated payable.",409)
    elif expense.funding != claim.source:
        raise PostingError("Expense and claim funding must agree.",409)
    link = ExistingExpenseLink.objects.create(**context,claim=claim,expense=expense,employee_liability=personal,
                                              reason=label(data["reason"],"reason",350))
    if personal:
        post(context,"employee_liability",link.id,[("payable",expense.amount),("reimbursement",-expense.amount)])
    return link.id


def reclassify(context, data):
    if not can(context["actor"], "corrections"):
        raise PostingError("Correction permission is required.", 403)
    fields(data, ["expense_id","category_id","reason"])
    expense=get(context,Expense,data["expense_id"])
    category=get(context,Category,data["category_id"])
    last=expense.reclassifications.select_related("category").order_by("-created_at","-pk").first()
    previous=last.category if last else expense.category
    if previous.pk==category.pk or category.treatment not in TREATMENTS:
        raise PostingError("Choose a different supported expense category.",409)
    if expense.allocations.exists() and category.treatment not in {"operating_expense","selling_expense"}:
        raise PostingError("An allocated operating expense requires a reviewed allocation adjustment.",409)
    assert_open(context["business"], [context["business_date"]])
    change=ExpenseReclassification.objects.create(**context,expense=expense,previous_category=previous,category=category,
                                                  reason=label(data["reason"],"reason",350))
    if previous.treatment!=category.treatment:
        post(context,"expense_reclass",change.id,[(category.treatment,expense.amount),(previous.treatment,-expense.amount)])
    return change.id


def review_draft(context, data):
    if not can(context["actor"], "expenses"):
        raise PostingError("Expense management permission is required.", 403)
    fields(data, ["draft_id","action","reason"], ["funding","account_id"])
    draft=get(context,ExpenseDraft,data["draft_id"])
    if hasattr(draft,"review"):
        raise PostingError("This draft already has a final review.",409)
    action=data["action"]
    reason=label(data["reason"],"reason",350)
    expense_id=None
    if action=="post":
        if "funding" not in data:
            raise PostingError("Select actual funding before posting the draft.")
        template=draft.template
        expense_id=record_expense(context,{"category_id":str(template.category_id),"amount":str(template.amount),
            "description":template.description,"incurred":draft.due_date.isoformat(),"funding":data["funding"],
            **({"account_id":data["account_id"]} if "account_id" in data else {})})
    elif action!="dismiss" or "funding" in data or "account_id" in data:
        raise PostingError("Choose an explicit post or dismissal.")
    return DraftReview.objects.create(**context,draft=draft,action=action,reason=reason,expense_id=expense_id).id
