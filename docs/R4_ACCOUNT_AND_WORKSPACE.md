# R4 account and workspace update

Baseline: the user confirmed R3 passed local validation. R4 retains the existing landing page, financial posting, invitations, role checks, migrations, CI and recovery implementation. This release adds personal account controls and workspace usability, not live payment initiation.

## Account controls

Every signed-in role can open **My account** from the header or navigation. It shows the account's own profile, role and business, with a basic JSON profile download (not a complete data-subject export). Password changes and sign-out-everywhere invalidate membership session versions. All mutations require the user's current password and a fresh authenticator or recovery code where production MFA is required; local password-only testing remains unchanged. Requests are rate-limited, CSRF-protected and audited.

An employee, manager or co-owner with one membership can close their account immediately, after typing CLOSE. The membership becomes revoked; the user is inactive and the password unusable; factors and unused recovery codes are invalidated, outstanding relevant invitations are revoked. Sales, journals, audit records and retained identity references are not deleted. Former staff are still visible to authorised owners. Admin/owner removal and temporary suspension continue to work as in R3. Rehiring with the same email is not yet supported; avoid permanent removal when suspension suffices.

The original owner is protected by PostgreSQL identity constraints. A founder may request closure, but no automatic business deletion, ownership transfer or founder deactivation is performed. This avoids stranding employees, outstanding balances and statutory records. All users with current access may also submit a personal-data erasure request by typing ERASE. These are recorded requests, not automatic erasure. They do not email an operator or implement a full case management process. The service operator must provide a published contact and a verified alternative channel for people who have already lost access, review lawful retention, decide and communicate an outcome, and arrange any required ownership/closure process. See UK ICO right-to-erasure guidance and Kenya ODPC rights guidance. No permanent deletion of accounting or audit history is authorised by this feature.

Read-only operator review (private terminal):

```powershell
docker compose exec app python manage.py list_account_closure_requests
```

Hosted: run the same Django command in the authorised app service via Railway SSH. The command lists request IDs, business/user IDs and timestamps. It does not alter records, mark cases complete or erase data. Track case decisions in a secure operational register. Never expose this command or its output publicly.

## Workspace

- Account page accessible to every authenticated role, independently of the business-settings permission.
- Larger-text preference, focus outlines, scrollable sidebar, responsive account cards and stock filters; existing dark mode and reduced-motion support retained.
- Overview attention panel: low/out-of-stock counts from the dashboard's **preview** of up to 100 products, unread notifications and quick guide. Full inventory filters use the already paginated product fetch.
- Inventory filters: all, low (positive stock at/below threshold), out of stock, services; search by name, SKU or barcode. No changes to inventory accounting or permissions.
- Help page: role-aware English/Kiswahili quick guide, optional local-device read-aloud for static guide text only. Browser speech support and locally installed voices vary. This is not full application localisation; no paid speech service or new package.

## Unfinished scope from earlier requirements

- Live M-PESA, bank collections and payouts: R3/R4 records and reconciles money, but does not transmit funds. For live payments use approved per-merchant payment credentials, an authorised provider (e.g. IntaSend/Daraja), sandbox and production approvals, durable payment intents, independent settlement verification, replay protection, payout authorisation and reconciliation. Never use a single pooled merchant key across independent tenants without provider approval. No real transfer buttons should be advertised until validated.
- Full multi-currency ledger and FX: current reporting currency is selected before posting and protected against relabelling; real FX accounting is separate.
- Full English/Kiswahili translation, camera barcode scanning, QR-verifiable receipts, genuine customer testimonials, full data export/erasure administration, founder ownership handover and rehire: not implemented in R4.
- Public-facing privacy terms, retention rules, genuine support channel, independent security review, accountant acceptance, actual low-literacy accessibility trials and hosted recovery remain launch requirements. Larger controls and help do not certify WCAG conformance.

## Validation

Dependency-free route/method checker, syntax parsing, source preflight, recovery orchestration tests, and traceability were run during package assembly. Docker/PostgreSQL, exact pinned Ruff and full npm dependency-aware runtime execution are not available in the build environment. New account API tests cover all staff roles, credential confirmation, CSRF, session revocation, preserved sales/journal counts, founder protection, erasure requests, MFA, and scope. New React tests exercise account closure controls and inventory filters. Run the included full validation script locally before GitHub. No database migrations or new dependencies are introduced.

References: https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/individual-rights/individual-rights/right-to-erasure/ ; https://odpc.go.ke/rights-of-a-data-subject/ ; https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html ; https://www.w3.org/TR/WCAG22/ ; https://help.shopify.com/en/manual/sell-in-person/getting-started/smart-grid ; https://developers.intasend.com/countries/kenya/ ; https://developers.intasend.com/guides/webhooks/ .
