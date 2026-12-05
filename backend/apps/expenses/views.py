from django.db.models import OuterRef, Prefetch, Subquery, Sum, UUIDField
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.urls import path

from apps.accounts.access import can, require
from apps.investigations.models import Evidence
from apps.ledger.posting import ZERO, day
from apps.ledger.views import api, body, mutation, page

from . import review, services
from .models import (
    Budget,
    Category,
    Claim,
    Expense,
    ExpenseDraft,
    ExpenseReclassification,
    RecurringTemplate,
    Reimbursement,
)


def changed(request, member, operation, action, data=None):
    pk, new = mutation(request, member, operation, action, payload=data)
    return JsonResponse({"id": str(pk)}, status=201 if new else 200)


@api(["GET", "POST"])
def categories(request):
    member = require(request, "expenses" if request.method == "POST" else None)
    if request.method == "POST":
        return changed(request, member, "expense_category", services.category)
    qs = Category.objects.filter(business=member.business).order_by("name")
    return JsonResponse({"categories": list(qs.values("id", "name", "behaviour", "treatment"))})


@api(["GET", "POST"])
def claims(request):
    member = require(request, "claims")
    if request.method == "POST":
        return changed(request, member, "claim", services.submit_claim)
    qs = Claim.objects.filter(business=member.business).select_related("category", "expense", "actor__user", "existing_link__expense").prefetch_related(
        "decisions", "replies__actor__user", "expense__reimbursements", "existing_link__expense__reimbursements",
        Prefetch("evidence", queryset=Evidence.objects.only("id", "claim_id").order_by("created_at", "pk")))
    if not can(member, "approve_expenses"):
        qs = qs.filter(actor=member)
    rows, following = page(request, qs.order_by("-created_at", "id"))
    result = []
    for claim in rows:
        decision = max(claim.decisions.all(), key=lambda d: (d.created_at, d.pk), default=None)
        existing_link = getattr(claim, "existing_link", None)
        expense = getattr(claim, "expense", None) or (existing_link.expense if existing_link else None)
        status = decision.status if decision else "submitted"
        outstanding = ZERO
        if expense:
            status = "posted"
            if expense.funding == "reimbursement" or (existing_link and existing_link.employee_liability):
                outstanding = expense.amount - sum(r.amount for r in expense.reimbursements.all())
                status = "reimbursement_pending" if outstanding else "reimbursed"
        if not can(member, "approve_expenses") and claim.business_date != day(member.business) and status in {"posted", "reimbursed", "rejected"}:
            continue
        result.append({"id": claim.pk, "employee": claim.actor.user.name, "amount": claim.amount, "own_claim": claim.actor_id == member.pk,
            "description": claim.description, "reason": claim.reason, "incurred": claim.incurred,
            "source": claim.source, "category": claim.category.name, "status": status,
            "approved": decision.approved if decision else None, "review_note": decision.reason if decision else "",
            "expense_id": expense.pk if expense else None, "outstanding_reimbursement": outstanding,
            "linked_existing": existing_link is not None, "posted_category_id": decision.category_id if decision else None,
            "replies":[{"id":r.pk,"message":r.message,"created_at":r.created_at} for r in claim.replies.all()],
            "evidence_ids": [e.id for e in claim.evidence.all()]})
    return JsonResponse({"claims": result, "next_offset": following})


@api(["POST"])
def decisions(request):
    member = require(request, "approve_expenses")
    return changed(request, member, "claim_decision", services.decision)


