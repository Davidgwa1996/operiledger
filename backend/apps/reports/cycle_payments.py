"""Attribute matched receipts to cycle products by corrected sale-line value."""
from collections import defaultdict
from decimal import Decimal

from django.db.models import F, Q, Sum, Value
from django.db.models.functions import Coalesce

from apps.ledger.models import SaleItem
from apps.ledger.posting import ZERO, PostingError, day
from apps.reconciliation.models import ReceiptMatch


def allocate_cents(cents, weights):
    total = sum(weights.values())
    if not 0 <= cents <= total:
        raise PostingError("Sale collections exceed corrected line values. Review the settlement.", 409)
    if not cents:
        return {product: 0 for product in weights}
    shares = {product: cents * weight // total for product, weight in weights.items()}
    remainders = sorted(weights, key=lambda product: (-(cents * weights[product] % total), product))
    for product in remainders[:cents - sum(shares.values())]:
        shares[product] += 1
    return shares


def collection_summary(cycle):
    sale_ids = SaleItem.objects.filter(business=cycle.business, product=cycle.product,
                                       sale__created_at__gte=cycle.created_at,
                                       sale__void_record__isnull=True).values("sale_id")
    all_items = SaleItem.objects.filter(sale_id__in=sale_ids).annotate(corrected=F("total")-Coalesce(
        F("quantity_correction__revenue_reduction"), Value(ZERO))-Sum("returns__credit_offset", default=ZERO))
    weights = defaultdict(dict)
    for sale_id, product_id, corrected in all_items.values_list("sale_id", "product_id", "corrected").iterator():
        weights[sale_id][product_id] = int(corrected * 100)
    matches = ReceiptMatch.objects.filter(Q(payment__sale_id__in=sale_ids) | Q(payment__repayment__obligation__sale_id__in=sale_ids),
                                          reversal__isnull=True)
    matched = dict(matches.annotate(origin=Coalesce("payment__sale_id", "payment__repayment__obligation__sale_id"))
                   .values("origin").annotate(collected=Sum("amount")).values_list("origin","collected"))
    from .management import obligations
    credit = dict(obligations(cycle.business, day(cycle.business), suppliers=False).filter(sale_id__in=sale_ids).values_list("sale_id","outstanding"))
    verified = debts = awaiting = 0
    for sale_id, parts in weights.items():
        paid = allocate_cents(int(matched.get(sale_id, ZERO)*100), parts)
        remaining = {product:value-paid[product] for product,value in parts.items()}
        owed = allocate_cents(int(credit.get(sale_id, ZERO)*100), remaining)
        verified += paid[cycle.product_id]
        debts += owed[cycle.product_id]
        awaiting += remaining[cycle.product_id] - owed[cycle.product_id]
    return {"verified_gross_receipts":Decimal(verified).scaleb(-2), "outstanding_credit":Decimal(debts).scaleb(-2),
            "awaiting_verification":Decimal(awaiting).scaleb(-2),
            "payment_basis":"Gross verified receipts allocated by corrected line value. Outstanding credit allocated across remaining line balances; largest-remainder cents, ties by product ID."}
