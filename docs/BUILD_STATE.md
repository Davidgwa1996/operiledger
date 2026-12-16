## Candidate registration and interface update — pending execution

A guarded source patch adds a public introduction, redesigned sign-in, owner signup with local private code or opt-in hosted email, TOTP enrolment, new-business setup links and six regression tests. No migrations or financial logic changed. Local integrated tests have not been rerun; do not promote this checkpoint to a verified release. See [registration release notes](REGISTRATION_RELEASE.md).

# Development checkpoint

## 4 December 2026, 19:57 UTC · Local preview running

**LOCAL PREVIEW READY** at http://localhost:18000/. The Windows stop and start scripts completed on the final application. The compiled entry page, JavaScript, stylesheet, PWA manifest, anonymous session and PostgreSQL readiness check passed. The same fictional sale `5464c9ea-61d7-4d43-be17-db2910b81c72` retained its KES 180,000 total. All nine ledger controls reported zero discrepancies after restart. Both demo accounts await private activation. The app and persistent database were left running.

The final checks recorded 79 PostgreSQL tests, 12 React component tests and 3 Chromium workflows passing. The encrypted restore took 105.5 seconds. Four cashiers confirmed 100 sales with 1,560.5 ms p95. The private working tree is based on 34c30a6. Next gates are physical installation and accessibility checks, independent financial and security review, approval for the private source push and Railway staging, and hosted HTTPS, persistence, off-platform recovery and cost validation. See the [release checklist](RELEASE_CHECKLIST.md).

## 4 December 2026 · Verified correction interface and deployment configuration

The shared sale form now supports linked wrong-product replacements with multiple items and split payments, preserves a correction's payload and key on retry, and records the reason. Chromium restored the original 100 litres, posted the two replacement services, checked both tenders and confirmed the source receipt remained voided. All three Chromium tests passed in 59.9 seconds. All 12 React component tests passed in 8.78 seconds, including a lost response after a replacement.

The local two-service Railway declaration builds the Dockerfile, pins the provider's PostgreSQL 16 image by digest and uses a separate restricted runtime connection. TypeScript and a network-disabled evaluation using the real SDK passed. Backend, frontend and infrastructure dependency audits reported no known advisories. The app and database are running locally. The hosted plan, independent reviews, physical installation and explicit release approval remain open. See [executed evidence](TEST_RESULTS.md) and the [deployment guide](DEPLOYMENT.md).

## 4 December 2026 · Sealed acquisition costs and financial recovery

The final backend snapshot passed **79 PostgreSQL tests in 211.96 seconds**. PostgreSQL now rejects appending acquisition charges after the original receipt posts. Generated sequences checked all nine controls after each committed purchase, sale, expense, receipt, allocation and reversal. Both sides of the daylight-saving transition are covered. The restricted database role test, API route inventory, production Django checks and migration consistency checks passed.

The encrypted local recovery drill passed in **105.5 seconds**. The restored fixture retained the purchase discount, supplier credit, credit-sale return, MFA, permissions, messages, document bytes and allocation history. The persistent development preview passed all nine ledger checks independently. Both fictional logins still awaited private activation. The Windows readiness script now checks the actual JavaScript, stylesheet, manifest, React page, database and anonymous session. The separate Vite dev proxy follows the configured local port.

## 4 December 2026 · Concurrent price and claim decisions

The integrated verification image passed 77 PostgreSQL tests in 188.95 seconds. Two connections approved one claim with different idempotency keys. One expense was posted and the second command received a conflict. A concurrently submitted sale either retained the displayed price or received a conflict and required reconfirmation. The image included customer and supplier credit notes, sales discounts, purchase discounts and the existing financial and access tests. The next verification adds a database guard for late acquisition charges and checks every committed step of generated payment and reversal sequences.

## 4 December 2026 · Discounts and credit notes

Landed purchases retain the invoice discount, net buying cost and separate acquisition charges. Authorised sales discounts retain the original selling price. A customer return on credit reduces the unpaid debt first. An independently verified collection can fund the remaining cash refund. A supplier credit note removes returned stock at its carrying value, settles the invoice and tracks any separate receivable until a refund arrives. Migrations are ledger 0010, reconciliation 0009 and returns 0005.

Four focused PostgreSQL tests passed in 52.74 seconds, including the KES 60 part-paid return, the KES 80 purchase-return variance, repayment limits, independent verification and the financial control tie-out. The tests emitted two static-directory warnings on the development source mount. The integrated image, Chromium supplier workflow and two additional concurrent posting tests are running at this checkpoint.

## 4 December 2026 · Reconciliation and preview validated