@api(["GET", "POST"])
def expenses(request):
    if request.method == "POST":
        data = body(request)
        member = require(request, "approve_expenses" if "claim_id" in data else "expenses")
        return changed(request, member, "expense", services.record_expense, data)
    member = require(request, "expenses")
    qs = Expense.objects.filter(business=member.business).order_by("-incurred", "-created_at", "id")
    latest = ExpenseReclassification.objects.filter(expense_id=OuterRef("pk")).order_by("-created_at", "-id")
    qs = qs.annotate(effective_category_id=Coalesce(Subquery(latest.values("category_id")[:1]), "category_id", output_field=UUIDField()),
                     effective_treatment=Coalesce(Subquery(latest.values("category__treatment")[:1]), "treatment"))
    rows, following = page(request, qs.values("id", "category_id", "effective_category_id", "effective_treatment", "claim_id", "description", "amount",
        "incurred", "treatment", "funding", "period_start", "period_end"))
    attachments = {}
    for expense_id, evidence_id in Evidence.objects.filter(business=member.business,
            expense_id__in=[row["id"] for row in rows]).order_by("created_at", "pk").values_list("expense_id", "pk"):
        attachments.setdefault(expense_id, []).append(evidence_id)
    for row in rows:
        row["evidence_ids"] = attachments.get(row["id"], [])
    return JsonResponse({"expenses": rows, "next_offset": following})


@api(["GET", "POST"])
def reimbursements(request):
    member = require(request, "approve_expenses", recent=request.method == "POST")
    if request.method == "POST":
        return changed(request, member, "reimbursement", services.reimburse)
    rows, following = page(request, Reimbursement.objects.filter(business=member.business).order_by("-created_at", "id").values(
        "id", "expense_id", "amount", "account", "reference", "business_date"))
    return JsonResponse({"reimbursements": rows, "next_offset": following})


@api(["GET", "POST"])
def budgets(request):
    member = require(request, "expenses")
    if request.method == "POST":
        return changed(request, member, "expense_budget", services.budget)
    month = services.as_date(request.GET.get("month", day(member.business).replace(day=1).isoformat())).replace(day=1)
    actuals = dict(Expense.objects.filter(business=member.business, incurred__year=month.year,
        incurred__month=month.month).values("category_id").annotate(total=Sum("amount")).values_list("category_id", "total"))
    adjustments = ExpenseReclassification.objects.filter(business=member.business, business_date__year=month.year,
        business_date__month=month.month).values("previous_category_id","category_id").annotate(total=Sum("expense__amount"))
    for change in adjustments:
        source, destination = change["previous_category_id"], change["category_id"]
        actuals[source] = actuals.get(source, ZERO) - change["total"]
        actuals[destination] = actuals.get(destination, ZERO) + change["total"]
    qs = Budget.objects.filter(business=member.business, month=month).order_by("category__name")
    return JsonResponse({"budgets": [{"id": b.pk, "category_id": b.category_id, "budget": b.amount,
        "actual": actuals.get(b.category_id, ZERO), "remaining": b.amount - actuals.get(b.category_id, ZERO)} for b in qs]})


@api(["GET", "POST"])
def recurring(request):
    member = require(request, "expenses")
    if request.method == "POST":
        return changed(request, member, "expense_template", services.template)
    templates = RecurringTemplate.objects.filter(business=member.business).order_by("-created_at")
    drafts = ExpenseDraft.objects.filter(business=member.business).order_by("-due_date")
    return JsonResponse({"templates": list(templates.values("id", "description", "amount", "due_day")[:100]),
        "drafts": list(drafts.values("id", "template_id", "due_date","review__action","review__expense_id")[:100])})


def review_action(permission, operation, action, recent=False):
    @api(["POST"])
    def run(request):
        member = require(request,permission,recent=recent)
        return changed(request,member,operation,action)
    return run


urlpatterns = [
    path("expense-categories/", categories), path("claims/", claims), path("claim-decisions/", decisions),
    path("expenses/", expenses), path("reimbursements/", reimbursements), path("budgets/", budgets),
    path("recurring/", recurring),
    path("claims/reply/", review_action("claims","claim_reply",review.reply)),
    path("claims/approve-and-post/", review_action("approve_expenses","claim_approve_post",review.approve_post,True)),
    path("claims/link/", review_action("approve_expenses","claim_link",review.link,True)),
    path("expenses/reclassify/", review_action("corrections","expense_reclass",review.reclassify,True)),
    path("recurring/review/", review_action("expenses","draft_review",review.review_draft)),
]
