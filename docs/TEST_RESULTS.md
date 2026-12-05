# Executed verification

## 4 December 2026 · Local recovery and financial verification

Windows PowerShell and Docker Desktop ran the local preview on IPv4 loopback, with separate PostgreSQL services for persistent development data and synthetic verification. The running application reported Python 3.13.18 and PostgreSQL 16.15. The locks specify Django 5.2.20, Psycopg 3.3.9, React 19.3.1, TypeScript 5.9.3, Vite 7.3.8, Vitest 4.1.12 and Playwright 1.65.2. The following financial and recovery results were available by 19:41 UTC.

| Actual command | Result |
| --- | --- |
| `docker compose run --rm --build verify python -m pytest -q --tb=short` | **79 passed in 211.96 s** on isolated PostgreSQL. Includes the 85-route API inventory, restricted runtime DB role, independent matching, repayments, returns, source evidence, price/approval races, late charges and generated transaction sequences. |
| `docker compose run --rm tools ruff check .` and `docker compose run --rm tools python manage.py makemigrations --check --dry-run` | Both exited 0. Ruff passed and Django found no model drift. |
| `docker compose run --rm -e DJANGO_SETTINGS_MODULE=config.settings.production -e DJANGO_ALLOWED_HOSTS=app.example.test,healthcheck.railway.app -e DJANGO_CSRF_TRUSTED_ORIGINS=https://app.example.test tools python manage.py check --deploy --fail-level WARNING` | Zero issues and zero silenced checks using synthetic HTTPS settings. |
| `docker compose exec -T app python manage.py verify_ledger` | All nine read-only checks returned zero discrepancies on the local preview after migration. |
| `py scripts/recovery_drill.py` | **105.5 s** to create, encrypt and restore a synthetic PostgreSQL dump into a new database and verify the result. Confirmed owner MFA, scoped access, messages, decrypted evidence, the prior and corrected allocations, purchase discount, customer debt credit and supplier credit note. All nine ledger checks returned zero discrepancies. |
| `docker compose -f compose.yaml -f compose.e2e.yaml run --rm --build -v ./frontend/test-results/browser-evidence:/work/evidence -e OPERILEDGER_E2E_EVIDENCE_DIR=/work/evidence browser` | **3 Chromium tests passed in 59.9 s** on the final interface. The owner approved the claim, recorded the KES 1,500 supplier credit and replaced a mistaken fuel sale with two services and a 75/25 split tender. The original remained voided and inventory value returned to KES 1,500,000. The independent financial scenario, mobile role restrictions, lost response and offline cache checks passed. |
| `docker run --rm operiledger-web-checks npm run test -- --maxWorkers=1` | **12 passed in 8.78 s**, four component test files. The replacement sale reused the original key, reason and payload after an interrupted response. |
| `docker run --rm operiledger-web-checks npm run lint`, `npm run typecheck` in the same image and `docker build --target production -t operiledger-production-check .` | ESLint, TypeScript, the Vite production bundle and the production image build succeeded. The image declares the dedicated non-root user. |
| `docker run --rm operiledger-tools:local pip-audit --no-deps --disable-pip -r requirements-dev.txt` and `npm audit --audit-level=moderate` on the frontend and Railway SDK locks | No known advisories were reported by the three scans. |
| `docker run --rm --network none -v ./.railway:/config:ro -w /config operiledger-web-checks npm run check` | Passed using SDK 3.20.3. Confirmed two declared resources, PostgreSQL 16 image/digest and data path, one web replica, readiness and the restricted connection reference. TypeScript also accepted the declaration offline. A first assertion incorrectly expected the SDK to serialise the reference as a string. It now checks the SDK's typed reference. No hosted plan or apply was run. |
| `py scripts/check_trace.py` | Verified 47 master sections and all 26 A–Z acceptance links. |
| `docker compose run --rm verify python -m tests.benchmark_sales` | On the final backend, four cashiers confirmed 100 synthetic HTTP sales through two Gunicorn workers, two threads each. Median **716.7 ms**, p95 **1,560.5 ms**, maximum **1,730.4 ms**. The final sale count and stock balance matched the workload. |

