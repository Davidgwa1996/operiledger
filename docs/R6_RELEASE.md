# R6: Stock and pricing workspace

Editable design: https://www.figma.com/design/SIeSjk8f8JtkXjOjBBD6fi
Fuel intake: node 6:8; maize: 6:44; employee stock: 6:81; owner profit: 6:96.
The Figma screens are design references, not screenshots of the running app. The implementation keeps the existing workspace shell and additional operational controls.

- Inventory creation defaults to tracked stock with quantity, private buying price and selling price on one form. Advanced catalog-only creation remains available explicitly. Services remain untracked when selected.
- Quantity is in the selected base unit. Grain bags may be converted into kilograms by entering count and actual weight per bag. Receipts can use existing configured conversions. The authoritative server validates all quantities and costs.
- Existing products can receive stock and optionally update the selling price in the same atomic/idempotent operation. The price version must match; stale prices and invalid receipts roll back.
- The original gross profit of a confirmed sale is returned only to authorised report viewers. It is not net profit, and later adjustments are reflected in period reports. It is kept outside printable receipts.
- Owner reports use the existing ledger for net profit after recorded expenses, finance costs and tax. No tax estimation or live banking integration is introduced.
- No schema changes intended. Existing password-only staging policy and verified email flow retained. No production credentials or real records included.

Validation in the packaging environment: Python syntax compilation, TypeScript syntax parsing, source traceability, API contract preflight, six API contract unit tests, six recovery orchestration unit tests, source preflight and Git diff whitespace check passed. Docker, PostgreSQL, Django runtime, frontend dependency installation, semantic typechecking, React/browser execution and hosted verification were not available or not executed here. Full local validation and actual mobile/desktop review are mandatory before release.
