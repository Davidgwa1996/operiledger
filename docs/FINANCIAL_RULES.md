# Financial rules and posting design

## Discounts and credit notes

Sales retain their price version, original unit price, fixed line discount and net selling amount. A discount requires the discounts grant. For a partial return or quantity correction the system rounds the retained proportion of the discounted line and subtracts it from the original net amount. This assigns the last cent when the entire line is reversed. Purchase receipts store net purchase cost and the invoice discount separately. Qualifying acquisition charges increase carrying value after the discount.

A credit-sale return reduces unpaid principal first. A refund payable arises only for the remainder supported by independently matched sale collections or repayments. A separately recorded refund reduces a verified money account. The reversal of an allocation cannot remove the funding for an approved refund.

Supplier returns remove the current weighted-average carrying cost. The agreed credit note reduces the unpaid invoice first and creates a supplier receivable for any excess. The difference between carrying value and the agreed credit affects operating profit. A later observed supplier refund settles the receivable and increases the receiving money account. Each event retains its own date, actor and source.

These are management-accounting rules for the product. The release gate requires reconciliation to isolated PostgreSQL records, owner acceptance and accountant review before live financial use.

## Representation

Use Python Decimal and PostgreSQL NUMERIC from input to journal. Reject floats for authoritative inputs, invalid scales, non-finite values, negative prohibited values, zero sale/receipt quantities and values outside the field range. Parse JSON amounts as decimal strings. Configure quantities by unit, enforce compatible conversion, and use a documented currency minor unit. KES examples use two decimal places. Higher working precision is needed for weighted unit cost. Final money amounts post at the currency precision. Policies for any additional currency must be validated before enabling it.

Compute a stocked item's carrying cost from the remaining value and quantity immediately before the sale. Multiply quantity sold by that unit cost, round the line to currency precision and deduct that amount from inventory. On selling the last unit, post the entire remaining value. A service has no inventory movement. Profit margin is unavailable when net revenue is zero.

The initial ledger stores quantities as NUMERIC(18,6), unit prices as NUMERIC(18,4) and currency totals as NUMERIC(20,2). Decimal products and weighted costs use 64-digit intermediate precision. Apply ROUND_HALF_UP to each sale line and sum the posted rounded lines. Each product limits input scale to its configured 0–6 decimal places. The current posting format supports currencies with two decimal places.

## Posting table

| Event | Debit | Credit | Posting constraint |
| --- | --- | --- | --- |
| Opening stock | Inventory control | Opening equity/control | Quantity × opening unit cost reconciles to carrying value. |
| Finalised stock purchase | Inventory control including qualifying landed costs | Supplier payable and/or paid money account | Preserve source discounts and capitalised acquisition charges. |
| Supplier settlement | Supplier payable | Verified money account | Bound payment by outstanding supplier obligation. |
| Sale recognition | Receivable for customer or documented clearing allocation | Net sales revenue and applicable collected tax liability | Snapshot unit price, discounts and tax. Revenue is independent of verification. |
| Employee-reported collection | Unverified collection clearing | Receivable | Direct debit to clearing in a combined recognition journal is equivalent for reported portion. |
| Inventory sold | Cost of goods sold | Inventory control | Same transaction as sale and movement, using pre-sale carrying cost. |
| Independent verification | Verified money account and applicable fee expense | Unverified collection clearing | Link actual observation. Account for fees and partial settlements explicitly. |
| Subsequent credit payment | Clearing pending evidence, then verified money on verification | Receivable, then clearing on verification | Allocate to original debt and tag collection date. |
| Operating expense | Expense category account | Money account, payable or employee liability according to payment source | Incurred date and paid date can differ. |
| Personal-money claim | Applicable approved expense or asset | Employee reimbursement liability | Approval and posting are distinct. Linking an existing expense avoids second recognition. |
| Employee reimbursement | Employee reimbursement liability | Verified money account | Settle outstanding liability, including partial settlement. |
| Internal transfer | Destination money account | Source money account | Both sides in one atomic journal at equal value. |
| Authorised correction or return | Linked reversal/adjustment appropriate to source | Equal offsetting correction lines | Preserve original events and independently confirmed money. Record stock's sellable/damaged disposition. |

