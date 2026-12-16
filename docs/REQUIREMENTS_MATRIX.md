# Requirements traceability matrix

## Current recovery evidence

### Phase status on 4 December 2026

| Phase | Local evidence | Remaining acceptance |
| --- | --- | --- |
| 0–1 · Recovery and design | Source baseline 34c30a6, existing working tree, 47 master sections and 26 acceptance cases identified. Architecture, database, API and permission documents are present. | Owner and accountant review of the business rules. |
| 2–3 · Runtime and data model | Pinned containers, persistent local PostgreSQL, isolated PostgreSQL tests, custom user, migrations, composite tenant keys and sealed financial journals. | Privilege review on the selected hosting environment. |
| 4 · Identity | Actual owner MFA, employee sessions, recovery and invitation replay, protected requests, immediate revocation and private first activation tested. | Owner takes custody of real credentials during authorised setup. |
| 5 · First working milestone | Chromium exercises product creation, purchase, cashier sale, owner journal, role restrictions and a lost response. Two PostgreSQL writers compete for the last stock. | Guided operator acceptance. |
| 6 · Expenses | Claims, approval, partial reimbursements, budgets, recurring drafts, evidence, allocation and concurrent posting tested locally. | Independent classification and allocation review. |
| 7 · Cash, credit and suppliers | Accounts, independent receipts, reversals, shifts, invoice credits, credit-sale returns, aged balances and matched statement import covered by synthetic tests. | Accountant review with the intended operating procedures. |
| 8 · Investigations and notifications | Assigned historical access, protected messages and evidence, due notices and failure of an external channel covered locally. | Hosted schedule and access review. |
| 9–10 · Operations and reporting | Owner and employee Chromium workflows, printed-report screen, KES 13,000 operating-profit tie-out, source registers, stock cycles and period cutoffs. | Physical-device usability, accessibility review and financial sign-off. |
| 11 · PWA | Chromium loaded the manifest and icons, installed the service worker, reconnected from offline and inspected the public-only cache. | Install and launch from physical Android and desktop devices over the approved HTTPS origin. |
| 12 · Quality | Executed suites, ledger controls, dependency scans, synthetic load and encrypted local restoration are in TEST_RESULTS. | Independent security, accessibility and accounting acceptance. |
| 13–14 · Hosting | Local production image and deploy checks pass. Private-network, secrets, migration-role and readiness instructions are documented. | Operator approval, hosted HTTPS, persistence, restore and measured costs. |
| 15 · Handover | Owner, employee, installation, outage, restore and local restart instructions exist. | Named custodians, training, owner and accountant approval before financial use. |

S13, S16, S20 and S24 have local stock-purchase discounts, authorised sales discounts, supplier credit notes and customer returns against credit sales. Four focused PostgreSQL checks passed in 52.74 s. The sale and purchase source documents retain their original prices. The independently verified part of each customer return controls how much cash can be refunded. See the latest [development checkpoint](BUILD_STATE.md).

The integrated backend passed 79 PostgreSQL tests in 211.96 seconds. The latest encrypted restoration recovered both credit notes in 105.5 seconds with all nine control checks clear. The local Windows restart retained the original fictional sale. Browser, frontend and command evidence is in the [test log](TEST_RESULTS.md).

