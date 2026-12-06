# Consolidated OperiLedger release scope

Source baseline: OperiLedger_SOURCE_REVIEW.zip. Includes all seven later source updates (registration, email/UX, workspace/CI, recovery, roles/inventory, team invitations and removal) and the three separately reported manual source fixes. This is a cumulative source patch for the existing repository, not a new project or a database export.

## Requirements coverage and remaining verification

- Original 47 specification sections and 26 financial acceptance links: retained in OPERILEDGER_MASTER_PROMPT.md and docs/REQUIREMENTS_MATRIX.md. Traceability is not proof of implementation.
- Public landing page, photography support, responsive interface, Back/Home, role-based dashboards and navigation: retained. Photograph assets must be downloaded/reviewed separately if missing. No fabricated testimonials.
- Product presets, custom units, kg-per-bag conversion, initial reporting currency, inventory edit/price/archive/restore, stock adjustments: retained. Existing posted records retain their currency. Multi-currency settlement not implemented.
- Sales, purchases, landed costs, expenses, claims, refunds, credit notes, reconciliation, financial reports, automated stock and profit calculations: existing source and tests retained.
- Bank/mobile-money bookkeeping accounts, recorded receipts and internal transfers: retained. NOT live bank transfers or M-PESA payouts/collections. Provider onboarding, regulated payment integration, sandbox and settlement tests remain separate.
- Brevo email verification, copy/email invitations, co-owner/admin/employee grants, automatic verified acceptance, suspend/revoke, former staff history: retained. New invite requires an unused email; original owner alone can appoint/remove co-owners. Revocation is final, suspension is reversible.
- Local password-only mode is opt-in; email verification remains required. Production privileged MFA is retained. Local accounts created without a factor are not production credentials. Do not migrate demo accounts to production.
- PWA, private PostgreSQL, GitHub CI and Railway configuration, recovery isolation and atomic restore: retained. Hosted validation, real email delivery and backup restoration remain outstanding.
- Translations, audio guidance, barcode scanning UX, genuine testimonials, full multi-currency ledger and live payment rails are not certified/implemented by this consolidation. No claims of universal accessibility or zero defects.

## Required release gates

Run the installer with --apply then --verify; Run-validation.ps1 requires exact installed source hashes before running all tests. Back up the persistent database before starting or applying the accounts 0004 migration. Test with fictional businesses in local mode, real controlled inboxes, separate browser profiles. Verify owner/co-owner/admin permissions, employee sale, product edit/archive, revocation of active sessions, retained historical records and correct profit. Check all CI jobs for the pushed commit before staging on Railway. Production review, privacy/accessibility, accountant acceptance, real device testing and hosted backup/restore are still required.

## Known runtime limitation of this delivery

The packaging environment has no Docker/PostgreSQL runtime and cannot access npm registries. Source syntax, package hashes, installer behavior and mock recovery orchestration can be tested here; complete TypeScript checking, Django migrations, financial/runtime tests and browser tests must run in your existing environment.

## R2 correction

The Python lint failure SIM102 in `apps/accounts/invitations.py` was corrected by combining the nested conditions while retaining their short-circuit behavior. The local loopback exception, HTTPS requirement and trusted-origin allowlist are unchanged. Fourteen parameterized invitation-origin regression cases were added to the Django suite. The previous consolidated file hashes are accepted by the installer; the updated manifest verifies the corrected files. The local validation sequence checks Python lint before the frontend build. No database migrations, business logic, permission grants or previously required checks were removed. Full Ruff and dependency-backed runtime validation must still run in the target Docker environment.

## R3 API contract correction

R2 local runtime evidence: 112 backend tests passed, one failed (`config/test_platform.py::test_openapi_routes_resolve`). Five actual invitation routes were missing from OpenAPI. R3 documents their methods, payloads, response shapes, CSRF and access conditions, and aligns related registration and membership fields with existing handlers. No business code, migrations or security requirements are changed. The dependency-free source preflight compares 94 versioned API routes and 125 HTTP operations, checks required path parameters and response presence, and is run locally and in CI. It is tailored to this repository's literal Django URL declarations, including appended routes and handler factories; it is not a replacement for the existing real Django resolver test, which now runs early as well. Six contract unit tests and six recovery orchestration tests passed in the packaging environment. Actual Docker, full TypeScript/runtime, real email, CI and production validation remain necessary. This is a cumulative update: 69 files. Use the R3 installer and validation script together.

## R4 — account lifecycle and workspace usability

See `docs/R4_ACCOUNT_AND_WORKSPACE.md` for exact additions, limitations, operator review and acceptance requirements. R4 adds the `/auth/account` GET/POST route and preserves R3's previous corrections. No new migration or dependency. R4's full runtime suite must pass before release.