Capital expenditure debits an asset. Financing, drawings and equity movements use their own balance-sheet accounts. Acquisition transport and handling capitalised into stock flow to profit through COGS as units sell. Outbound delivery and other operating expenses follow their approved classifications. Expense behaviour (fixed, variable, mixed or one-off) is a reporting attribute independent of this treatment.

## Calculation and period scope

- Net revenue = gross quantity × historical selling price, summed, less authorised discounts and returns, excluding collected tax.
- Gross profit = net revenue − carrying cost of units sold. Operating profit = gross profit − operating expenses and applicable operating costs. Profit before tax adjusts for finance and other non-operating amounts. Profit after tax deducts recorded tax expense. A gross/operating margin divides that profit by net revenue.
- Weighted average = (existing carrying value + net purchase cost + qualifying acquisition costs) / (existing quantity + received quantity). Finalise purchase costs before selling newly received stock unless a tested linked adjustment is available.
- Allocate shared landed costs by documented relative purchase value or compatible quantities/weights. Distribute currency rounding residuals deterministically and retain basis and shares. Reconcile shares to the original charge.
- Allocate overhead for analytics using calendar-day intersections, eligible usage, sales value, direct assignment or documented owner weights. A monthly rent allocation for 15 covered days uses 15 divided by the actual covered days in that month. Preserve original recognition and report actual, allocated and unallocated separately.
- Revenue, quantity sold and margin use the effective business date in the configured timezone. Shift cash and settlement reports use the identified account, scope, posting/value date and period. Isolate earlier-credit repayments from receipts for current-period sales.
- Expected immediate collections comprise the amounts due in scope. Collection variance = independently verified collections − expected collections. Document timing differences and eligible outstanding credit before calculating an unexplained shortfall.
- Expected closing cash = opening cash + cash inflows − cash outflows. Physical variance = independently counted cash − expected closing cash. A discrepancy opens a review with evidence and explanation.
- Outstanding receivables/payables = valid obligations − allocated settlements and authorised adjustments. Reconcile subsidiary obligations to the matching journal controls.

## Commit and correction controls

Within a database transaction, recheck actor, role, posting period and currency, acquire locks in stable order, validate the current price version, persist finalised source data, post one balanced journal and create the movement, audit and outbox records. Both service validation and a database posting control require balanced journal totals. Concurrent writers share the lock protocol; a matching retry returns the posted result. Direct writes to append-only records must be restricted at the database layer.

Close a period only after reviewing outstanding reconciliation, unposted claims and expenses, unsettled reimbursements, unfinished costs, stock differences and unresolved cases. Record overrides with actor and reason. Reopening records authority, reason and time and leaves prior reports available. A correction preserves previous postings, identifies the original business date and books the adjustment in an authorised open period.

## Worked acceptance controls

Reversing a mistaken receipt allocation debits reported collections clearing and credits unapplied receipts for the original amount. The observed funds stay in their money account. A corrected match transfers the confirmed amount between the two controls. A posted return requires sufficient independently verified funds to remain after the reversal. Reports ending before the reversal include the original allocation.

| Scenario | Expected records |
| --- | --- |
| Opening 10,000 L at KSh 150; selling 100 L at KSh 180 | Opening value 1,500,000. Sale 18,000, COGS 15,000, gross profit 3,000. Closing quantity 9,900 L. |
| Purchase 10,000 L at 1,500,000 plus 40,000 transport and 10,000 handling; sell 1,000 L at 180 | Landed value 1,550,000, unit cost 155, sale 180,000, COGS 155,000, gross profit 25,000, remaining value 1,395,000. A separate 12,000 operating expense leaves 13,000 operating profit. |
| Reported 180,000, independently received 178,000 | Signed variance −2,000 before documented adjustments. |
| 5,000 sale, 3,000 cash and 2,000 mobile reported | Customer-reported balance zero. Clearing holds 5,000 until independent verification. |
| Buy 100 L at 150 and 100 L at 170; sell 50 L at 180 | Average 160, COGS 8,000, gross profit 1,000. |
| 500 personally paid claim | On posting, record approved classification and employee liability. Settlement reduces liability and money by 500. |

Use all A–Z scenarios and the additional numeric, concurrency and accounting checks in the [requirements matrix](REQUIREMENTS_MATRIX.md) when validating these rules.