Reconciliation migration 0008, official document evidence, secure demo activation and the updated management dashboard passed 72 PostgreSQL tests in 134.27 s. Three Chromium tests passed in 1.8 minutes, including recording, reversing and reapplying a receipt allocation. The owner and employee completed their browser workflows with no unexpected HTTP or console errors. Eleven frontend component tests passed serially. A separate run under concurrent builds timed out in the settings test before the successful rerun.

The synthetic encrypted dump restored in 116.7 s. Nine control checks reported zero discrepancies. The restored tenant retained the reversed and replacement allocations, MFA, permissions, communication and encrypted evidence. The Windows start/stop scripts preserved the same fictional sale ID and KES 180,000 amount across a full app/database restart. HTTP readiness returned at http://localhost:18000/.

Next milestone under development: capture original invoice discounts, support authorised sales discounts and link supplier returns and refunds to the payable and stock registers.

## 4 December 2026 · Evidence, reconciliation and browser corrections

Purchase receipts and posted expenses now accept private evidence through the same authorised, encrypted document service used by claims. An isolated test exposed a Django foreign-key type error in the expense list. Chromium exposed an empty acquisition charge list rounding error and protected dashboard requests continuing during sign-out. Corrected all three paths and retained the failing assertions.

Receipt allocations now support an immutable, independently authorised reversal in the current open period, followed by a new allocation. The original receipt, journal, actor, reason and earlier reporting period are preserved. New supplier and customer overdue notices reuse the outstanding-balance calculation. The owner dashboard checks once per business day and a management command can run unattended.

At this checkpoint the frontend classification and existing component suite passed 11 tests. TypeScript compilation and the pinned dependency audits passed. The full backend and browser suites are rerunning against these changes. Check the newest entry before using a historical result for release.

## 4 December 2026 · Financial reporting checkpoint

The isolated PostgreSQL run reproduced two errors. Later voids removed earlier reported payments, and returned stock inflated cycle gains. Applied business-date cutoffs to voids and tender changes, posted return effects to their actual cycle and included the carrying cost of damaged returns in cycle losses. The report summary and owner dashboard now show period profit, as-of receivables, supplier invoice ageing, verified collections and live work queues. Updated stock intake to preserve itemised acquisition costs and added a purchasing unit-cost register.

`docker compose run --rm --build verify python -m pytest -q --tb=short` passed **69 tests in 161.48 seconds** on the reporting snapshot. The demo test tied the KES 13,000 operating profit to the journal and KES 1,395,000 diesel valuation, and reran the seed without doubling transactions. Chromium validation was running at this checkpoint. Subsequent changes to evidence sources and the ledger verification command need their own final run.

## 4 December 2026 · Local preview recovered

The previous source checkpoint ended at returns migration 0004 and the settings UI. A subsequent interrupted session restarted Compose. Inspection found the app on port 18000 with its persistent development database, and a separate healthy PostgreSQL test service. Git still contains only the original specification commit; the application is in the working tree.

Recovered the missing Windows start, stop and readiness scripts. Added `seed_demo` for the local development database. It posts a fictional fuel delivery, sale, independent collection, maintenance expense and employee claim through the normal services. One-time private activation allows the operator to choose each password and enrol the owner's authenticator. `docker compose up -d --build --wait app`, `docker compose exec -T app python manage.py seed_demo` and the new `scripts/check-local.ps1` all succeeded. The public entry point and anonymous session responded at http://localhost:18000/.

Next milestone: tie the owner overview to period financial statements and source registers, exercise the KES 13,000 profit case and the access workflows in Chromium, and rerun the integrated checks. The earlier 67-test result belongs to the previous snapshot.

## 4 December 2026 · Integrated void/settings recovery and full verification

All 67 backend PostgreSQL tests, 10 frontend Vitest component tests, 2 Playwright Chromium E2E tests, `ruff`, ESLint, TypeScript `tsc --noEmit`, `makemigrations --check`, Django `--deploy` checks, `pip-audit`, `npm audit`, production Docker build, and the `69.3s` encrypted backup/restore drill passed on the frozen current snapshot.

Key changes recovered and verified:
- Added `returns/migrations/0004_void_integrity.py` (PostgreSQL `ol_adjustment_direction` update for `sale_void`, tenant FKs and immutability triggers on `SaleVoid`/`TenderChange`/`VoidRestock`, and `treasury_independent_match` trigger alignment with `TenderChange` and `SaleVoid`).
- Aligned dashboard, reconciliation, expected cash, stock cycle summaries, and `session_document` (`has_logo`) with voided sales, tender changes, and logo presence.
- Documented the 6 new routes in `backend/config/openapi.json` and wired `/settings` (`BusinessSettings`), large-sale alert thresholds, sale voids, and tender changes into the frontend UI.
- Production release remains **blocked** pending operator approval to push to GitHub, deploy to Railway, validate on physical devices, and record owner/accountant sign-off.

