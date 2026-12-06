# Workspace, stock and CI refinement

This incremental source update assumes the previous FINAL_UPDATE and EMAIL_UX_UPDATE were applied. It does not modify database schema, production credentials, provider balances or infrastructure.

## Verification

CI now runs Ruff without its filesystem cache, and splits lint, migrations, PostgreSQL tests and production checks into separate named steps. The exact failed GitHub log was not supplied; the cache fix addresses the suspected problem, not every possible CI failure. No validation gate is removed. Run `gh run list --limit 5` and `gh run view <numeric-run-id> --log-failed` for further diagnosis.

## New workflows

- Signed-out visitors see `/` as the public homepage; `/login`, `/register`, `/join`, `/welcome` remain supported. Authenticated visitors see the usual dashboard. Sign-out returns to sign-in. Back uses recently visited authorised workspace routes; Home goes to the dashboard. Form cancellation remains explicit.
- Desktop navigation is grouped by daily work, money/results and business. Mobile retains existing bottom navigation. Payment shortcuts lead to existing permission-checked workflows. Colours, tables, spacing and controls have been refined; this is not a WCAG audit.
- Inventory > Add product > Common product: choose Petrol or Beans, for example. The unit and suggested SKU are filled automatically. Existing free-text fields remain editable. For a kilogram-based product, Receive stock > Bags requires an explicit weight per bag. The server calculates quantity with Decimal, validates limits and records the bag detail in the receipt note. Metric unit conversions use the existing server conversion graph. Unknown bag weights are never assumed. Do not choose bags as the base unit if you need kilogram-based sales unless you intend to maintain distinct stock items.
- Currency choices use code and name, and signup/settings accept the same supported two-decimal currencies. The existing business reporting currency is locked after products or journals exist. Currency changes are not FX conversion; multi-currency settlement is not implemented.
- Cash & shifts > Accounts creates a bookkeeping record for an existing bank, cash or M-PESA account. Internal transfer records a transfer that already occurred. Collections records independently verified receipts; Payables records supplier payments. Expenses records applicable expenses. These do not initiate live money transfers. Never enter bank PINs or passwords. Generic person-to-person payout and live payment initiation remain unimplemented.

## Real payments (separate gated scope)

Consider a regulated provider with merchant approval for each business. Safaricom Daraja (https://developer.safaricom.co.ke/) offers M-PESA APIs and a sandbox. IntaSend (https://developers.intasend.com/countries/kenya/) documents Kenyan collections and M-PESA/bank payouts. Before implementation confirm the provider's current licensing, commercial terms, merchant onboarding, supported recipient types, fees and test credentials. Use a separate sandbox; implement per-tenant encrypted credentials or provider-managed merchant accounts, payment intents, step-up approval, amount/recipient verification, idempotency, verified webhooks/status queries, failure/reversal/reconciliation handling, and atomic journals only for confirmed settlements. Do not collect funds or trigger real payouts until provider and legal approval and independent testing. Do not use the existing internal transfer endpoint as a bank API.

## Public imagery

Run `py -3.13 scripts/fetch_public_photos.py` before the build if you wish to use the suggested stock photographs. The app serves them locally and has a fallback illustration if absent. Network retrieval was not possible in the preparation environment. If downloading fails, visit the original photo pages and save the JPEGs to the exact paths:

- https://www.pexels.com/photo/woman-working-at-cash-register-13736388/ -> `frontend/public/images/business-counter.jpg`
- https://www.pexels.com/photo/man-in-print-shop-using-digital-tablet-36766877/ -> `frontend/public/images/business-stock.jpg`
- License: https://www.pexels.com/legal-pages/license/

Review images before publishing. They are illustrative stock photos, not OperiLedger customers. Do not add fabricated quotes, endorsements, ratings or testimonials. Replace only with licensed photos or actual pilot photographs and approved quotes after obtaining consent. No external image host is contacted by the application during use.

## Validation and readiness

Preparation checks: Python syntax parsing, TS transpilation syntax, YAML parsing, requirements traceability, pure decimal helper checks and source installer tests. Full dependencies/Docker/PostgreSQL/browser tests must be executed on Windows and GitHub. Existing financial tests must pass plus new bag conversion, preset and public-page tests. Use an isolated fictional business, not production. Verify real Brevo delivery, tenant isolation, currency lock, back navigation, mobile usability and actual hardware installation. Before public release complete the prior hosted security, backup, accountant and owner approval checks. Live payment initiation is outside this release and must remain disabled.