At 19:57 UTC, the final Windows stop/start retained diesel sale `5464c9ea-61d7-4d43-be17-db2910b81c72` at KES 180,000 and both demo accounts still awaited private activation. The readiness, React entry, compiled JavaScript and CSS, PWA manifest and anonymous session responded at http://localhost:18000/. Nine read-only ledger controls again found zero discrepancies. Chromium photographed the synthetic [employee view](../frontend/test-results/browser-evidence/employee-mobile.png), [owner view](../frontend/test-results/browser-evidence/owner-performance.png) and [financial report](../frontend/test-results/browser-evidence/profit-and-loss.png). These local evidence files are ignored by Git. Direct inspection of the operator's Edge session ended when Windows browser control could not establish its current URL.

The recovery work exposed a prior-period collection changed by a later void, an overstated stock-cycle gain after a return, an exception on empty acquisition charges, an expense-list query with incompatible field types and protected requests continuing during logout. The fixes and associated regressions were included in the passing runs. One component test timed out while competing builds ran during the previous checkpoint, and passed unchanged when rerun serially. The development source mount emitted WhiteNoise warnings about its absent staticfiles directory in focused tests. The integrated image contains the directory. Vite also reported a main bundle above 500 kB and dependency annotation warnings.

## 4 December 2026 · Full integrated snapshot after void-integrity and UI wiring

| Executed command | Result |
| --- | --- |
| `py scripts/check_trace.py` | Verified 47 source sections and 26 financial acceptance links. |
| `docker compose run --rm tools ruff check .` | Exit 0 (`All checks passed!`). |
| `docker compose run --rm tools python manage.py makemigrations --check --dry-run` | Exit 0 (`No changes detected`). |
| `docker compose run --rm verify python -m pytest -q` | **67 passed in 149.00s** against isolated PostgreSQL 16 (includes `test_runtime_role.py`, `test_platform.py`, and `tests/test_acceptance_and_security.py`). |
| `docker compose run --rm -e DJANGO_SETTINGS_MODULE=config.settings.production -e DJANGO_ALLOWED_HOSTS=app.example.test -e DJANGO_CSRF_TRUSTED_ORIGINS=https://app.example.test tools python manage.py check --deploy --fail-level WARNING` | Exit 0 (`System check identified no issues (0 silenced)`). |
| `docker run --rm operiledger-tools:local pip-audit --no-deps --disable-pip -r requirements-dev.txt` | Exit 0 (`No known vulnerabilities found`). |
| `docker build --target frontend -t operiledger-web-checks .` | Built cleanly (`tsc --noEmit && vite build`). |
| `docker run --rm operiledger-web-checks npm run lint` | Exit 0 (ESLint clean). |
| `docker run --rm operiledger-web-checks npm run typecheck` | Exit 0 (`tsc --noEmit` clean). |
| `docker run --rm operiledger-web-checks npm run test -- --maxWorkers=1` | **3 files, 10 tests passed** in 19.45s (`sale.test.tsx`, `settings.test.tsx`, `auth.test.tsx`). |
| `docker run --rm operiledger-web-checks npm audit --audit-level=moderate` | Exit 0 (`found 0 vulnerabilities`). |
| `docker compose -f compose.yaml -f compose.e2e.yaml run --rm --build browser` | **2 passed in 38.4s** in Playwright 1.65.2 Chromium. |
| `docker build --target production -t operiledger-production-check .` | Built restricted non-root production image cleanly. |
| `py scripts/recovery_drill.py` | **Passed in 69.3s**, 0 discrepancies across all 9 control checks, including `returns.0004_void_integrity`, MFA, permissions, evidence decryption, messages, and receipt match. |

## 4 December 2026 · Recovery and load evidence

| Executed command | Result |
| --- | --- |
| `py scripts/recovery_drill.py` | Passed in 97.7 s including seed, encrypted dump, restoration into a fresh isolated database, inventory/value comparison, independently verified cash receipt, retained field key, MFA, permissions, investigation reply, decrypted image and nine discrepancy checks. |
| `docker compose run --rm verify python -m tests.benchmark_sales` | Four concurrent cashier sessions, 25 HTTP posts each, two Gunicorn workers × two threads. 100 confirmed, exact count and stock verified. Median 1042.2 ms, p95 1575.3 ms, maximum 1862.2 ms. Local Docker Desktop with other verification work in progress. |
| `docker run --rm operiledger-web-checks npm run test -- --maxWorkers=1` | Eight tests passed in 34.40 s, retaining the 5000 ms per-test deadline and original MFA assertions. |

