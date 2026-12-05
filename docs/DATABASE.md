# Database design and data dictionary

This is the target relational design for the mandatory release. Migrations determine which physical tables and constraints currently exist. The [requirements matrix](REQUIREMENTS_MATRIX.md) tracks implementation and verification separately. The [architecture](ARCHITECTURE.md) contains the logical ER diagram.

## Shared conventions

PostgreSQL is authoritative. Each business-owned entity has a business key, including audit, communications and document metadata. Opaque resource IDs aid routing. Membership plus business-scoped lookup and database-enforced same-business relationships establish authority. Use a composite foreign key from (business_id, parent_id) to a unique (business_id, id) or an equivalent validated database constraint. A simple ID foreign key alone cannot prove the tenant relationship.

Quantities and currency amounts use NUMERIC and cross the API as decimal strings. Each unit has a quantity scale and compatible dimension. Record the currency and effective unit/price on historical financial sources. UTC timestamps identify when an event was recorded. The immutable local business date and effective date identify the accounting day. Posted records restrict referenced master-data deletion. Document corrections as new linked records.

## Identity, settings and authority

| Logical record | Principal fields and links | Constraints or access path |
| --- | --- | --- |
| Business / settings | Name, original owner, currency, IANA timezone, category, logo, hours, financial, inventory and notification preferences | Unique business ID. Protect owner identity. Posted currency change requires formal migration. |
| Location | Business, label, optional parent/location metadata | Unique code per business. Scope stock and cycles by location where enabled. |
| Custom user | Identity, normalised login, password hash, active state | Unique login, created before initial migrations. Keep MFA secret out of logs and serializers. |
| Membership | User, business, role, status, decision, individual grants | Unique user/business. Owner immutable. Index staff by business/status. |
| Invitation / approval | Business, normalised email, intended role, token digest, expiry, redemption count, decision actor/time | Atomically consume invitation on registration. Approval controls access. |
| MFA / recovery | User, encrypted TOTP secret, last consumed time step, one-way recovery code digest and use time | Serialise verification. Each recovery code consumed once. Audit re-enrolment. |
| Login throttle / session | Scope digest, attempts/window, expiry and session authentication time | Database-enforced uniqueness for each throttle bucket, bounded expiry. Verify membership on each request. |

## Catalog, stock and trading

| Logical record | Principal fields and links | Constraints or access path |
| --- | --- | --- |
| Unit / conversion | Tenant, unit code, label, dimension, precision, base-unit factor | Positive factor. Restrict conversions to compatible units and authorised precision. |
| Product or service | Tenant, SKU, barcode, name, unit, tracks-stock flag, reorder level, enabled state | Unique tenant/SKU. Archive referenced items. Search active tenant catalog. |
| Effective price | Product, version, price, effective time, approver | Nonnegative monetary price and unique version/product. Snapshots on sale lines survive future price changes. |
| Supplier / customer | Business, display reference, minimal contact data, credit ceiling/terms | Scoped lookup and limited personal-data exposure. |
| Stock receipt / line | Supplier or opening source, purchase details, dates, discounts, quantity, final costs, recipients and evidence | Finalised amounts immutable. Consistent receipt/product tenant and currency. |
| Landed cost / allocation | Receipt, acquisition category, amount, basis, per-line assigned amount | Sum allocations to original charge. Assign residual deterministically. |
| Inventory balance | Product/location, quantity, carrying value | One row per stocked product/location. Nonnegative quantity/value, zero value when quantity is zero. Lock before mutation. |
| Stock movement / valuation adjustment | Source, product, quantity/value delta, reason, actor, effective and recorded date, historical costs | Append-only movement indexed by tenant/product/date. Quantity or value changes have explicit source. |
| Physical observation | Location, product, observed quantity, observer and observation time | Separate from approved adjustments. |
| Sale / line | Reference, actor, dates, customer, discounts, taxes, product, quantity, unit, historical price, value and COGS | Append-only. Index tenant, employee and business date for clerk views. |
| Correction / return | Original source, scope, quantity/value changes, reason, approver, correction date, reversal/replacement link and stock disposition | Lock original, cap corrected quantity/refund, preserve independently verified receipt. |

## Money, expenses and reporting