| Requirement | Implementation and validation | Remaining gate |
| --- | --- | --- |
| S13, S14, S16, S25 · Documentary evidence | `investigations/evidence.py` checks the claim, investigation, purchase or official expense before upload and download. `investigations.0003` enforces exactly one same-tenant source. Inventory receipt history and the expense ledger expose links. | Real-device document handling and independent access review. |
| S20, S25, S26, S27 · Allocation corrections and overdue notices | `reconciliation.0008`, the Allocations view and `notifications/reminders.py` implement reasoned reversal, rematching and one notice per overdue obligation. The Chromium owner reversed and reapplied a receipt. | Hosted scheduling and operational acceptance. |
| S26, S31 · Wrong-product correction | Chromium replaced an undelivered stock sale with two services and split tender, retained the original voided receipt and restored the stock. The component test retried an interrupted correction with the same reason, body and key. | Operator acceptance of correction procedures. |
| S37, S38 · Controlled Railway configuration | `.railway/railway.ts` describes the private source, single web replica, restricted runtime connection, readiness check and version-matched PostgreSQL image. An offline evaluation and SDK type check passed. | Funded plan, private role provisioning, hosted tests and measured cost after approval. |
| S13, S17, S20, S23, S24, S29 · Costs and financial reporting | PostgreSQL historical and cycle tests and Chromium dashboard/report drilldowns tie to KES 25,000 gross profit, KES 13,000 operating profit and KES 1,395,000 closing diesel carrying value. | Independent financial review. |
| Recovery §§16–18, 26 · Start a local preview | Windows start, stop and readiness scripts checked the React entry, session and PostgreSQL on port 18000. The demo persisted across restart. Real sign-in and permissions were exercised with isolated browser fixtures. | Private operator activation of the preview logins and physical-device walkthrough. |

## Recovery validation · 4 December 2026

Acceptance Z passed the functional local restore drill with the encryption keys available. S39's operational backup retention, independent storage and deployed recovery acceptance remain open.

## Resumed verification · 4 December 2026

The frozen application revision passed its 52 PostgreSQL tests. Sections S14–S30 have local implementations and partial execution evidence. Cross-module acceptance, later inventory and return changes, field-key recovery, role grants, device installation and operational controls retain separate validation gates. See [executed checks](TEST_RESULTS.md).

The source is [OPERILEDGER_MASTER_PROMPT.md](../OPERILEDGER_MASTER_PROMPT.md). Each section link covers the entire original section, including its subordinate clauses. A source revision requires reviewing each affected row and test. Evidence targets name the check that closes the requirement.

**Production release is blocked.** The master-section status covers its full scope. Individual financial cases and phase evidence describe which local checks passed. Hosted deployment and independent off-platform recovery acceptance remain open. Use **PASS** for an executed and successful check, **FAIL** for a known missing or failed mandatory outcome and **NOT VERIFIED** for outstanding validation.

## Master sections

Phase 2 evidence on 4 December 2026: runtime tools, pinned locks, custom-user migrations and isolated test service exist. The initial accounts suite passed 14 PostgreSQL checks for sign-in, sessions, MFA, invitations, recovery and related access controls. Section outcomes below cover broader requirements. See [test results](TEST_RESULTS.md) for the exact commands and remaining validation.