## 4 December 2026 · Frozen integration snapshot

`docker compose run --rm verify python -m pytest -q` passed 52 PostgreSQL tests in 124.58 seconds. Hypothesis used memory for its examples and pytest could not write its cache in the read-only application directory. The snapshot includes investigations, notifications, treasury, credit and report controls. Later source changes need their own run.

The frontend image compiled successfully and `npm run lint` exited 0. Under concurrent builds `npm run test` returned 7 passes and one 5000 ms timeout in the MFA flow. `pip-audit --no-deps --disable-pip -r requirements-dev.txt` found zero known advisories in the pinned packages.

## 4 December 2026, 12:38 UTC · First vertical slice

| Command | Result |
| --- | --- |
| `docker compose run --rm tools python -m pytest -q tests/test_first_milestone.py` | 1 passed in 16.42 s. Two authenticated employees raced to sell 80 of 100 litres. One request committed, its retry returned the original receipt, and 20 litres remained. |
| `docker compose run --rm tools python -m pytest -q apps/ledger/test_posting.py` | 14 passed in 6.26 s. Includes weighted average, segregated clearing, tenant keys, journal immutability and invalid quantities. |
| `docker compose run --rm tools python -m pytest -q` at the first phase-six checkpoint | 21 passed in 19.30 s. Includes identity, archive integrity, platform, posting race, landed cost with operating expense, claims and reimbursements, and recurring draft. Runs overlap. |
| `docker compose -f compose.yaml -f compose.e2e.yaml run --rm browser` | 2 passed in 14.7 s in Playwright 1.65.2 Chromium. Lost-response recovery, four-line journal, 403 on employee journal access, offline navigation and public-only worker cache verified. The first attempt hit a read-only browser results directory. After fixing that, a test locator needed correction. |
| `docker compose run --rm tools python manage.py migrate --noinput` and `makemigrations --check --dry-run` | Initial migrations and PostgreSQL guards applied. No drift at the baseline checkpoint. Subsequent expense migrations also applied. |
| `python manage.py check --deploy --fail-level WARNING` in tools with synthetic production settings | Zero issues. |
| `docker compose up --build -d app` and HTTP probes | TypeScript and Vite build passed, with a large main chunk warning. Host port 8000 was occupied. Selected local port 18000 and verified 200 responses on /, both health endpoints, session, manifest and worker. |

## 4 December 2026 · Local Windows workstation and Docker Desktop

At 12:23 UTC, `docker compose run --rm tools python -m pytest -q apps/accounts/tests` returned **14 passed** in 12.04 s. The test-only source bind mount lacked the empty staticfiles directory and WhiteNoise emitted 11 warnings. The run used generated accounts and the private PostgreSQL test service. `docker compose run --rm tools python manage.py check` reported zero issues. `pip-audit --disable-pip --no-deps -r requirements.txt` reported zero known vulnerabilities. `py scripts/check_trace.py` verified 47 sections and all A–Z source links.

| Phase | Actual command or check | Outcome |
| --- | --- | --- |
| 0 | `git status --short --branch` and read-only `gh repo view … --json visibility` | main tracks origin/main. GitHub reported PRIVATE. |
| 0 | `py -0p`, `docker info`, `docker compose version`, `code --version`, `node --version`, `npm --version` | Host Python 3.10/3.14, Docker 29.10.1, Compose 5.8.1, VS Code 1.142.0, Node 26.14.0, npm 11.21.3. Application uses the pinned container images. |
| 1 | `rg -c` on numbered source rows in the matrix | 47 rows. |
| 2 | `pip-compile` for both dependency inputs in the Python 3.13 image | Both locks generated. Django 5.2.20 and Psycopg 3.3.9 resolved. |
| 2 | `npm install --package-lock-only --no-fund` in Node 24 | Exit 0. npm audited 349 packages and reported zero known vulnerabilities at resolution. |
| 2 | `docker build --target tools -t operiledger-tools:local .` | Built the Python runtime and development tools. |
| 2 | `docker compose up -d test-db` | Started the dedicated synthetic PostgreSQL service. Database health check passed. |
| 2 | `py -3.14 scripts/init_local.py` and `git check-ignore .env` | Local secrets generated without printing values. Git confirms exclusion. The PowerShell script was blocked by the host execution policy. |
