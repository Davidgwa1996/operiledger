# Application architecture and implementation plan

The initial deployment serves one business. The data model scopes each business record to its tenant from the first migration. A single Django process serves a React application and authenticated API from one origin. The business can start with fuel, KES and Africa/Nairobi. Units, currency, timezone, products, service stock tracking and accounting settings belong to the business.

## Deployment and trust boundaries

```mermaid
flowchart LR
    Browser["Android or desktop • React PWA"] -->|HTTPS session and CSRF| Web["Gunicorn + Django REST API"]
    Web -->|WhiteNoise| Assets["Versioned frontend assets"]
    Web --> Auth["Session, membership, MFA, object scope"]
    Auth --> Cmd["Business command services"]
    Auth --> Query["Role-specific read models"]
    Cmd -->|Atomic postings| DB[("Private PostgreSQL")]
    Query --> DB
    Job["Bounded management commands"] --> DB
    DB -->|Encrypted export through private connection| Backup["Operator-controlled backup storage"]
```

Build TypeScript and Vite assets during a multi-stage Docker build. The production runtime contains Python 3.13, Django 5.2 LTS, Gunicorn, runtime dependencies and compiled assets. Compose exposes the app on localhost:8000 and keeps PostgreSQL private. Railway uses an app service and a PostgreSQL service. The private migration role owns schema objects. The app uses restricted DML credentials. Restore and backup use separately controlled roles. Production PostgreSQL major-version alignment, resource usage and successful restoration require evidence before release.

## Responsibilities

| Boundary | Write responsibilities | Read responsibilities |
| --- | --- | --- |
| Accounts / business | Owner bootstrap, invitations, MFA, grants, membership and policy settings | Active membership, allowed operations, timezone, currency |
| Catalog / inventory | Unit conversions, effective prices, finalised stock receipts, movement and value | Product availability, price versions, on-hand stock and restricted valuation |
| Sales / payments | Idempotent multi-item sale, payment allocations, customer credit and settlement | Immutable receipts, clerk's current day, reported and verified collections |
| Ledger / audit | Balanced journal with tenant-consistent lines, reversal links, append-only audit | Trial balance, source history, reconciliation controls |
| Expenses / reconciliation | Classifications, claims, allocations, budgets, cashier counts, statement matching | Obligations, independent observations, documented differences |
| Investigations / notifications | Assigned cases, private evidence, message events, outbox and delivery attempts | Restricted conversation, in-app notification centre |
| Reports | Period closure snapshots and report generation | Posted records, drilldowns, aggregates scoped by currency, unit and period |
| Browser | Preview, validate, hold transient draft, submit and poll status | Display explicitly allowed response fields and confirmed operation state |

## First working milestone

1. Bootstrap the original owner with an interactive command, validate password strength, enrol MFA, issue one-time recovery codes and rotate the authenticated session. Approve an invited employee.
2. The owner creates an active product, sets a price and records opening quantity and inventory value. A receipt adds to any existing balance.
3. The employee requests today's product list. They enter a quantity, review the current selling price and submit one request with the same command key throughout retry.
4. A service authenticates, validates membership and permission, locks the idempotency slot and relevant records, checks period and preview version, calculates authoritative values, writes sale, inventory, financial, collection, audit and in-app events, then commits. A failed required write rolls the transaction back.
5. The employee receives a confirmed receipt after commit. The owner can inspect historical cost, gross profit, reportable payment and independently verified balances. A missing response can be recovered with an authorised status lookup.
6. Execute PostgreSQL tests for A, B, M and N plus role visibility, tenant isolation, rollback and stale previews. Exercise the browser flow and compare HTTP records to the database. Progress to Phase 6 after this gate.

## Entity relationship diagram

