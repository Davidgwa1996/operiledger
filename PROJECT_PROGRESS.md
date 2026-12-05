# OperiLedger project progress

## Recovered local preview · 4 December 2026

The active workstation preview is [OperiLedger on localhost](http://localhost:18000/). It serves the React application through Django and keeps the development database in its existing Docker volume. The prior source checkpoint ended at returns 0004 and the settings interface. Local implementation now includes ledger 0010, investigations 0003, reconciliation 0009, expenses 0007 and returns 0005. The working tree remains based on the original specification commit, 34c30a6.

The owner and employee workflows, KES 13,000 operating profit, matched receipts and reversals, evidence, purchase discounts, customer and supplier credit notes and same-key retries have local execution evidence. The integrated backend passed 79 PostgreSQL tests and the enriched encrypted restore completed in 105.5 seconds. Latest browser, component and release checks are recorded in the [test report](docs/TEST_RESULTS.md). The [checkpoint](docs/BUILD_STATE.md) and [requirements matrix](docs/REQUIREMENTS_MATRIX.md) identify the current release gates.

## Full integration, UI wiring, and void-integrity milestone · 4 December 2026

**Production release remains blocked pending operator approval for GitHub push, Railway deployment, physical device installation checks, and owner/accountant sign-off.**

### Completed in this milestone
- Fixed all 27 `ruff` lint issues (`backend/`), rebuilt `operiledger-tools:local` and `operiledger-verify:local` so `/app/scripts/roles.sql` is packaged, and updated `backend/config/openapi.json` to document `/business/profile/`, `/business/logo/`, `/business/locations/`, `/sale-voids/`, `/tender-changes/`, and `/notifications/thresholds/` plus `has_logo`, `voided`, and payment `id`/`revised_method`/`revised_reference` fields.
- Created `backend/apps/returns/migrations/0004_void_integrity.py` to allow `kind='sale_void'` in `ledger_stockadjustment`'s `ol_adjustment_direction` check constraint, enforce tenant composite foreign keys and `ol_immutable()` triggers on `returns_salevoid`, `returns_tenderchange`, and `returns_voidrestock`, and update the `treasury_independent_match` PostgreSQL trigger to honour `returns_tenderchange` and reject voided sales. Added `returns_*` tables to `REVOKE DELETE` in `scripts/roles.sql`.
- Integrated `SaleVoid` and `TenderChange` across `apps/ledger/views.py` (`dashboard` COGS, `sales_count`, and `quantities_sold`), `apps/sales/services.py` (`sale_data`), `apps/reconciliation/` (`queries.py`, `services.py`, `views.py`), `apps/reports/` (`controls.py`, `cycle_payments.py`, `views.py`), and `apps/notifications/services.py` (`EVENTS`), and added `has_logo` to `apps/accounts/views.py` (`session_document`).
- Wired `BusinessSettings` (`/settings`, `settings` permission, including large-sale alert threshold configuration via `/notifications/thresholds/`) into `frontend/src/App.tsx` and `Investigations.tsx`, and added void/tender-change actions and history tabs in `Operations.tsx`, `Returns.tsx`, and `SaleForm.tsx`.
- Added HTTP/DB acceptance and security tests in `backend/tests/test_acceptance_and_security.py` (Test Q employee permission boundaries, sale void + tender change + dashboard/reconciliation/cycle parity, currency lock, logo upload/sanitisation, large-sale threshold notification, CSV formula-injection escaping with step-up auth, zero inventory residual, and DST boundary) and frontend tests in `frontend/tests/settings.test.tsx`.

### Verified results (4 December 2026)
- `py scripts/check_trace.py` -> Verified 47 source sections and 26 financial acceptance links.
- `docker compose run --rm tools ruff check .` -> All checks passed.
- `docker compose run --rm tools python manage.py makemigrations --check --dry-run` -> No changes detected.
- `docker compose run --rm verify python -m pytest -q` -> **67 passed in 149.00s** against isolated PostgreSQL 16.
- `docker compose run --rm ... tools python manage.py check --deploy --fail-level WARNING` -> 0 issues.
- `docker run --rm operiledger-tools:local pip-audit --no-deps --disable-pip -r requirements-dev.txt` -> No known vulnerabilities found.
- Frontend container (`operiledger-web-checks`): `npm run lint` (0 errors), `npm run typecheck` (0 errors), `npm run test -- --maxWorkers=1` (**10 passed across 3 files**), `npm audit --audit-level=moderate` (0 vulnerabilities).
- Playwright Chromium (`docker compose -f compose.yaml -f compose.e2e.yaml run --rm --build browser`) -> **2 passed in 38.4s**.
- Production image (`docker build --target production -t operiledger-production-check .`) -> Built cleanly.
- Encrypted backup & restore drill (`py scripts/recovery_drill.py`) -> **Passed in 69.3s**, 0 discrepancies across all 9 control checks.

### Outstanding tasks and exact next step
- **Outstanding**: Phases 13–15 (GitHub push, Railway PostgreSQL & app deployment after explicit operator approval, hosted HTTPS/persistence/cost verification, physical Android/desktop PWA install validation, off-platform backup verification, and owner + accountant sign-off).
- **Exact next step**: Obtain operator review of the uncommitted local worktree and explicit approval before committing/pushing to GitHub or provisioning Railway services.

## Local recovery and load milestone · 4 December 2026

A fresh isolated database restored from the encrypted backup in a 97.7-second end-to-end drill. The recovered application decrypted evidence, authenticated the owner, enforced employee access and reconciled postings. Four synthetic cashiers confirmed 100 HTTP sales with p95 1575.3 ms. All eight component tests passed with one worker. The next gate is the integrated snapshot for returns, role grants and updated reports, followed by a rebuilt Chromium run.

## Fixed-snapshot checkpoint · 4 December 2026

The earlier mixed-source run has been superseded by a frozen container run. All 52 backend tests in that revision passed against isolated PostgreSQL in 124.58 seconds. Two test cache warnings arose from the non-root process. Frontend compilation and lint passed. The first component rerun timed out on the MFA case during parallel builds, with seven other tests passing. Independent rerun is in progress. The development dependency advisory scan returned zero known vulnerabilities.

The inventory and returns migrations have been generated through ledger 0009 and returns 0001. Preserve these migrations and the existing first sale. The next validation is the expanded suite including return guards, expense review, reporting, restored evidence and restricted runtime grants. Deployment and device acceptance remain open.

## Resume checkpoint · 4 December 2026

**Production release is blocked.** The repository and private remote already existed. Work continues on main in the local worktree. The application source is uncommitted. Keep the operator's local configuration intact.

| Workstream | Implemented and exercised | Outstanding at resume |
| --- | --- | --- |
| Foundation | Architecture, ERD, permissions, financial rules, 47-section trace and 26 acceptance oracles. Pinned Python 3.13/Django 5.2, React/TypeScript and PostgreSQL 16.15 containers. | Confirm current snapshot passes all checks. |
| Auth and first sale | 14 PostgreSQL account checks passed on baseline. Real Chromium owner MFA, opening receipt, mobile sale, lost-response recovery and journal visibility passed. Two-cashier PostgreSQL race passed. | Rerun browser and server checks after all subsequent changes. |
| Commerce and expenses | Weighted-average costing, price snapshots, split tenders, immutable journals, correction, credit and employee claim/reimbursement services. Initial 14 ledger tests passed. Four correction/expense tests passed. | Latest catalog and stock models require migrations and service integration. Verify supplier, statement and credit repayment updates together. |
| Operations | Reconciliation, investigations, encrypted evidence, in-app notifications, cycles, period control, allocations and report/export source exists. | Expanded suite at interruption had **20 failures, 30 passes**. One repeated error was an imported notification model changing during the run. Its migration is now on disk. Rerun from an immutable image and repair each remaining failure. |
| UI | Same-origin app returned 200 on port 18000. Six frontend tests passed at earlier revision. Dashboards, expenses, credit, shifts, investigations, reports and PWA sources exist. | Latest route wiring, unit/stock workflows, lint, production build, expanded UI tests and mobile review. |
| Recovery | Encrypted synthetic PostgreSQL dump restored into a fresh isolated database in 27.2 seconds. Counts, ledger totals, balances and encrypted MFA ciphertext compared successfully. | Exercise recovery with populated messages, evidence and a retained field key. Verify restricted runtime privileges and restore acceptance. |
| Release | CI workflow, multi-stage image, Railway preparation and operational guides in repository. | Independent review, full mandatory acceptance, explicit deployment approval, actual hosting/security/cost, physical-device and owner/accountant sign-off. |

**Exact next step.** Generate the pending ledger migration, add matching database guards, build a fixed source snapshot, and execute the full PostgreSQL suite. Investigate remaining failures individually before promoting their trace entries. Keep [build state](docs/BUILD_STATE.md), [test evidence](docs/TEST_RESULTS.md) and [requirements matrix](docs/REQUIREMENTS_MATRIX.md) current after each milestone.

The workstation uses http://localhost:18000 because another application occupies the default port. Only synthetic local data has been used.