## 4 December 2026 · Recovery and performance

Synthetic restore acceptance Z passed in 97.7 seconds, including permissions, decrypted evidence and communication. Four local cashiers posted 100 distinct sales with a 1575.3 ms p95. All eight component tests passed when run serially. The new catalog, returns and expense-review code is undergoing integrated verification.

## 4 December 2026 · Server checkpoint after resumption

A fixed container snapshot superseded the interrupted mixed-source run. Its full PostgreSQL suite passed 52 tests in 124.58 seconds. Source work after that snapshot includes catalog conversions, official stock adjustments, returns, claim decisions and management indicators. Ledger 0009 and returns 0001 were generated. A wider snapshot run, restoration with private evidence, a concurrent sale benchmark and restricted runtime privilege validation are the next gates. See [current project progress](../PROJECT_PROGRESS.md).

## 4 December 2026, 12:38 UTC

The first end-to-end milestone passed on an isolated PostgreSQL 16.15 service. Desktop Chromium covered owner MFA, product creation and a 10,000-litre receipt. Mobile Chromium covered the employee sale, recovery after a lost HTTP response, owner and employee visibility, expected balances and a balanced journal. A separate PostgreSQL race used two logged-in cashiers and confirmed that only one could consume the last stock. Both checks use synthetic businesses. The application passed live and ready probes on http://localhost:18000. Port 8000 was in use by another local service. Fresh checkouts default to 8000.

Phase 5 financial checks covered opening balances, weighted average, fixed historical prices, split tenders, same-key payload conflicts, database immutability and tenant isolation. Phase 6 now supports official expenses, immutable claims, review, posting, reimbursement, budgets and recurring drafts. The expense tests verified operating profit of KES 13,000 after landed costs, separate approval/posting, partial reimbursements and draft-only recurrence. Remaining expense work includes evidence and allocation workflows. Phase 7 is in development. The full production release remains blocked.

## 4 December 2026, 12:23 UTC

Phases 0–1 completed locally. GitHub reported the upstream is private. The architecture, ERD, data dictionary, API and permission design and financial rules are in docs. `py scripts/check_trace.py` passed for 47 sections and 26 financial acceptance cases.

Phase 2 produced separate Python and frontend locks, a development tool image, separate Django settings and an isolated PostgreSQL 16 test service. Initial Django migrations generated for accounts, business and ledger. Django system checks returned zero issues. The first 14 account security tests passed against PostgreSQL. The frontend dependency audit and Python runtime advisory check reported zero known vulnerabilities. Full-stack build, browser and financial posting gates are outstanding at this checkpoint.

Next checkpoint: exercise deferred database guards, run the concurrency and idempotency cases, build the same-origin app and execute the real browser workflow. Detailed command evidence is in [TEST_RESULTS.md](TEST_RESULTS.md).

### Initial phase-one baseline

Working baseline for 4 December 2026. Release is **blocked**. The workspace started with the master specification, agent instructions and Git metadata. No application test or deployment had been demonstrated at the Phase 1 design checkpoint.

| Phase | Evidence at this checkpoint | Next gate |
| --- | --- | --- |
| 0 | Read AGENTS.md and all 47 sections of the master. Local Git worktree detected. | Verify tool versions, Docker engine availability and private upstream status. |
| 1 | Architecture, ERD, database dictionary, permission policy, accounting rules, API design and traceability matrix being established. | Validate source coverage and reconcile first-slice contract with code. |
| 2–5 | First application milestone pending verification. | Build isolated Compose app/db, migrate PostgreSQL, log in with an approved account, post a receipt and sale, and prove visibility, balance, retry and concurrency. |
| 6–12 | Mandatory modules and comprehensive acceptance suite await implementation and execution. | Follow the phase sequence and attach actual test evidence at each milestone. |
| 13–15 | Production actions and operational acceptance await the operator. | Explicit deployment approval, restore drill, device checks, owner acceptance and accountant review. |

Before resuming, inspect the worktree, matrix and test evidence. Record the exact command, execution time, runtime, outcome and remaining gaps when promoting a phase. A design document establishes a contract. Verification requires executing the relevant acceptance checks against that contract.

## 16 December 2026 — R8 public testing candidate

Passwordless fictional workspace entry and staff links added; existing ledger-based debt registers surfaced, and automotive catalog expanded. See [R8 public test release](R8_PUBLIC_TEST.md) for test boundary, limitations and executed source checks. Full isolated PostgreSQL and frontend validation, hosted acceptance and protected production rollout remain blocked pending execution; no hosting action performed.
