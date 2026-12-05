from django.db.models import Case, DecimalField, F, OuterRef, Q, Subquery, Sum, Value, When
from django.db.models.functions import Coalesce

from apps.ledger.models import QuantityCorrection, ReportedPayment
from apps.ledger.posting import ZERO

from .models import ReceiptMatch, VerifiedReceipt


def total_for_payment(model, field, *conditions, **scope):
    amount = DecimalField(max_digits=20, decimal_places=2)
    subtotal = model.objects.filter(*conditions, payment_id=OuterRef("pk"), **scope).order_by().values("payment_id").annotate(
        total=Sum(field)).values("total")
    return Coalesce(Subquery(subtotal, output_field=amount), Value(ZERO), output_field=amount)


def period_payments(business, start, end):
    return ReportedPayment.objects.filter(
        Q(sale__business_date__range=(start,end)) | Q(repayment__business_date__range=(start,end)), business=business,
    ).exclude(sale__void_record__business_date__lte=end).select_related(
        "sale", "repayment", "repayment__obligation", "tender_change",
    ).annotate(
        effective_method=Case(When(tender_change__business_date__lte=end, then="tender_change__method"), default="method"),
        effective_reference=Case(When(tender_change__business_date__lte=end, then="tender_change__reference"), default="reference"),
        verified_amount=total_for_payment(ReceiptMatch, "amount",
            Q(reversal__isnull=True) | Q(reversal__business_date__gt=end),
            receipt__observed_date__lte=end, business_date__lte=end),
        reduction=total_for_payment(QuantityCorrection, "revenue_reduction", business_date__lte=end),
        recorded_at=Coalesce("sale__created_at", "repayment__created_at"),
    ).annotate(unmatched=F("amount") - F("reduction") - F("verified_amount")).order_by("-recorded_at","id")


def period_receipts(business, start, end):
    return VerifiedReceipt.objects.filter(business=business, observed_date__range=(start,end), business_date__lte=end).select_related("account").annotate(
        applied=Sum("matches__amount", filter=Q(matches__business_date__lte=end) & (
            Q(matches__reversal__isnull=True) | Q(matches__reversal__business_date__gt=end)), default=ZERO),
    ).order_by("-observed_date","-created_at","id")


def collection_totals(payments, receipts, end):
    totals = payments.aggregate(
        reported=Sum(F("amount") - F("reduction"), default=ZERO),
        deferred=Sum("unmatched", filter=Q(timing__due_date__gt=end, timing__business_date__lte=end), default=ZERO),
        credit_repayments=Sum("amount", filter=Q(repayment__isnull=False), default=ZERO),
        earlier_credit_repayments=Sum("amount", filter=Q(
            repayment__obligation__sale__business_date__lt=F("repayment__business_date")), default=ZERO),
        verified=Sum("verified_amount", default=ZERO),
    )
    totals["expected"] = totals["reported"] - totals["deferred"]
    totals["observed"] = receipts.aggregate(amount=Sum("gross", default=ZERO))["amount"]
    totals["variance"] = totals["verified"] - totals["expected"]
    return totals
