# API contract

Purchase input accepts the original cost and optional fixed `purchase_discount`. The receipt register returns net purchase cost and the recorded discount. A sale line accepts an optional fixed `discount` from a member holding the discounts grant. Posted sale lines contain the original price, discount and net total.

Authorised stock and reconciliation staff post a supplier credit note at `POST /api/v1/reconciliation/supplier-returns/` with the purchase invoice, base quantity, agreed credit, reason and reference. Reconciliation staff can read the paginated register at the same path and record money actually received at `POST /api/v1/reconciliation/supplier-refunds/`. Customer return rows include `credit_offset` and the outstanding cash refund. Both groups of commands require the usual tenant session, CSRF token, idempotency key and recent authentication.

The application uses same-origin Django sessions under `/api/v1`. The HTTP method and trailing slash are significant. Machine-readable request bodies, headers and response fields are checked into the [OpenAPI document](../backend/config/openapi.json). Executed coverage is recorded in [test results](TEST_RESULTS.md).

## Shared HTTP behaviour

Read `GET /api/v1/auth/session` before the first unsafe request. Send same-origin cookies and the current `csrftoken` value in `X-CSRFToken` for every POST, including login and logout. Responses containing private data require `Cache-Control: no-store`. Serialize amounts, quantities and prices as strings. Confirmed timestamps use ISO 8601 UTC and business dates use YYYY-MM-DD. High-risk commands require recent authentication. Session and permissions always take precedence over a supplied identifier.

Financial writes use a client-generated UUID in `Idempotency-Key`. Reuse the same key and business intent after a lost response, within the same authorised scope. A changed payload with the same key is a conflict. A sale status read uses the original key. A price-version conflict requires showing the new price and obtaining confirmation before a new submission. Preserve one key throughout the pending operation.

## Identity endpoints

| Method and path after /api/v1 | Input | Result |
| --- | --- | --- |
| GET auth/session | Cookie | Authentication state, user, active business, role and grants when authorised. Sets CSRF cookie. |
| POST auth/login | email, password, optional code | Authenticated session or MFA challenge. First privileged enrolment provides a setup secret. Confirm code and store single-use recovery codes privately. |
| POST auth/logout | Empty object | Session termination. Purge role-sensitive client state. |
| POST auth/reauth | password, optional code | Fresh proof for sensitive operations. |
| POST auth/recover | email, recovery_code, new_password and current TOTP when enrolled | Audited password reset using a single-use recovery code. |
| POST auth/authenticator | password and proof to begin, then new_code to confirm | New authenticator enrolment and replacement recovery codes, existing sessions invalidated. |
| POST auth/invitations | email, role | Bounded invitation token and expiry. |
| POST auth/register | token, name, password | Pending membership. |
| GET auth/members | Approved management session | Scoped member records, status and grants. |
| POST auth/members/{id} | status, optional permissions | Membership decision after authority checks. |

## Trading endpoints

| Method and path after /api/v1 | Input | Result |
| --- | --- | --- |
| GET products/ | Session | products array with ID, SKU, name, unit, price, price_version, quantity_precision, tracks_stock, available. |
| POST products/ | sku, name, unit, price, optional quantity_precision and tracks_stock | Scoped product and initial price version. |
| POST prices/ | product_id, price and price_version | Confirmed new version with prior sales preserved. |
| GET stock-receipts/ | Inventory grant, limit and offset | Purchase references, quantity, costs and private document IDs. |
| POST stock-receipts/ | product_id, quantity, purchase_cost (total), optional landed_cost, kind = opening or purchase | Confirmed receipt reference after inventory and journal commit. |
| POST sales/ | items with product_id, quantity, price_version. payments with method, amount and optional reference. | Sale ID, business date, timestamp, total, lines and reported allocations. |
| GET sales/ | Optional limit and offset | Authorised sale receipts. Employee scope is the current business date and own sales. |
| GET sales/status/{key}/ | Original UUID and authenticated session | Confirmed sale or scoped unknown-key response. |
| GET dashboard/ | Session | Business date, currency, today's scoped sales count, revenue, recent sales and products. Financial-authorised users may receive COGS, gross profit and inventory value. |
| GET journals/ | Financial reports authority | Scoped journal headers and balanced lines. |

The implemented payment methods in the first slice are cash, mobile money, bank and card. A reported payment remains pending independent verification.

Claims, investigations, purchase receipts and official expenses accept a single document through `POST evidence/`. Supply exactly one of `claim_id`, `investigation_id`, `receipt_id` or `expense_id` with the file. Downloads enforce the current parent permission.

`GET reconciliation/matches/` returns dated, paginated allocations with reversal history. `POST reconciliation/matches/reverse/` accepts an allocation ID in `match_id` and a reason. Corrections require recent authentication plus reconcile and corrections grants. A new match uses its own idempotency key. `POST notifications/reminders/` accepts an empty object and refreshes this business's due drafts and notices.

## Business workflows

| Module | Write and read sequences |
| --- | --- |
| Customer credit | Approve a limit and terms through `customers/`. Include customer_id in `sales/` when reported payments cover only part of the sale. `credit/obligations/` shows balances and due dates. `credit/repayments/` reports a collection requiring independent reconciliation. |
| Corrections | Use a recent authorised session and `corrections/` for a supported undelivered-quantity correction. Include source sale, product, correct delivered quantity and reason. Keep original receipt available. |
| Expenses | Create categories with `expense-categories/`. Submit to `claims/`, review through `claim-decisions/` and recognise an approved amount through `expenses/`. `reimbursements/` settles the personal obligation. `budgets/` and `recurring/` cover budgets and draft schedules. |
| Money and suppliers | `reconciliation/` uses a date-bounded reporting scope. Its accounts, receipts, matches, transfers, counts, documented timing, supplier invoices/payments and shifts commands operate against explicit records. Physical counts and independently observed collections each have their own source. |
| Statements | POST `reconciliation/statements/preview/` with account ID, UTF-8 CSV and header mapping. Inspect every row's status. Confirm the preview by import ID. Matching independent receipts to reported payments is a separate authorised action. |
| Investigations and evidence | Open and assign a case through `investigations/`. Use its ID for protected messages and status changes. POST multipart JPEG/PNG to `evidence/` with exactly one case or claim parent. Each evidence download checks parent access and returns a sanitised JPEG. |
| Notifications | `notifications/` returns recipient-scoped events, unread count and authorised module links. Explicit read state and category preferences are stored per member. |

## Release contract still requiring independent checks

- Paginate lists with deterministic order and an explicit next-page indicator. Return a correlation ID for requests and consistent structured, field-level validation errors. Suppress traceback, SQL and private identifiers in errors.
- Protect every write and read, including retries, exports, scoped attachments, account changes and historical exceptions, with membership and explicit capability checks. Include object constraints and original request status on sensitive write replays.
- Keep the published path, field and permission contracts aligned with each migration and module change, including reporting, exports, financial periods and cycles. Check direct URLs and client navigation under each role.
- Verify status semantics for validation (400), unauthorised or forbidden access (401/403), missing or out-of-scope resource (404), stale price/idempotency conflict (409) and throttling (429). Return a useful retry interval for throttled users.
- Health endpoints live outside the versioned API. `/health/live` reports process liveness. `/health/ready` verifies application readiness and database connectivity without exposing internal metadata.