| ID and source | Phase | Responsible area | Required outcome | Evidence target | Release status |
| --- | --- | --- | --- | --- | --- |
| [S01](../OPERILEDGER_MASTER_PROMPT.md#L7) | 0–15 | Checkpoint / QA | Repository implementation, source inspection, execution evidence and phase history | BUILD_STATE, TEST_RESULTS | NOT VERIFIED |
| [S02](../OPERILEDGER_MASTER_PROMPT.md#L31) | 1–12 | Business and UI | Fuel and service business fixtures, employee and management journeys | Catalog, stock, settlement and report acceptance | NOT VERIFIED |
| [S03](../OPERILEDGER_MASTER_PROMPT.md#L59) | 0–15 | Platform / financial / QA | Private source, two-service hosting, budget, installable browser UI, server policy, financial immutability, operator approvals and release gate | Platform, finance, recovery and approval records | NOT VERIFIED |
| [S04](../OPERILEDGER_MASTER_PROMPT.md#L85) | 2–12 | Platform | Pinned frontend/backend libraries, custom user before first migration, PostgreSQL version alignment, supported images, security, tests and two-service monolith | Lockfiles, CI, Compose build, deployment configuration | NOT VERIFIED |
| [S05](../OPERILEDGER_MASTER_PROMPT.md#L132) | 3–5 | Business / catalog | Tenant keys, original owner, validated configurable units/conversions, service/stock distinction, currency lock after posting, logo, category, timezone, schedules, locations and preferences | Two isolated businesses, mixed units and service sales | NOT VERIFIED |
| [S06](../OPERILEDGER_MASTER_PROMPT.md#L171) | 4–10 | Accounts | Original owner rights, explicit manager grants, employee field and temporal allowlists, exceptional unresolved personal claims/assignments | Permission list/detail, Q and R | NOT VERIFIED |
| [S07](../OPERILEDGER_MASTER_PROMPT.md#L245) | 4 | Accounts | Invitation lifecycle, owner bootstrap, statuses, session revocation, TOTP, single-use recovery codes, strong hashing, throttling and recent authentication | Identity state transitions and replay tests | PASS · PostgreSQL identity suite, bootstrap, recovery and Chromium owner MFA |
| [S08](../OPERILEDGER_MASTER_PROMPT.md#L273) | 9 | Frontend | Eight brand colours, original icons, animated charts, fuel tanks, navigation, tables/cards, themes, loading, validation, connectivity, reduced motion, WCAG 2.2 AA | Mobile and keyboard walkthroughs, reduced-motion and transaction-state tests | NOT VERIFIED |
| [S09](../OPERILEDGER_MASTER_PROMPT.md#L331) | 11 | PWA | Android/desktop manifest, maskable icons, same URL with role routing, HTTPS, safe shell updates, generic offline page and confidential-cache protection | Installed device tests and cache inspection | NOT VERIFIED |
| [S10](../OPERILEDGER_MASTER_PROMPT.md#L347) | 5/9 | Sales / UI | Employee day, active products, available quantity, today's additions and totals, single-product selection, payment preview, sale/claim actions, authoritative confirmation | First slice browser and API | PASS · desktop/mobile commerce workflow and employee visibility tests |
| [S11](../OPERILEDGER_MASTER_PROMPT.md#L374) | 5/7 | Sales / payments | Immutable multi-line receipt, price snapshots, discounts/taxes if supported, split/partial/credit, repayments, payment reference, actor and business date, branded print | B, H, N, P and W | NOT VERIFIED |
| [S12](../OPERILEDGER_MASTER_PROMPT.md#L394) | 5 | Catalog / inventory | SKU, barcode, active/archive, search, price history, adds/deductions/returns/losses, observed vs official stock, low stock and movement trail | A, B, M, O and P | NOT VERIFIED |
| [S13](../OPERILEDGER_MASTER_PROMPT.md#L420) | 5/6 | Purchases | Supplier documents, discounts, shared landed cost, unit compatibility, final cost before sale or validated later adjustment | C, O and late-cost tests | PASS · purchase, landed charge, discount, evidence, late-charge and weighted-average tests |
| [S14](../OPERILEDGER_MASTER_PROMPT.md#L446) | 6 | Expenses | Owner categories including specification defaults, behaviour, financial treatment, supporting evidence, obligations, recurring drafts and budgets | D, U, category and budget comparisons | NOT VERIFIED |
| [S15](../OPERILEDGER_MASTER_PROMPT.md#L485) | 6/10 | Expenses / reports | Calendar day, usage, sales value, direct and owner-defined allocations, residuals, overlapping scopes, unallocated overhead and allocation explanation | Allocation and cycle tests | NOT VERIFIED |
| [S16](../OPERILEDGER_MASTER_PROMPT.md#L505) | 6 | Claims | Employee-paid vs business-paid, locked submission, review, information requests, partial approval, posting once, linking existing expenses and reimbursement settlement | E, F and concurrent/partial settlement | NOT VERIFIED |
| [S17](../OPERILEDGER_MASTER_PROMPT.md#L538) | 3–10 | Financial services | Decimal sales, revenue, margins, profit levels, inventory and obligations, quantity/price scales, finite values, valuation residuals | A–D, G–J, O and generated invariant cases | NOT VERIFIED |
| [S18](../OPERILEDGER_MASTER_PROMPT.md#L586) | 3–10 | Ledger | Balanced double entry at commit, source identity, dates/reversals, clearing vs verified money, immutable history, trial balance and subledger agreements | Database-level rejection, A–J and control tie-outs | NOT VERIFIED |
| [S19](../OPERILEDGER_MASTER_PROMPT.md#L631) | 5/7 | Payments | Multiple money accounts, opening/in/out/transfers, full/partial/split, credit, refunds, external references and independent observation | G–J and W | NOT VERIFIED |
| [S20](../OPERILEDGER_MASTER_PROMPT.md#L647) | 7 | Reconciliation | Manual counts/receipts, mapped CSV preview-confirm, preserved evidence, duplicate/ambiguous/aggregated matching, fees and documented settlement window | G, J, V and duplicate import | NOT VERIFIED |
| [S21](../OPERILEDGER_MASTER_PROMPT.md#L687) | 7 | Shifts / credit | Shift opening, closing, duplicate control, sign-off, customer limits/approval/due dates/repayment, supplier history and aged balances | Cash shift handover, H and credit-ageing validation | NOT VERIFIED |
| [S22](../OPERILEDGER_MASTER_PROMPT.md#L701) | 8 | Investigations | Assigned historical case, protected evidence and replies, priority/due date, state lifecycle and authorised resolution | K plus unrelated-historical denial | PASS · historical investigation, assigned replies, resolution, access and encrypted evidence tests |
| [S23](../OPERILEDGER_MASTER_PROMPT.md#L721) | 9/10 | Dashboards | Scoped day/week/month/year/custom sales, inventory/cost, profit, collections and management workload with source drilldowns and unit-safe aggregates | Dashboard tie-outs, unavailable values and employee field tests | NOT VERIFIED |
| [S24](../OPERILEDGER_MASTER_PROMPT.md#L743) | 10 | Stock cycles | Open/close, exclusive product/location range, opening through closing stock/value, payments, allocations, discrepancies, tags and carry-forward | Overlap rejection and reports reconciliation | NOT VERIFIED |
| [S25](../OPERILEDGER_MASTER_PROMPT.md#L761) | 10 | Periods | UTC timestamps and business day, current/prior periods and cycles, unresolved work visibility, closing exceptions and override/reopen audit, preserved reports | L, T and DST | NOT VERIFIED |
| [S26](../OPERILEDGER_MASTER_PROMPT.md#L790) | 5/10 | Corrections | Linked reversals/replacements/current-period adjustments, original and effective dates, authority, reason, stock quality, refund caps and verified cash preservation | S, T, refunds and duplicate reversal | NOT VERIFIED |
| [S27](../OPERILEDGER_MASTER_PROMPT.md#L810) | 8 | Notifications | In-app notifications, severities, unread state and links, preferences, committed outbox, deduplication, bounded retries and delivery status | Y, suppressed duplicates and authorised deep links | NOT VERIFIED |
| [S28](../OPERILEDGER_MASTER_PROMPT.md#L836) | 6–10 | Deterministic analytics | Automatic postings, suggestions, warnings, stock depletion and break-even estimates, budgets, trends, cash/overdue summaries and explicit insufficient data | Deterministic rules with labelled assumptions and source fixtures | NOT VERIFIED |
| [S29](../OPERILEDGER_MASTER_PROMPT.md#L866) | 10 | Reports | Printable and CSV reports across sales, inventory, purchasing, expenses, claims, collections, credit, cycles, staff, investigations, audit and ledger and safe export metadata | Role/step-up, reconciliation, print and formula-injection tests | NOT VERIFIED |
| [S30](../OPERILEDGER_MASTER_PROMPT.md#L882) | 3–10 | Database | All enumerated business entities, keys, constraints, indexes, tenant-consistent foreign keys and isolated schema owner/runtime roles | Migration review, DATABASE.md, PostgreSQL constraint and role checks | NOT VERIFIED |
| [S31](../OPERILEDGER_MASTER_PROMPT.md#L896) | 3–8 | Command services | Atomic sale sequence, canonical locking, deduplication on sensitive writes, stale price reconfirmation and full rollback | M, N, P, X, concurrent prices/claims and different-payload conflict | PASS · commit constraints, competing cashiers and claim approvals, price conflict, replay and lost response |
| [S32](../OPERILEDGER_MASTER_PROMPT.md#L930) | 5/9/11 | Connectivity | Active five-second polling target, hidden-tab pause, retry backoff, last sync and authoritative status after uncertain submission | X, hidden/offline, fresh session and day change | NOT VERIFIED |
| [S33](../OPERILEDGER_MASTER_PROMPT.md#L954) | 4–12 | Security | Session/CSRF/CSP, validation, private media, no-store, role cache clearing, upload content checks, retention, sanitised logs and append-only audit | Account, evidence, cross-tenant, browser and DB-role checks | NOT VERIFIED |
| [S34](../OPERILEDGER_MASTER_PROMPT.md#L999) | 1–5 | API | Versioned REST, typed OpenAPI, same-origin session, field allowlists, pagination, decimal strings, ISO timestamps, correlation IDs and settings profiles | Schema/route parity, response contracts and error tests | NOT VERIFIED |
| [S35](../OPERILEDGER_MASTER_PROMPT.md#L1021) | 2–12 | Repository | Specified files, Django modules, migrations, frontend, infrastructure, documentation, environment and scripts | Repository manifest and build | NOT VERIFIED |
| [S36](../OPERILEDGER_MASTER_PROMPT.md#L1073) | 2–12 | Dev workflow | Compose app/db and working directory, migrate/bootstrap/verify/pytest, bounded notification command, recurring drafts, frontend scripts, CI permissions and scans | Execute command contract and collect logs | NOT VERIFIED |
| [S37](../OPERILEDGER_MASTER_PROMPT.md#L1114) | 2/13/14 | Hosting | Non-root multi-stage image, injected port, private PostgreSQL, separate migration/runtime access, HTTPS, fail-closed settings and health checks | Local image/role tests and authorised hosted checks | NOT VERIFIED |
| [S38](../OPERILEDGER_MASTER_PROMPT.md#L1148) | 12–14 | Performance / cost | One replica, bounded queries/storage, resource monitoring, actual p95 sale confirmation, measured itemised costs and usage alerts | Benchmark and hosted cost report | NOT VERIFIED |
| [S39](../OPERILEDGER_MASTER_PROMPT.md#L1172) | 12–15 | Recovery | Volume backups, encrypted authenticated off-platform export, isolated restore incl. evidence, RPO/RTO, compatible rollback, numbered outage receipts and responsibilities | Z, restore timings and incident walk-through | NOT VERIFIED |
| [S40](../OPERILEDGER_MASTER_PROMPT.md#L1200) | 5–14 | Acceptance | All financial acceptance cases A–Z below | Real isolated PostgreSQL and device/recovery evidence as applicable | PASS · local synthetic A–Z evidence below, including fresh encrypted restoration |
| [S41](../OPERILEDGER_MASTER_PROMPT.md#L1256) | 3–14 | Assurance | Additional numerical, accounting, security, concurrent, property, temporal, device and recovery tests below | Executed commands, versions, timestamps, counts and failures | NOT VERIFIED |
| [S42](../OPERILEDGER_MASTER_PROMPT.md#L1274) | 0–15 | Build management | Ordered phases and end-to-end login-to-receipt milestone | BUILD_STATE milestones and phase evidence | NOT VERIFIED |
| [S43](../OPERILEDGER_MASTER_PROMPT.md#L1314) | 5–15 | Release scope | All mandatory modules validated, optional integrations and advanced features gated by validation and affordability | Release checklist, roadmap and operator acceptance | NOT VERIFIED |
| [S44](../OPERILEDGER_MASTER_PROMPT.md#L1330) | 1–15 | Handover | Source, migrations, design docs, API, test/security evidence, Railway config, device guides, owner/employee/backup/cost/limitations/roadmap | Deliverable inventory below | NOT VERIFIED |
| [S45](../OPERILEDGER_MASTER_PROMPT.md#L1351) | 12–15 | Independent review | Test, scan, review, production settings, restore, measured versus estimated cost, owner and accountant acceptance | PASS/FAIL/NOT VERIFIED release report | NOT VERIFIED |
| [S46](../OPERILEDGER_MASTER_PROMPT.md#L1375) | 0–15 | Checkpoint | Inspect, test, correct, update matrix and checkpoint, log tests and continue | Dated evidence per phase | NOT VERIFIED |
| [S47](../OPERILEDGER_MASTER_PROMPT.md#L1398) | 1–15 | Application | End-to-end auditable sale, corrections, tenant permissions, explainable calculation, classifications and dashboard tie-outs | Release checklist and operational acceptance | NOT VERIFIED |

## Mandatory acceptance scenarios

Each scenario requires synthetic records and an isolated PostgreSQL database. Preserve the scope and expected values of the linked source case when recording results.

| Case | Expected observation | Result |
| --- | --- | --- |
| [A · Opening inventory](../OPERILEDGER_MASTER_PROMPT.md#L1204) | Add 10,000 litres at KSh 150. Expected stock 10,000 litres and inventory value KSh 1,500,000. | PASS · ledger/test_posting + Chromium |
| [B · Basic sale](../OPERILEDGER_MASTER_PROMPT.md#L1206) | Sell 100 litres at KSh 180. Expected remaining stock 9,900 litres, revenue KSh 18,000, cost of goods sold KSh 15,000 and gross profit KSh 3,000. | PASS · ledger/test_posting + Chromium |
| [C · Landed inventory costs](../OPERILEDGER_MASTER_PROMPT.md#L1208) | In an independent scenario, buy 10,000 litres for KSh 1,500,000 and add KSh 40,000 transport plus KSh 10,000 handling. Expected inventory value KSh 1,550,000 and landed unit cost KSh 155. Sell 1,000 litres at KSh 180. Expected revenue KSh 180,000, cost of goods sold KSh 155,000, gross profit KSh 25,000, remaining stock 9,000 litres and remaining value KSh 1,395,000. | PASS · expenses/test_expenses |
| [D · Operating expenses](../OPERILEDGER_MASTER_PROMPT.md#L1210) | Using Test C, add KSh 12,000 operating expenses. Expected operating profit KSh 13,000. Acquisition transport and handling must not be deducted twice. | PASS · expenses/test_expenses |
| [E · Employee expense claim](../OPERILEDGER_MASTER_PROMPT.md#L1212) | Submit KSh 500. Official expenses remain unchanged until approval and posting. Repeated posting must not duplicate the expense. | PASS · expenses/test_expenses |
| [F · Reimbursement](../OPERILEDGER_MASTER_PROMPT.md#L1214) | Reimburse an approved employee-paid KSh 500 expense. Settle the obligation without creating another expense. | PASS · expenses/test_expenses |
| [G · Payment discrepancy](../OPERILEDGER_MASTER_PROMPT.md#L1216) | Expected immediate collections KSh 180,000 and independently verified collections KSh 178,000. Expected unexplained shortfall KSh 2,000, assuming no legitimate timing differences. | PASS · reconciliation/test_reconciliation |
| [H · Credit sale](../OPERILEDGER_MASTER_PROMPT.md#L1218) | Revenue and receivables increase while verified cash remains unchanged. Valid outstanding credit is not automatically missing cash. | PASS · ledger/test_credit |
| [I · Internal transfer](../OPERILEDGER_MASTER_PROMPT.md#L1220) | Move KSh 10,000 from cash to bank. Cash decreases and bank increases by the same amount. Revenue and operating expenses remain unchanged. | PASS · reconciliation/test_reconciliation |
| [J · Cash reconciliation](../OPERILEDGER_MASTER_PROMPT.md#L1222) | Opening cash KSh 10,000, collected sales KSh 60,000 and cash expenditure KSh 5,000. Expected closing cash KSh 65,000. Physical cash KSh 63,000 produces negative variance of KSh 2,000. | PASS · reconciliation/test_reconciliation |
| [K · Investigation](../OPERILEDGER_MASTER_PROMPT.md#L1224) | Owner opens historical investigation, employee replies and original sale remains unchanged. Unrelated historical information remains inaccessible. | PASS · investigations/test_cases |
| [L · Daily reset](../OPERILEDGER_MASTER_PROMPT.md#L1226) | Advance to the next business day. Employee totals reset, stock carries forward and historical records remain preserved. | PASS · reports/test_controls |
| [M · Concurrent sales](../OPERILEDGER_MASTER_PROMPT.md#L1228) | With 100 litres available, two employees simultaneously sell 80 litres each. Only one sale succeeds. Remaining stock is 20 litres. | PASS · test_first_milestone |
| [N · Duplicate submission](../OPERILEDGER_MASTER_PROMPT.md#L1230) | Submit identical sale twice with the same idempotency key. Only one sale and inventory deduction occur. | PASS · test_first_milestone |
| [O · Weighted average](../OPERILEDGER_MASTER_PROMPT.md#L1232) | Buy 100 litres at KSh 150 and another 100 litres at KSh 170. Average cost is KSh 160. Sell 50 litres at KSh 180. Cost of goods sold is KSh 8,000 and gross profit KSh 1,000. | PASS · ledger/test_posting |
| [P · Price changes](../OPERILEDGER_MASTER_PROMPT.md#L1234) | Historical sales retain the original recorded prices after current prices change. | PASS · ledger/test_posting |
| [Q · Permissions](../OPERILEDGER_MASTER_PROMPT.md#L1236) | Employees cannot access buying costs, historical business reports, official expense ledgers, other employees' private claims, privileged stock additions or payment verification. | PASS · tests/test_acceptance_and_security |
| [R · Tenant isolation](../OPERILEDGER_MASTER_PROMPT.md#L1238) | Manipulated identifiers cannot expose another business's information. | PASS · ledger/test_posting |
| [S · Correction](../OPERILEDGER_MASTER_PROMPT.md#L1240) | Correct an erroneous sale of 100 litres to 80 litres. The adjustment restores 20 litres relative to the incorrect balance, adjusts financial postings correctly and preserves the original record. | PASS · ledger/test_corrections |
| [T · Period closing](../OPERILEDGER_MASTER_PROMPT.md#L1242) | Closed-period modifications are rejected. Reopening requires authority, reason and audit entry. | PASS · reports/test_controls |
| [U · Recurring expense](../OPERILEDGER_MASTER_PROMPT.md#L1244) | A monthly rent template generates a draft or reminder, not a falsely recorded payment. | PASS · expenses/test_expenses |
| [V · Statement matching](../OPERILEDGER_MASTER_PROMPT.md#L1246) | Duplicate external references are identified and ambiguous matches require confirmation. | PASS · reconciliation/test_reconciliation |
| [W · Split payment](../OPERILEDGER_MASTER_PROMPT.md#L1248) | A KSh 5,000 sale paid using KSh 3,000 cash and KSh 2,000 mobile money must have correctly allocated payments and zero customer-reported outstanding balance. Verified receipts remain subject to reconciliation. | PASS · ledger/test_posting |
| [X · Network interruption](../OPERILEDGER_MASTER_PROMPT.md#L1250) | Interrupt the connection during submission and retry with the same identifier. No duplicate transaction or false confirmation. | PASS · Chromium commerce |
| [Y · Notification failure](../OPERILEDGER_MASTER_PROMPT.md#L1252) | Simulate unavailable push or email. The committed financial transaction remains valid, in-app notification remains available and delivery status is recorded. | PASS · investigations/test_cases |
| [Z · Backup restoration](../OPERILEDGER_MASTER_PROMPT.md#L1254) | Restore database and attachments into an isolated environment. Verify inventory, financial records, permissions, communication and evidence. | PASS · scripts/recovery_drill.py |

## Additional §41 verification

| Group | Required checks | Result |
| --- | --- | --- |
| Numerical | Invalid quantity or scale, non-finite or negative amounts, upper precision bounds, zero revenue, currency rounding residuals and exact zero stock valuation | PASS · invalid-input cases, zero-revenue analytics, proportional cents and fully depleted stock checks. |
| Expense/cycle | Shared expense allocation, overlapping cycles, late acquisition costs, returns/refunds, partial reimbursements and duplicate statement imports | PASS · reports/test_controls, expenses/test_expenses, inventory/test_inventory, returns/test_returns and the duplicate-import test. |
| Identity & access | Immediate revocation, unauthorised privilege change, cross-tenant object relationships, invitation replay, MFA recovery replay, login throttling and CSRF | PASS · identity, restricted-role and tenant-isolation tests. |
| Privacy & files | Unauthorised evidence reads, historical leakage, upload bounds/content and spreadsheet formula injection | PASS · historical assignment, image-content and size limits, four evidence sources and CSV export tests. |
| Concurrency | Price update during preview, concurrent claim approval, different payload on reused key and response loss after commit | PASS · overlapping price/sale and claim decisions, conflicting replay and Chromium lost-response tests. |
| Control accounts | Journal balance, trial balance, inventory quantity/value vs control account, receivables, supplier payables and employee liabilities | PASS · nine independent control queries on the local and freshly restored databases. |
| Generated sequences | Generated purchases, sales, expenses, payments, reversals and balance checks at each committed operation | PASS · Hypothesis inventory tests and full ledger checks after each generated purchase, sale, expense, receipt, match and reversal. |
| Business time | Tenant local midnight, DST gap/fold, shift handover and aged obligations | Local midnight, DST gap/fold, independent shift signoff and as-of ageing tested. Physical handover procedure awaits operator acceptance. |
| Accessibility & installation | Small-screen layout, keyboard/focus, reduced motion, Android/desktop install, offline behaviour and confidential-cache protection | Chromium mobile viewport, keyboard entry, reduced-motion setting, offline and cache checks passed. Physical installation and independent accessibility acceptance are NOT VERIFIED. |
| Resilience | Application restart, PostgreSQL persistence and restoration of an independently stored encrypted backup | Local restart/persistence and isolated encrypted restoration passed. Independent archive custody, hosted backup scheduling and deployed recovery are NOT VERIFIED. |

## Required deliverables

| Deliverable | Target location | Verification |
| --- | --- | --- |
| Checkpoint and traceability | BUILD_STATE.md, REQUIREMENTS_MATRIX.md | Check all sections, A–Z, additional §41 checks and documented phase status. |
| Architecture, database, API, financial rules and permissions | ARCHITECTURE.md, DATABASE.md, API.md, FINANCIAL_RULES.md, PERMISSIONS.md | Compare with source, actual migrations, schemas, endpoints and posting tests. |
| Runtime, database and UI | backend/, frontend/, migrations, lockfiles and Dockerfile | Fresh local build and synthetic role-based lifecycle. |
| Reporting, animations, responsive and PWA | frontend/ and backend/apps/reports/ | Browser, accounting, accessibility, print and installation checks. |
| Security and test evidence | SECURITY.md, TEST_RESULTS.md | Executed tests and scans, environment, independent review and remaining failures. |
| Railway configuration and operations | DEPLOYMENT.md, Dockerfile and controlled scripts | Approval and hosted evidence in Phases 13–14. |
| Recovery, outage and rollback | BACKUP_RESTORE.md | Decrypt and restore into isolated PostgreSQL, tie out controls and establish recovery time. |
| Role and installation guides | OWNER_GUIDE.md, EMPLOYEE_GUIDE.md and Android/desktop instructions | Real-device and guided-workflow checks. |
| Operating-cost report | Cost baseline and dated usage in deployment documentation | Measured hosting, database, backup, traffic and tax where applicable. |
| Release, limitations and roadmap | RELEASE_CHECKLIST.md and BUILD_STATE.md | Mandatory failures and unknowns remain visible until signed off. |

## Optional scope

Advanced bank matching, live banking or M-PESA, Web Push, external email, complex retrospective costing, advanced forecasting, multi-branch transfers, manufacturing workflows, native apps, payroll, statutory tax integrations and subscriptions are future work unless separately verified. Manual reconciliation, in-app notifications and controlled current-period corrections remain mandatory.

### R8 test-only extension (16 December 2026)
| Item | Source implementation | Remaining evidence |
|---|---|---|
| Public fictional test entry and shared staff link | accounts/demo.py, access.py, DemoEntry.tsx | Execute test_public_demo.py, demo-entry.test.tsx and hosted multi-device test |
| Debtor / creditor navigation and selectors | Credit.tsx, Suppliers.tsx, Reconciliation.tsx | Complete existing credit, payables and browser acceptance suite |
| Automotive catalog suggestions | ProductPresets.ts, Operations.tsx | Confirm exact grades/packaging against full inventory source; run frontend and actual UX checks |
| Production protection | Default-off, explicit Railway environment guard, unusable guest passwords and tenant checks | Validate on isolated demo DB, disable switch before real records |