```mermaid
erDiagram
    USER ||--o{ MEMBERSHIP : holds
    BUSINESS ||--o{ MEMBERSHIP : authorises
    BUSINESS ||--o{ PRODUCT : owns
    PRODUCT ||--o{ PRICE : prices
    PRODUCT ||--o{ STOCK_MOVEMENT : moves
    RECEIPT ||--|{ RECEIPT_LINE : contains
    RECEIPT_LINE ||--|{ STOCK_MOVEMENT : supplies
    SALE ||--|{ SALE_LINE : contains
    PRODUCT ||--o{ SALE_LINE : identifies
    SALE ||--o{ PAYMENT_ALLOCATION : settles
    PAYMENT ||--o{ PAYMENT_ALLOCATION : distributes
    OBSERVED_RECEIPT ||--o{ MATCH : substantiates
    PAYMENT ||--o{ MATCH : reconciles
    CLAIM ||--o{ REIMBURSEMENT : settles
    EXPENSE ||--o{ ALLOCATION : assigns
    PERIOD ||--o{ JOURNAL : bounds
    JOURNAL ||--|{ JOURNAL_LINE : contains
    ACCOUNT ||--o{ JOURNAL_LINE : classifies
    CASE ||--o{ MESSAGE : contains
    MESSAGE ||--o{ EVIDENCE : supports
    EVENT ||--o{ DELIVERY_ATTEMPT : dispatches
```

The diagram uses logical entities. The [database dictionary](DATABASE.md) defines constraints, referential scope and supporting records.

## Phase gates

| Phase | Deliverable | Check before advancing |
| --- | --- | --- |
| 0 | Workspace, specification, tools, local Git and private upstream | Version inventory and repository status. Verify remote privacy with an authorised read operation. |
| 1 | Architecture, ERD, data dictionary, API, permissions, rules, trace | Every master section, mandatory scenario and release deliverable has an owner module and evidence target. |
| 2 | Django, strict TypeScript, Vite, Compose, private PostgreSQL and CI environment | Build, migrations, DB readiness, isolated test guard, frontend scripts and dependency locks. |
| 3 | Ledger, ownership roles, source uniqueness, DB constraints | Commit rejects an unbalanced or mutable posting, trial balance and subledger agreement. |
| 4 | Identity, approval, MFA and tenant policy | Revocation, invitation/recovery replay, CSRF, owner protection and field-scope tests. |
| 5 | Receipt, inventory, pricing, sale, reported payments and corrections | Complete first working milestone above. |
| 6 | Landed costs, expenses, claims, budgets, reimbursements | C–F and U, allocation residuals, duplicate and concurrent claim posting. |
| 7 | Money accounts, verified receipts, shifts, credit, imports and matching | G–J, V, W, duplicate file detection, fee/timing differences and partial settlement. |
| 8 | Investigations, secure messages, evidence and notifications | K and Y, assigned access, private downloads, committed outbox and bounded retries. |
| 9 | Employee and management operational UI, visualisations and animations | Real browser workflow, scoped source drilldowns, mobile, keyboard and reduced motion. |
| 10 | Period close, cycles, allocations, daily boundaries and reporting | L and T, overlap, DST, stock carry-forward, account reconciliations, safe CSV. |
| 11 | PWA shell, icons, safe updates, installation and connectivity | X, real install and offline checks, confidential-cache inspection. |
| 12 | Independent engineering, security and financial validation | Actual A–Z, additional tests, scans, production build and deployment checks, measured latency. |
| 13 | Operator-approved Railway app/database deployment | Explicit approval, private database, controlled migration, runtime role, liveness/readiness. |
| 14 | Hosted validation, restore and device acceptance | HTTPS, restart persistence, private data, installed devices, measured RPO/RTO and cost. |
| 15 | Business handover and release | Owner and employee guides, incident and outage procedures, accountant review and signed owner acceptance. |

Local safe development can continue while an external verification waits. A deferred verification stays open. The restricted production release gate includes every mandatory item in the [requirements matrix](REQUIREMENTS_MATRIX.md).