| Logical record | Principal fields and links | Constraints or access path |
| --- | --- | --- |
| Account | Business, code, account class/normal side, parent and control-account mapping | Unique tenant/code. Receivables, clearing, cash, inventory, payables and employee liability have distinct controls. |
| Journal / line | Source reference, original/effective/posted time, reversal, actor and signed debit/credit lines per account | At least two one-sided lines, positive amounts, equal totals at commit. Unique source posting. Posted records immutable to runtime. |
| Money account | Display name, method, ledger account and opening entry | Each physical cash, bank, mobile or card settlement has explicit ledger mapping. |
| Payment / allocation | Method, reference, amount, currency, source obligation, intended money account, reporter and timestamp | Positive amount, capped allocation, per-source idempotency. Reported collection has clearing balance. |
| Actual receipt / observation | Independent verifier, method/account, gross, fees, net, currency, value date, reference, evidence | Verification is separate from clerk reporting. Track unallocated amounts. |
| Statement import / row | Original private evidence and digest, importer, mapping, preview/commit state, source row, normalised date/reference/amount | Stable import identity, row-level duplicate and ambiguity flags, confirm before matching. |
| Reconciliation session / match / exception | Scope, account, window, expected, observed, reasoned differences, links and allocated amounts | Constrain matched amount to remaining receipt and obligation; preserve resolution history. |
| Shift | Clerk, account, opening/closing time, float, expected/physical cash, signed variance and sign-off | Prevent prohibited overlapping active shifts. Index tenant, clerk and state. |
| Credit obligation / repayment | Customer or supplier, source, issue/due dates, approved amount, terms and payment allocations | Outstanding and aged balances reconcile to control accounts at as-of date. |
| Expense category / budget | Tenant-defined label, behaviour, treatment, month, currency and budget amount | Unique category/month budget. Actual and budget have common treatment and reporting scope. |
| Expense | Reference, category, description, amount/currency, incurred date, covered dates, responsible person, counterparty, account, status and evidence | Preserve posted recognition. Separate payment/obligation state and source links. |
| Claim / review / posting | Employee, locked submission, reason, source of funds, method, links, evidence, review decisions, approved amount and expense link | One posting per claim. Ensure approved amount bounded by claim. Audit partial/rejected decisions. |
| Reimbursement | Linked employee obligation, money account, actor, amount and source reference | Lock outstanding balance. Bound settlement by unpaid amount. |
| Period / close event | Tenant, start/end, state, exceptions, override approvals, close/reopen actor/reason/time and snapshot | Serialise closing against writers. Preserve prior snapshots and posting dates. |
| Stock cycle / allocation | Product/location, bounds, opening/closing quantities/values, allocation basis and weights | Prevent overlapping exclusive cycles. Sum allocations within the original expensed amount. |
| Recurring template / draft | Rule, category, amount, counterparty, covered period and occurrence | Unique template/occurrence. Generated draft needs approval/recognition. |
| Report snapshot | Scope, cut-off, currency, timezone, generation actor/time, parameters/assumptions and source revision | Preserve issued reports across authorised reopen or adjustment. |

## Evidence, communication and system records

| Logical record | Principal fields and links | Constraints or access path |
| --- | --- | --- |
| Investigation / message | Transaction reference, assignment, state, priority, dates, resolution, author, message body and evidence | Tenant plus assignment authorisation, append-only replies, authorised state transitions. |
| Evidence | Parent source, uploader, tenant, content digest, media type, size, bounded private bytes and timestamp | Content validation and re-encoding before storage. Check parent authority on every download. |
| Notification / preference | Business event, recipient, category, severity, read time and scoped link | Unique event/recipient key; index recipient, unread and creation time. |
| Outbox / delivery | Event, channel, attempt count, earliest retry, lease, delivery status and sanitised failure | Transactional with source, bounded retries, duplicate suppression. Optional push subscriptions use private tenant/user-scoped storage. |
| Audit event | Actor, business, action, object and posting references, timestamp, request ID and sanitised context | Immutable to ordinary role. Index tenant/time and resource. No credentials or full financial payloads in application logs. |
| Idempotency | Business, actor, operation, key, normalised payload digest, committed response/reference and creation time | Unique scoped command key. Return only to authorised actor/scope. Reject same key with different content. |

## Physical controls and verification

After ledger 0010, stock receipts retain both the net purchase cost and original invoice discount. Sale lines retain their original price and fixed discount. Reconciliation 0008 records each receipt allocation revision and its optional immutable reversal. Reconciliation 0009 links a supplier return to one purchase invoice and stock adjustment. Its credit note allocates value between the payable and the supplier receivable. A supplier refund links to the return and receiving money account. Returns 0005 records the customer debt offset on each sale return. PostgreSQL checks the outstanding debt, independently matched receipts and cumulative refunds. Expenses 0007 seals acquisition charges when the source receipt posts.

The migration owner controls schemas, functions and triggers. The application role has narrowly scoped read/insert/update privileges for required operations. Keep immutable journals, lines, audit events and posted financial sources protected from edits, deletes and truncation. Use append-only correction and reversal commands. Initial tests must exercise direct DML with the intended runtime role as well as normal HTTP endpoints.

Index high-frequency queries with the tenant key followed by the fields used for scope, ordering and keyset/page lookup. Verify query plans and p95 with realistic synthetic cardinalities. Rebuild balances from immutable movements and reconcile them to the ledger after a restore.
