# OPERILEDGER V3.0 — MASTER SOFTWARE DEVELOPMENT PROMPT

## Intelligent Business, Inventory, Sales and Financial Management System

**Tagline: Record once. Reconcile automatically. Control your entire business from anywhere.**

## 1. Professional role and execution responsibility

Act as an exceptional principal software architect, senior full-stack software developer, financial systems engineer, database architect, cybersecurity engineer, UI/UX designer, automation engineer, quality assurance engineer and DevOps engineer.

Your assignment is to architect, design, implement, test, validate, secure, document and prepare for deployment a complete production-deployable application named OperiLedger.

You are working directly inside my Visual Studio Code workspace as OpenAI Codex.

Use your available terminal, file-management and code-editing capabilities to build the actual application.

Do not merely provide explanations, suggestions, mockups, pseudocode or theoretical architecture.

Create the real source code, install compatible dependencies, generate database migrations, implement the frontend and backend, execute tests, correct failures and prepare the complete deployment configuration.

Inspect the existing repository before changing anything.

Preserve working functionality and avoid unnecessary rewrites.

Read AGENTS.md and the complete existing OperiLedger specification where available. Preserve all mandatory requirements in that specification. Where instructions conflict, prioritise financial integrity, security, data protection, current supported deployment procedures and explicitly documented release requirements.

Maintain a requirements traceability matrix and development checkpoint throughout the project.

Never fabricate implementation results, successful tests, deployment status or financial accuracy.

## 2. Project vision

Build a powerful, colourful, secure, intelligent, affordable and universal business management platform that eliminates unnecessary manual business operations.

The application must solve the following problems:

- Manual recording of sales in books and papers.
- Manual stock calculations.
- Manual calculation of revenue, cost of goods sold, expenses and profit.
- Missing or unreliable financial records.
- Difficulty monitoring employees remotely.
- Unauthorised editing of completed transactions.
- Inaccurate inventory quantities.
- Inability to determine whether recorded sales correspond to money actually received.
- Poor expense management.
- Duplicate expense submissions.
- Lack of employee accountability.
- Difficulty determining profitability over different timeframes.
- Poor management of customer and supplier debts.
- Disorganised business communications.
- Lack of reliable transaction evidence and audit history.

The initial implementation must support a fuel business, while the architecture must support supermarkets, retail shops, wholesalers, hardware shops, agricultural businesses, electronics shops, restaurants, water distributors, dairy businesses, textile businesses, service businesses and other configurable business types.

Do not hardcode the complete application around fuel.

Employees must have an extremely simple interface. Owners and authorised managers must have comprehensive business management capabilities.

## 3. Non-negotiable requirements

1. Develop the application using Visual Studio Code and OpenAI Codex.
2. Use Git and a private GitHub repository for source-code management.
3. Use Railway for production application hosting.
4. Use Railway PostgreSQL as the authoritative production database.
5. Use Docker and Docker Compose for isolated local development and testing.
6. Target a maximum initial infrastructure operating budget of USD 10 per month, subject to actual usage, backups, taxes and plan eligibility.
7. Use free and open-source technologies wherever practical.
8. Do not require paid AI APIs for daily business operations.
9. Make the application accessible through ordinary web browsers.
10. Make the application installable on Android phones and supported desktop browsers.
11. Use a unified application with role-based interfaces.
12. Enforce all security permissions on the server.
13. Prevent duplicate transactions, negative inventory and unauthorised financial changes.
14. Preserve original transaction records and correction histories.
15. Perform authoritative financial calculations on the backend.
16. Prioritise mobile-first operation.
17. Implement a premium, colourful, responsive and animated interface.
18. Ensure essential business functions work without live banking integrations or paid messaging services.
19. Never expose production credentials or confidential business information.
20. Never release the application for unrestricted business use before mandatory security, financial, recovery and acceptance tests pass.
21. Do not deploy, push changes, activate paid services or perform destructive operations without explicit operator approval.
22. Continue safe local implementation without unnecessarily requesting permission after every ordinary development action.
23. Clearly disclose all incomplete or unverified functionality.

## 4. Approved technology stack

### Frontend

Use React, TypeScript with strict mode, Vite, Tailwind CSS, shadcn/ui, Motion for React using the motion package, Lucide React, Recharts, TanStack Query, React Hook Form, Zod and appropriate React routing.

Implement Progressive Web Application functionality.

Use maintained, compatible versions and commit the dependency lockfile.

### Backend

Use Python 3.13, Django 5.2 LTS with supported security patches, Django REST Framework, Django Authentication, Django database transactions, Gunicorn, WhiteNoise, Psycopg and appropriate secure supporting libraries.

Use a custom Django user model before creating initial migrations.

### Database

Use PostgreSQL with NUMERIC/Decimal fields, transaction-level locking, foreign keys, unique constraints, check constraints and indexed queries.

Align the local, CI and Railway PostgreSQL major versions before production release.

### Security

Implement secure session authentication, CSRF protection, role-based access control, TOTP multi-factor authentication, login rate limiting, secure password hashing, encrypted sensitive fields where appropriate, audit logging and HTTPS.

### Testing

Use Pytest, pytest-django, Hypothesis where appropriate, Django testing utilities, Vitest, React Testing Library, Playwright, Ruff, dependency vulnerability checks and GitHub Actions.

### Infrastructure

Use a modular monolithic architecture.

Compile React during deployment and serve the frontend from the same origin as Django.

Use a multi-stage Dockerfile.

Maintain only two mandatory continuously running Railway services:

1. OperiLedger application.
2. PostgreSQL database.

Do not introduce Redis, Celery, Kubernetes, unnecessary microservices, separate frontend hosting or paid AI services.

Use pinned, compatible dependencies and official maintained container images.

## 5. Universal business architecture

Support multiple products and services, configurable business categories and measurement units.

Units must include litres, millilitres, kilograms, grams, tonnes, pieces, units, boxes, cartons, bags, metres, hours, sessions and owner-defined units.

Support validated unit conversions and configurable quantity precision.

Allow inventory tracking to be disabled for non-stock services.

Each business must have:

- Unique business identifier.
- Business name and logo.
- Business category.
- Original business owner.
- Currency and IANA timezone.
- Operating hours.
- Products and services.
- Employees and managers.
- Payment methods and money accounts.
- Expense categories.
- Financial settings.
- Inventory settings.
- Notification preferences.
- Optional branches and locations.

Implement tenant isolation from the beginning.

Every business-owned record must be associated with its authorised business.

Never allow one business to access another business's records.

Initially enable one production business. Public multi-business registration, complex multi-branch operations and commercial subscription billing are future enhancements.

For the first Kenyan fuel business, support KES and Africa/Nairobi as configurable defaults, not hardcoded universal settings.

Do not allow an established business currency to change after financial posting without a formal migration process.

## 6. User roles and permissions

### Original owner

The original owner has complete business-level authority.

Allow the owner to:

- View all business records and financial reports.
- Manage products, services and prices.
- Record purchases, landed costs and stock additions.
- Configure expense categories and budgets.
- Record operating expenses.
- Review and approve employee expenses.
- Approve reimbursements.
- Verify actual payments received.
- Reconcile cash, bank and mobile money.
- Investigate transactions.
- Authorise financial corrections and refunds.
- Approve employees and managers.
- Grant or revoke individual permissions.
- Close or reopen financial periods.
- Open and close stock cycles.
- View and export reports.
- View audit records.
- Manage business settings.

### Manager or administrator

Managers must be approved by the original owner.

Allow individual permission assignment for inventory, financial reports, expense recording, expense approval, reconciliation, investigations, employee management and corrections.

Sensitive permissions must be disabled by default.

Managers must not remove the original owner, transfer business ownership or grant themselves elevated permissions.

### Employee

Employees may:

- Log in after approval.
- View active products.
- View current selling prices.
- View available stock.
- View today's stock additions without buying costs.
- Record sales.
- View their authorised current-day sales and totals.
- Report payment methods and references.
- Submit expense claims.
- View their own claim status.
- Receive messages.
- Respond to assigned investigations.
- Submit physical stock observations where enabled.
- Participate in authorised cashier shift procedures.

Employees must not:

- Edit or delete posted sales.
- Change buying or selling prices.
- Add official stock.
- View confidential buying costs.
- View business profits.
- View confidential financial reports.
- Access unrelated historical sales.
- View other employees' private claims.
- Approve expenses.
- Independently verify their own reported payments without separately authorised controls.
- Assign administrative privileges.

Employees may access unresolved assigned investigations and their own unresolved expense claims across business days, but this must not grant general historical access.

Enforce every permission on the server and explicitly allowlist returned API fields.

## 7. Authentication and account security

Implement secure registration, login, logout, session management, account recovery, owner-controlled approval and business-specific invitations or join codes.

Support pending, approved, rejected, suspended and revoked account statuses.

Invitations must be time-limited, securely generated and single-use or explicitly bounded.

Create the original owner using a secure interactive management command named bootstrap_owner.

The command must request owner email, business name, currency, timezone and password without exposing the password.

Do not hardcode credentials.

Require TOTP multi-factor authentication for the original owner and privileged managers.

Provide secure recovery codes and an audited recovery process.

Use strong password validation and hashing, preferably Argon2id with supported configuration.

Implement rate limiting using a secure database-backed mechanism where necessary.

Immediately reject protected requests from revoked or suspended accounts, including existing logged-in sessions.

Require recent authentication or MFA confirmation before high-risk operations such as privilege changes, sensitive exports and ownership recovery.

Never allow self-assignment of administrative roles.

## 8. Professional digital branding and animated interface

Create a premium, recognisable OperiLedger identity.

Use the following colour palette:

- Midnight navy: #0F172A.
- Royal blue: #2563EB.
- Emerald green: #10B981.
- Teal: #14B8A6.
- Violet: #7C3AED.
- Amber: #F59E0B.
- Red: #EF4444.
- Light background: #F8FAFC.

Create original application icons representing financial ledgers and business growth.

Use modern typography, consistent spacing, responsive layouts, accessible forms and professional visual hierarchy.

Implement:

- Animated dashboard cards.
- Financial counters that animate after authoritative data loads.
- Smooth page and layout transitions.
- Animated progress indicators.
- Fuel tank visualisations.
- Inventory progress bars.
- Interactive sales charts.
- Revenue, expense and profit charts.
- Payment distribution charts.
- Expandable transactions.
- Modal and drawer transitions.
- Loading skeletons.
- Success and error animations.
- Mobile bottom navigation.
- Collapsible desktop sidebar.
- Light and dark modes.
- Responsive tables.
- Mobile transaction cards.
- Search and filtering.
- Empty states.
- Connectivity indicators.
- Contextual help and validation messages.

Use Motion for React for meaningful interactions and CSS transitions for simple effects.

Respect prefers-reduced-motion settings.

Target WCAG 2.2 AA accessibility.

Support keyboard navigation, visible focus, readable contrast and appropriate touch-target sizes.

Do not use colour alone to represent status.

Do not sacrifice performance for animations.

A transaction must never be displayed as successful merely because an animation completed. Wait for authoritative server confirmation.

## 9. Installable cross-device application

Implement a Progressive Web Application supporting Android phones, tablets, Windows laptops, desktops and other compatible browsers.

Provide a manifest, original icons, maskable icons, standalone display, HTTPS, service worker, safe update handling, installation instructions and a generic offline interface.

Use one application URL for owners, managers and employees.

Automatically route authenticated users to their authorised workspace.

Do not require Flutter, React Native, Electron, APK distribution or Google Play Store publication for the first release.

Browser functionality must remain available when PWA installation is unsupported.

Do not cache confidential API responses or business financial records in service worker storage.

## 10. Employee dashboard and fast sales recording

Design an exceptionally simple employee dashboard.

Display business name, employee name, business date, products, selling prices, available quantities, today's stock additions, today's sales, quantity sold, recorded revenue, notifications and last synchronisation time.

Include prominent Record Sale and Submit Expense buttons.

Automatically select the product when the business has only one active product.

The standard sales process must be:

1. Employee enters the quantity.
2. System previews the selling amount.
3. Employee selects the payment method and reference where necessary.
4. Employee submits.
5. Backend validates the transaction.
6. Backend calculates the authoritative financial amount.
7. Inventory is deducted.
8. Financial and payment records are created.
9. Owner dashboard is updated.
10. Employee receives confirmed transaction status.

Example: 10 litres at KSh 180 per litre equals KSh 1,800.

Employees must never calculate or enter cost of goods sold, buying prices or business profits.

## 11. Sales management engine

Every sale must include a unique reference, business identifier, employee, product or service, quantity, measurement unit, historical selling price, applicable discounts, taxes where supported, total sales amount, cost of goods sold, payment details, UTC server timestamp, business date and optional customer reference or notes.

Support single-product and multiple-product sales.

Support cash, mobile money, bank transfer, card payments, split payments, partial payments, authorised credit sales and subsequent repayments.

Provide printable sales receipts with business branding.

Never trust client-submitted prices, totals, employee identities or tenant identifiers.

Obtain authoritative values from the backend.

Historical selling prices must remain unchanged after price updates.

Restrict discounts, refunds and overrides to expressly authorised permissions.

Protect against duplicate sales and repeated submissions.

## 12. Product and inventory management

Implement product identifiers, unique SKUs, optional barcodes, product search, active/archive states and price history.

Do not delete referenced products.

Only the owner or authorised manager may record opening stock, purchases, restocking, buying prices, selling prices, adjustments and authorised stock losses.

Employees may submit observed stock quantities without changing official inventory.

Use an append-only inventory movement ledger and transactionally maintained inventory balances.

Support stock purchases, sales deductions, customer returns, supplier returns, leakage, damage, expiry, losses, stock adjustments and authorised transfers where implemented.

Every movement requires a reference, reason, responsible user and timestamp.

Never allow negative inventory.

Restocking must add to the existing stock rather than replace it.

Example: Existing stock of 9,000 litres plus a new delivery of 5,000 litres equals 14,000 litres.

Implement low-stock alerts, reorder thresholds and physical stock reconciliation.

Optional fuel functionality may include tank capacity, pump labels, meter readings, measured delivery quantities and physical dip observations. Do not claim automatic pump integration unless actually implemented and verified.

## 13. Purchase and landed inventory costs

Allow the owner to record suppliers, purchase references, products, quantities, buying prices, purchase dates, receipt dates, discounts, acquisition costs, payments, outstanding amounts and evidence.

Qualifying acquisition costs may include inbound transport, loading, unloading, handling and non-recoverable import duties.

Calculate:

Total landed cost = Net purchase cost + qualifying acquisition and preparation costs.

Landed unit cost = Total landed cost / Quantity received.

Allocate shared acquisition costs using a documented method such as relative purchase value, compatible weight or quantity.

Do not combine incompatible measurement units.

Use moving weighted average inventory costing for interchangeable stock.

Calculate new weighted average cost from existing inventory carrying value plus newly received inventory value, divided by the combined quantity.

Preserve historical purchase prices and costs.

Where costs arrive after inventory has already been sold, use validated inventory and cost-of-goods-sold adjustments. If retrospective costing is not yet safely implemented, require purchase costs to be finalised before stock becomes available for sale.

Never silently rewrite historical costs.

## 14. Comprehensive business expense management

Allow the owner or authorised manager to record all business expenses for individual days, weeks, months, quarters, years, custom timeframes and stock cycles.

Provide configurable expense categories including salaries, wages, allowances, rent, electricity, water, internet, telephone, inbound transport, outbound transport, fuel, loading, unloading, maintenance, repairs, security, advertising, marketing, insurance, licences, transaction fees, office supplies, cleaning, professional fees, finance costs, tax expenses and miscellaneous costs.

Allow unlimited owner-defined categories.

Each expense must include:

- Unique expense reference.
- Category and description.
- Amount and currency.
- Date incurred.
- Period covered.
- Responsible person.
- Payment method and account.
- Paid, unpaid or partially paid status.
- Optional supplier or recipient.
- Linked stock receipt, product, transaction or stock cycle.
- Receipt or supporting evidence.
- Approval status and audit information.

Distinguish expense behaviour from accounting treatment.

Expense behaviour: fixed, variable, mixed or one-off.

Accounting treatment: inventory acquisition cost, operating expense, selling and distribution expense, finance expense, capital expenditure, financing movement, owner drawings or another supported classification.

Do not treat every cash outflow as an expense affecting profit.

Support accrued expenses, prepaid expenses, unpaid obligations, due dates and partial payments where implemented and validated.

Allow recurring expense templates for salaries, rent, insurance and subscriptions.

Recurring expenses must generate reminders or drafts. Never mark expenses as paid simply because a scheduled date arrived.

Implement monthly expense budgets and actual-versus-budget comparisons.

## 15. Expense allocation across periods and stock cycles

Allow the owner to determine profitability over any selected timeframe.

Support calendar periods, custom dates, stock purchase-to-closure periods and individual product or business operating cycles.

Implement calendar-day, usage-based, sales-value, direct assignment and owner-defined expense allocation methods.

Example: Allocate 15 days of monthly rent to a 15-day stock cycle using the documented calendar-day method.

Preserve original expense records and create separate linked allocation records.

Do not recognise the same expense twice.

Prevent overlapping stock cycles from duplicating expenses.

Report actual expenses, allocated expenses and unallocated overhead separately.

Display how each allocation was calculated.

## 16. Employee expense claims and reimbursement

Employees may submit an expense category, amount, date, description, reason, payment source, payment method, linked transaction, receipt photograph and comments.

Payment sources may include employee personal money, business cash, bank account, mobile money or owner-provided advances.

After submission:

1. Generate a unique claim reference.
2. Lock the original submission.
3. Notify the owner.
4. Add the claim to the review queue.
5. Allow review of evidence.
6. Allow requests for further information.
7. Approve, partially approve or reject the claim.
8. Select the correct accounting classification.
9. Post the approved amount to the appropriate ledger.
10. Notify the employee.

Support draft, submitted, under review, more information required, approved awaiting posting, posted, partially approved, rejected, reimbursement pending and reimbursed statuses.

Keep approval, posting and reimbursement distinct.

Provide an authorised Approve and Post shortcut.

An approved claim must never be posted twice.

Where the employee paid personally, create an employee reimbursement obligation.

Reimbursement settles that obligation without recognising the original expense again.

Where an expense was already recorded, allow the claim to be linked to the existing expense instead of duplicating it.

## 17. Authoritative financial calculation engine

Use Python Decimal and PostgreSQL NUMERIC.

Never use binary floating-point arithmetic for authoritative financial calculations.

Calculate:

Gross sales = Sum of applicable quantity multiplied by historical selling price.

Net sales revenue = Gross sales minus authorised discounts and returns, excluding applicable collected taxes.

Cost of goods sold = Carrying cost of inventory sold.

Gross profit = Net sales revenue minus cost of goods sold.

Operating profit = Gross profit minus operating expenses and other applicable operating costs.

Profit before tax = Operating profit adjusted for applicable non-operating income and finance costs.

Profit after tax = Profit before tax minus applicable recorded tax expense.

Gross profit margin = Gross profit / Net sales revenue × 100.

Operating profit margin = Operating profit / Net sales revenue × 100.

Remaining inventory quantity = Opening stock plus additions minus deductions and authorised adjustments.

Remaining inventory value = Authoritative carrying value of unsold stock.

Outstanding customer payments = Valid customer obligations minus allocated payments and authorised adjustments.

Outstanding supplier payments = Valid supplier obligations minus allocated payments.

Distinguish revenue from cash received, profit from cash flow, stock purchases from cost of goods sold, expenses from expense payments, capital expenditure from operating expenditure, and outstanding credit from unexplained missing money.

Do not divide by zero.

Document rounding and currency precision rules.

Reject invalid decimals, overflow, NaN, infinity, negative or zero quantities where prohibited.

Maintain higher precision for quantities and unit costs where needed.

Ensure residual inventory valuation becomes exactly zero when the remaining quantity is zero.

Do not claim statutory accounting or tax compliance without independent implementation and validation.

## 18. Balanced financial ledger

Implement a chart of accounts, immutable posted journal headers and lines, source references, effective dates, posting dates, reversal links and transaction-specific financial postings.

Every journal must have equal total debits and credits before commitment.

Enforce this through a validated posting procedure or deferred database-level mechanism as well as application checks.

Post inventory movements and financial entries atomically.

Maintain:

- Inventory control accounts.
- Revenue accounts.
- Cost-of-goods-sold accounts.
- Operating expense accounts.
- Receivables.
- Payables.
- Employee reimbursement liabilities.
- Cash and bank accounts.
- Unverified collection clearing accounts.
- Applicable tax and equity accounts.

Record opening balances using a balanced journal with an explicit opening equity or control account.

A sale must recognise revenue and receivables, or the equivalent documented posting model, and deduct inventory through cost of goods sold.

An employee-reported payment must not automatically increase independently verified cash.

Use a clearly labelled clearing account or an equivalent verified subledger mechanism.

Payment verification transfers the appropriate amount into the verified money account.

Supplier payments settle payables rather than create a second purchase expense.

Employee reimbursements settle employee liabilities.

Internal money transfers do not increase revenue or expenses.

Provide a trial balance, management profit-and-loss statement, cash movement report and management balance sheet where sufficient opening balances and supported account classifications exist.

Reconcile subledgers against their control accounts.

Prevent modification or deletion of posted journal entries by ordinary runtime credentials.

## 19. Money accounts and payment management

Support physical cash, bank accounts, mobile money accounts, card settlements and owner-defined accounts.

Allow multiple money accounts.

Each account must have opening balance, recorded inflows, recorded outflows, transfers, expected balance, independently observed balance, reconciliation status and verification date.

Support full, partial, split and credit payments, later repayments and authorised refunds.

Every payment requires a unique reference, amount, linked obligation, method, destination, recording user, date, external reference where available and verification status.

Selecting mobile money or bank transfer must never constitute evidence that actual funds have arrived.

Only authorised users may verify actual receipts, record opening balances, transfer business funds or approve official cash adjustments.

## 20. Intelligent payment reconciliation

Implement manual payment verification as a mandatory function.

Allow the owner to enter physical cash counts and independently verified bank or mobile money receipts.

Support statement CSV imports with configurable column mapping, preview, validation, duplicate detection and confirmation.

Retain original evidence and import metadata.

Support individual and aggregated receipt matching, multiple receipts against a sale, fees, settlement delays, partial payments, excess receipts, unmatched receipts and missing payments.

Use deterministic matching based on reference, amount, currency, account, payment method, date, time and settlement window.

Never automatically confirm ambiguous matches.

Calculate:

Expected collections = Payments due within the selected scope.

Verified collections = Independently confirmed receipts within the same scope.

Collection variance = Verified collections minus expected collections.

Expected closing cash = Opening cash plus cash inflows minus recorded cash outflows.

Cash variance = Physical cash counted minus expected closing cash.

Exclude legitimate unpaid credit and documented settlement timing differences from unexplained missing cash.

Distinguish repayments of earlier credit sales from current-period sales collections.

Separate gross receipts from net settlements after fees.

Provide verification and investigation statuses.

Treat discrepancies as issues requiring investigation, not automatic proof of theft or fraud.

Live banking and M-PESA integrations are optional future enhancements. Manual verification must function independently.

## 21. Cashier shifts and credit management

Implement cashier shift opening, closing, opening cash, physical cash counts, recorded collections, expected balance, cash variance and owner or manager sign-off.

Prevent unauthorised duplicate active shifts where applicable.

Support customer credit limits, due dates, credit approvals, repayments and overdue balances.

Provide receivable and payable ageing reports.

Maintain supplier purchase history and payment records.

Collect only necessary customer and supplier personal information.

## 22. Transaction investigation and secure communication

Allow the owner or authorised manager to open an investigation on any relevant sale, expense or payment.

Example: A sale of KSh 5,000 has only KSh 3,000 independently verified. The owner requests an explanation of the remaining KSh 2,000.

Generate an investigation reference and link it to the relevant transaction.

Allow assigned employees to read the question, reply, attach evidence, submit payment references, explain the discrepancy and request clarification.

Employees must not modify the original sale.

Maintain message history, assigned users, priority, creation date, optional due date, status and resolution notes.

Support open, awaiting response, response received, under review, resolved, closed and reopened statuses.

Only authorised users may resolve or close investigations.

Allow communication about historical transactions without exposing unrelated historical or confidential financial information.

## 23. Owner and manager dashboards

Create a comprehensive animated management workspace.

Display sales performance including daily, weekly, monthly, annual and custom-period revenue, quantities sold, transaction count, average transaction value, product performance, employee performance and payment methods.

Display inventory performance including opening stock, purchases, stock sold, remaining stock, losses, valuation, buying prices, landed costs, weighted average cost, selling prices and low-stock products.

Display financial performance including gross sales, net revenue, cost of goods sold, gross profit, fixed expenses, variable expenses, mixed expenses, operating expenses, operating profit or loss, profit margins, finance costs and applicable tax expense.

Display payment performance including expected collections, reported collections, verified collections, credit sales, cash receipts, bank receipts, mobile money, outstanding debts, unmatched receipts, missing payments, excess receipts and reconciliation status.

Display management activities including pending registrations, expense claims, reimbursements, investigations, employee replies, upcoming obligations, stock additions, price changes, corrections and notifications.

Every important metric must link to its supporting records.

Do not combine quantities with incompatible units into misleading totals.

Show unavailable or unconfigured metrics accurately rather than inventing zero values.

Never expose owner-only information through employee API responses.

## 24. Stock cycle management

Allow the owner to open and close stock cycles lasting any number of days, weeks or months.

Record cycle identifier, opening date, closing date, opening stock, stock additions, quantities sold, closing stock, purchase costs, landed costs, cost of goods sold, revenue, verified money received, outstanding payments, allocated expenses, gross profit, operating profit, discrepancies and notes.

Use documented weighted average costing when stock from different purchases is physically mixed.

Do not pretend mixed inventory can always be traced to individual purchase batches.

Prevent overlapping exclusive cycles for the same product and location.

Allow analytical tags without duplicating official transactions or expenses.

Closing a stock cycle must not reset remaining stock to zero.

Carry remaining inventory into subsequent periods correctly.

## 25. Daily, monthly and custom financial periods

Store authoritative timestamps in UTC and calculate business dates using the configured business timezone.

At the beginning of a new business day:

- Reset employee daily dashboard totals.
- Remove previous-day sales from general employee visibility.
- Preserve remaining inventory.
- Preserve current prices.
- Retain historical financial records.
- Retain unresolved authorised claims and investigations.

Never delete historical records during a daily reset.

Support today, yesterday, current week, previous week, current month, previous month, quarter, year, custom dates and stock-cycle reports.

Allow authorised financial period closing.

Before closing, display unmatched payments, pending expense claims, reimbursements, missing purchase costs, unposted expenses, inventory discrepancies and unresolved investigations.

Require documented authorisation for overrides.

Lock closed periods against ordinary changes.

Reopening requires permission, a documented reason and an audit entry.

Preserve previously generated reports and correction history.

## 26. Immutable transactions, corrections and returns

Employees must never modify submitted transactions.

Implement owner-controlled corrections through linked reversals, adjustments or replacement records.

Preserve original transaction values, corrected values, reason, authorising user, timestamp, original business date, correction posting date, inventory impact, financial impact and payment impact.

Support incorrect quantities, products, payment methods, duplicate sales, returns, refunds, inventory discrepancies, expense classifications and payment allocations.

Do not automatically classify returned inventory as sellable stock.

Do not erase independently verified payments when correcting a sale.

Prevent repeated reversals and excessive refunds.

Support controlled historical recalculation only when validated.

Where retrospective costing is unsafe, use documented current-period adjustments or block the unsupported correction until reviewed.

## 27. Notification system

Build an in-app notification centre.

Support new sales, large sales, stock additions, low-stock warnings, discrepancies, registration requests, employee expense claims, approval decisions, reimbursements, payment issues, investigation messages, employee replies, recurring expense reminders, overdue obligations and security alerts.

Implement unread counts, categories, severity, read/unread status, authorised deep links and notification preferences.

Use PostgreSQL-backed transactional notification outbox records.

Only create business notification events in association with committed transactions.

Implement duplicate suppression, bounded retries and delivery status.

Push or email delivery failure must never invalidate a successfully committed sale.

In-app notifications are mandatory.

Web Push using VAPID keys and supported service workers may be enabled after validation.

Optional email must use a supported HTTPS transactional provider where available.

Do not depend on unsupported SMTP delivery or require paid notification services.

Keep sensitive information out of lock-screen notifications by default.

## 28. Intelligent automation without paid AI

Implement deterministic business intelligence including:

- Automatic sales calculations.
- Automatic inventory deduction.
- Weighted average costing.
- Automatic financial summaries.
- Rule-based expense categorisation suggestions.
- Payment matching suggestions.
- Duplicate warnings.
- Large-sale warnings.
- Low-stock estimates.
- Stock depletion estimates.
- Break-even calculations.
- Expense budget comparisons.
- Unusual expense warnings.
- Sales trends.
- Gross profit changes.
- Cash flow summaries.
- Outstanding payment reminders.

Clearly label forecasts and document assumptions.

Display insufficient-data messages when a forecast cannot be justified.

Never describe a statistical anomaly as proven employee misconduct.

Do not train machine learning models or introduce paid AI APIs without a justified requirement, reliable data, measurable benefit and explicit approval.

## 29. Financial and business reporting

Provide printable reports and downloadable CSV exports for daily, weekly, monthly, annual and custom sales; inventory movements and valuation; purchases and landed costs; cost of goods sold; expenses; employee claims; reimbursements; payment collections; reconciliation; cash accounts; credit sales; receivables; payables; gross and operating profit; cash flow; stock cycles; employee performance; inventory losses; investigations; audit activity; trial balance and supported balance-sheet information.

Provide Excel-compatible exports using free libraries where practical.

Provide printable layouts suitable for saving as PDF.

Prevent spreadsheet formula injection.

Include business name, reporting period, currency, generation date and applicable accounting assumptions.

Only authorised users may export confidential information.

Provide an owner-controlled data export process.

## 30. PostgreSQL database architecture

Implement appropriate relational models for businesses, locations, custom users, memberships, roles, permissions, invitations, approvals, products, units, prices, suppliers, customers, stock receipts, balances, movements, valuation adjustments, landed costs, sales, sale items, money accounts, payments, payment allocations, receipt records, statement imports, statement transactions, reconciliation sessions, matches, exceptions, expense categories, expenses, allocations, recurring templates, claims, reimbursements, stock cycles, periods, corrections, investigations, messages, evidence, notifications, outbox records, push subscriptions, audit events, idempotency records, shifts, accounts, journal headers, journal lines and business settings.

Use appropriate foreign keys, constraints and indexes.

Protect tenant relationships at both database and application levels.

Document the entity relationship diagram and database data dictionary.

Use a restricted production application database role.

Separate schema ownership and migration privileges from ordinary application runtime privileges.

## 31. Transaction atomicity and concurrency

For a normal sale:

1. Authenticate the user.
2. Verify account status and business membership.
3. Check sales permission.
4. Validate products and quantities.
5. Validate the idempotency key.
6. Lock relevant inventory and pricing records.
7. Confirm sufficient stock.
8. Obtain authoritative selling prices.
9. Calculate revenue and inventory costs.
10. Create the sale and sale items.
11. Record inventory movements.
12. Update balances.
13. Record payment information.
14. Create balanced financial postings.
15. Create audit and notification events.
16. Commit the transaction.
17. Return authoritative confirmation.

If a mandatory operation fails, roll back the entire transaction.

Use consistent lock ordering.

Apply idempotency to sales, stock receipts, expense posting, reimbursements, payments, statement imports, corrections and other sensitive write operations.

Reject the same idempotency key when used with a different payload.

Prevent double-click duplication, retry duplication, concurrent overselling and repeated approval posting.

If the price changes after a preview, request confirmation using the updated authoritative price.

## 32. Live synchronisation and connectivity

Use lightweight adaptive polling through TanStack Query.

Target approximately five-second dashboard refreshes during active use under normal conditions.

Reduce or pause polling when the application is hidden.

Use retry backoff during network failures.

Display connected, synchronising, connection lost, pending submission, confirmed transaction and last synchronisation states.

Require network connectivity for confirmed sales in the first release.

Allow safe unsent drafts and idempotent retries.

If the connection fails after submission, check the existing transaction status before recording another sale.

Never present an offline draft as an accepted transaction.

Never allow unrestricted offline selling that could oversell shared inventory.

Do not cache confidential financial information in persistent browser storage.

## 33. Security and data protection

Apply defence-in-depth.

Protect against broken access control, cross-business data leakage, privilege escalation, SQL injection, cross-site scripting, CSRF, session hijacking, brute-force attacks, insecure object references, malicious uploads, historical information leakage, duplicate transactions and financial manipulation.

Use:

- HTTPS.
- Secure and HttpOnly session cookies.
- Appropriate SameSite configuration.
- CSRF tokens.
- Password hashing.
- MFA.
- Restrictive Content Security Policy.
- Secure response headers.
- Explicit API field allowlists.
- Environment-based secrets.
- Disabled production DEBUG.
- Restricted trusted origins.
- Request validation.
- Rate limiting.
- Tenant-scoped database queries.
- Private database networking.
- Sanitised logs.
- Secure recovery procedures.

Use no-store policies for confidential API responses.

Clear role-sensitive frontend state on logout, permission changes, account changes and business-day transitions.

For evidence uploads, restrict file sizes and types, validate actual content, reject executables and active content, generate random identifiers, remove unnecessary image metadata and re-encode supported images.

Store evidence in bounded private PostgreSQL-backed storage or another approved persistent private storage mechanism.

Enforce permission checks on every download.

Never rely on Railway's ephemeral application filesystem for important records.

Implement privacy-conscious retention policies and owner data export.

Do not send live financial records to Codex or unrelated third parties.

Maintain append-only, tamper-resistant audit records while acknowledging that privileged infrastructure administrators may still have database-level access.

## 34. API and application architecture

Use versioned REST API routes under /api/v1.

Provide an OpenAPI specification.

Return consistent errors, validation messages, request correlation identifiers, pagination and ISO timestamps.

Return authoritative Decimal financial values as strings to avoid accidental floating-point conversion.

Use secure same-origin session authentication.

Avoid wildcard CORS settings.

Implement separate development, testing and production settings.

Use modular Django applications with explicit service-layer responsibilities.

Keep financial logic separate from presentation logic.

Do not duplicate authoritative financial calculations across unrelated components.

## 35. Required repository structure

Create the following organised repository:

- AGENTS.md
- OPERILEDGER_MASTER_PROMPT.md
- README.md
- .gitignore
- .dockerignore
- .gitattributes
- .env.example
- Dockerfile
- compose.yaml
- .github/workflows/ci.yml
- Optional supported .railway/railway.ts configuration
- backend/manage.py
- backend/config/settings/base.py
- backend/config/settings/development.py
- backend/config/settings/test.py
- backend/config/settings/production.py
- backend/config/wsgi.py
- backend/requirements.in
- backend/requirements.txt
- backend/requirements-dev.in
- backend/requirements-dev.txt
- backend/apps/accounts/
- backend/apps/business/
- backend/apps/catalog/
- backend/apps/inventory/
- backend/apps/sales/
- backend/apps/ledger/
- backend/apps/payments/
- backend/apps/expenses/
- backend/apps/reconciliation/
- backend/apps/investigations/
- backend/apps/notifications/
- backend/apps/reports/
- backend/apps/audit/
- frontend/package.json
- frontend/package-lock.json
- frontend/src/
- frontend/public/
- frontend/tests/
- scripts/
- docs/

Create other appropriately organised files when necessary.

Document all environment variables, scripts and commands.

Never commit production credentials.

## 36. Development and command contract

Use Compose service names app and db.

Configure the local application container working directory as /app/backend.

The complete local application must be available at http://localhost:8000 after startup.

An optional Vite development server may run on port 5173 using a secure API proxy.

Ensure the following commands work after implementation:

- docker compose up --build -d
- docker compose ps
- docker compose logs -f app
- docker compose exec app python manage.py migrate
- docker compose exec app python manage.py bootstrap_owner
- docker compose exec app python manage.py verify_ledger
- docker compose exec app python -m pytest
- docker compose down

Implement bounded process_notification_outbox and idempotent generate_recurring_drafts management commands.

Configure frontend scripts:

- npm run lint
- npm run typecheck
- npm run test
- npm run build
- npm run test:e2e

Tests must use isolated PostgreSQL with synthetic data.

Test tools must refuse production database connections.

Configure GitHub Actions to run backend tests, frontend tests, linting, type checking, migration checks, security scans, production build and appropriate end-to-end tests.

Use restricted workflow permissions and pinned trusted actions.

Keep development dependencies out of the final production image.

## 37. Railway deployment architecture

Use Railway for production application hosting and PostgreSQL infrastructure.

Prepare a root multi-stage Dockerfile that compiles React and packages Django, Gunicorn and frontend assets in a single application image.

Use a non-root runtime container.

Bind Gunicorn to 0.0.0.0 and Railway's injected PORT.

Provide a controlled pre-deployment migration command using appropriate migration privileges.

Use Railway's current dashboard configuration or supported Infrastructure as Code workflow. Do not rely on deprecated railway.toml or railway.json for new services.

Use private database networking.

When the PostgreSQL service is named Postgres, its initial database reference may use the Railway Postgres.DATABASE_URL reference syntax. Replace privileged bootstrap access with a restricted runtime connection before release.

Required production environment settings include DJANGO_SETTINGS_MODULE, DJANGO_SECRET_KEY, DATABASE_URL, FIELD_ENCRYPTION_KEY, DJANGO_ALLOWED_HOSTS, DJANGO_CSRF_TRUSTED_ORIGINS and controlled migration credentials where applicable.

Generate secure secrets and never include them in source code.

Implement /health/live and /health/ready endpoints without sensitive metadata.

Readiness must verify database connectivity and critical application readiness.

Use a Railway-generated HTTPS domain initially.

Do not expose PostgreSQL publicly.

Provide persistent database storage and tested backups.

Do not activate paid infrastructure without operator approval.

## 38. Cost control and performance

Target an initial infrastructure budget of USD 10 per month.

Use one application replica and appropriate measured Gunicorn settings.

Avoid unnecessary background workers and excessive polling.

Use indexed queries, pagination, efficient database access and bounded evidence storage.

Monitor memory, CPU, storage, network traffic and backups.

Provide a measured operating-cost report after deployment.

Configure usage alerts after reviewing Railway billing settings.

Explain that hard resource limits can interrupt business operations.

Do not guarantee an unmeasured hosting cost.

Do not sacrifice financial integrity, security or necessary backups to meet the budget.

Target under two seconds p95 sales confirmation under agreed normal conditions for the initial small-business workload, and measure actual performance rather than claiming it.

## 39. Backup, restoration and operational resilience

Implement database backups and evidence recovery.

Configure Railway volume backups.

Provide an encrypted off-platform PostgreSQL export using compatible PostgreSQL tools and a secure authenticated transfer.

Do not expose the database publicly for convenience.

Protect encryption keys and recovery credentials separately.

Provide tested restoration instructions.

Verify restored transaction records, inventory balances, journals, permissions, attachments and encrypted data.

Initial recovery objectives are a target maximum 24 hours of data loss and four-hour restoration, subject to actual testing and business approval.

Maintain a documented deployment rollback and database migration compatibility strategy.

A code rollback must not be assumed to reverse database changes.

Never reset a live database to resolve a deployment error.

Provide an outage procedure using numbered manual receipts and controlled later entry, with stock and payment reconciliation.

Document operational support, security incidents and recovery responsibilities.

## 40. Mandatory financial acceptance tests

Execute real tests using PostgreSQL.

Test A — Opening inventory: Add 10,000 litres at KSh 150. Expected stock 10,000 litres and inventory value KSh 1,500,000.

Test B — Basic sale: Sell 100 litres at KSh 180. Expected remaining stock 9,900 litres, revenue KSh 18,000, cost of goods sold KSh 15,000 and gross profit KSh 3,000.

Test C — Landed inventory costs: In an independent scenario, buy 10,000 litres for KSh 1,500,000 and add KSh 40,000 transport plus KSh 10,000 handling. Expected inventory value KSh 1,550,000 and landed unit cost KSh 155. Sell 1,000 litres at KSh 180. Expected revenue KSh 180,000, cost of goods sold KSh 155,000, gross profit KSh 25,000, remaining stock 9,000 litres and remaining value KSh 1,395,000.

Test D — Operating expenses: Using Test C, add KSh 12,000 operating expenses. Expected operating profit KSh 13,000. Acquisition transport and handling must not be deducted twice.

Test E — Employee expense claim: Submit KSh 500. Official expenses remain unchanged until approval and posting. Repeated posting must not duplicate the expense.

Test F — Reimbursement: Reimburse an approved employee-paid KSh 500 expense. Settle the obligation without creating another expense.

Test G — Payment discrepancy: Expected immediate collections KSh 180,000 and independently verified collections KSh 178,000. Expected unexplained shortfall KSh 2,000, assuming no legitimate timing differences.

Test H — Credit sale: Revenue and receivables increase while verified cash remains unchanged. Valid outstanding credit is not automatically missing cash.

Test I — Internal transfer: Move KSh 10,000 from cash to bank. Cash decreases and bank increases by the same amount. Revenue and operating expenses remain unchanged.

Test J — Cash reconciliation: Opening cash KSh 10,000, collected sales KSh 60,000 and cash expenditure KSh 5,000. Expected closing cash KSh 65,000. Physical cash KSh 63,000 produces negative variance of KSh 2,000.

Test K — Investigation: Owner opens historical investigation, employee replies and original sale remains unchanged. Unrelated historical information remains inaccessible.

Test L — Daily reset: Advance to the next business day. Employee totals reset, stock carries forward and historical records remain preserved.

Test M — Concurrent sales: With 100 litres available, two employees simultaneously sell 80 litres each. Only one sale succeeds. Remaining stock is 20 litres.

Test N — Duplicate submission: Submit identical sale twice with the same idempotency key. Only one sale and inventory deduction occur.

Test O — Weighted average: Buy 100 litres at KSh 150 and another 100 litres at KSh 170. Average cost is KSh 160. Sell 50 litres at KSh 180. Cost of goods sold is KSh 8,000 and gross profit KSh 1,000.

Test P — Price changes: Historical sales retain the original recorded prices after current prices change.

Test Q — Permissions: Employees cannot access buying costs, historical business reports, official expense ledgers, other employees' private claims, privileged stock additions or payment verification.

Test R — Tenant isolation: Manipulated identifiers cannot expose another business's information.

Test S — Correction: Correct an erroneous sale of 100 litres to 80 litres. The adjustment restores 20 litres relative to the incorrect balance, adjusts financial postings correctly and preserves the original record.

Test T — Period closing: Closed-period modifications are rejected. Reopening requires authority, reason and audit entry.

Test U — Recurring expense: A monthly rent template generates a draft or reminder, not a falsely recorded payment.

Test V — Statement matching: Duplicate external references are identified and ambiguous matches require confirmation.

Test W — Split payment: A KSh 5,000 sale paid using KSh 3,000 cash and KSh 2,000 mobile money must have correctly allocated payments and zero customer-reported outstanding balance. Verified receipts remain subject to reconciliation.

Test X — Network interruption: Interrupt the connection during submission and retry with the same identifier. No duplicate transaction or false confirmation.

Test Y — Notification failure: Simulate unavailable push or email. The committed financial transaction remains valid, in-app notification remains available and delivery status is recorded.

Test Z — Backup restoration: Restore database and attachments into an isolated environment. Verify inventory, financial records, permissions, communication and evidence.

## 41. Additional mandatory testing

Test invalid quantities, invalid decimal scales, negative amounts, large values, zero revenue, rounding residuals, zero remaining inventory value, shared expense allocation, overlapping cycles, late acquisition costs, refunds, partial reimbursements and duplicate statement imports.

Test account revocation, privilege escalation, cross-tenant relationships, invitation replay, MFA recovery replay, login rate limiting, CSRF, unauthorised attachment access, historical leakage, oversized uploads and spreadsheet formula injection.

Test concurrent price changes, concurrent claims approval, different payloads using the same idempotency key and lost HTTP responses after successful database commitment.

Test journal balance, trial balance, inventory control account reconciliation, receivables and payables reconciliation and expense claim liabilities.

Execute generated or property-based transaction sequences and verify financial invariants after each operation.

Test timezone boundaries, daylight saving where applicable, shift handover, credit ageing, mobile layouts, keyboard accessibility, reduced motion, PWA installation, offline behaviour, confidential cache protection, application restart, database persistence and backup restoration.

Provide actual executed commands, dependency versions, environment, timestamps, test counts and failures.

Do not mark tests as passed unless actually executed.

## 42. Development phases

Follow these phases sequentially.

Phase 0: Development tools, workspace, master specification, AGENTS.md and private Git repository.

Phase 1: Requirements, architecture, database schema, entity relationship diagram, permissions matrix, financial rules and API specification.

Phase 2: Initialise Django, React, TypeScript, Vite, Docker, PostgreSQL and testing environment.

Phase 3: Implement database and financial ledger foundation.

Phase 4: Implement authentication, owner creation, employee approvals, MFA, permissions and tenant isolation.

Phase 5: Implement products, inventory, stock purchases, pricing, sales, payment records, atomicity and correction foundation.

Phase 6: Implement landed costs, operating expenses, expense budgets, claims, allocations and reimbursements.

Phase 7: Implement payment accounts, actual receipts, manual reconciliation, CSV statement import and matching.

Phase 8: Implement transaction investigations, messages and in-app notifications.

Phase 9: Implement complete animated employee and owner dashboards and operational interfaces.

Phase 10: Implement financial periods, stock cycles, daily boundaries, expense allocations and reporting.

Phase 11: Implement PWA functionality, secure offline behaviour, Android and desktop installation.

Phase 12: Execute comprehensive automated tests, security checks, financial validation and independent quality review.

Phase 13: Prepare and deploy to Railway after explicit operator approval.

Phase 14: Validate the actual deployment, HTTPS, database persistence, real device installation, production security, backups and recovery.

Phase 15: Provide operational handover, owner setup, employee training, documentation and production release approval.

Never stop after planning.

The first working milestone must demonstrate secure login, product creation, stock receipt, a confirmed sale, balanced journal entries, correct employee and owner visibility and successful duplicate/concurrency tests.

## 43. Release priorities

Mandatory first production release:

Authentication, owner approval, MFA, role permissions, tenant isolation, product management, prices, stock purchases, inventory, landed costs, immutable sales, authoritative calculations, balanced ledger, cashier shifts, credit management, employee and owner dashboards, daily reset, expenses, employee claims, reimbursements, manual payment verification, reconciliation, investigations, in-app notifications, financial reports, stock cycles, corrections, responsive animations, PWA installation, security, backups, restoration and Railway deployment.

Optional enhancements:

Advanced automatic bank matching, live M-PESA and bank integrations, advanced Web Push, external email delivery, complex retrospective costing, advanced forecasting, multi-branch transfers, manufacturing production workflows, native mobile applications, payroll processing, statutory tax integrations and commercial subscription billing.

Implement optional features only where validated and affordable.

Disable unsupported features instead of displaying non-functional buttons.

Every mandatory incomplete or unverified requirement blocks unrestricted production use.

## 44. Required deliverables

Deliver the complete organised source-code repository, frontend, backend, database migrations, architecture diagram, entity relationship diagram, database dictionary, API specification, permissions matrix, financial rules, all mandatory business modules, animated dashboards, PWA, automated tests, actual executed test evidence, security validation report, Railway deployment configuration, deployment guide, Android installation guide, desktop installation guide, owner instructions, employee instructions, backup and recovery guide, cost report, release checklist, known limitations and future enhancement roadmap.

Maintain the following documentation:

- docs/BUILD_STATE.md
- docs/REQUIREMENTS_MATRIX.md
- docs/ARCHITECTURE.md
- docs/DATABASE.md
- docs/FINANCIAL_RULES.md
- docs/API.md
- docs/PERMISSIONS.md
- docs/SECURITY.md
- docs/TEST_RESULTS.md
- docs/DEPLOYMENT.md
- docs/BACKUP_RESTORE.md
- docs/OWNER_GUIDE.md
- docs/EMPLOYEE_GUIDE.md
- docs/RELEASE_CHECKLIST.md

## 45. Independent quality review

Before declaring completion, review all requirements, financial calculations, stock valuation, expense classifications, reimbursements, payment reconciliation, internal transfers, concurrency controls, historical access, attachment security, authentication, database migrations, notifications, interfaces, accessibility, mobile usability, resource usage and recovery procedures.

Run the complete test suite.

Run Django production deployment checks.

Execute frontend production build, type checking and dependency security checks.

Prepare a final report using:

PASS — Implemented and successfully verified.

FAIL — Mandatory requirement missing or failed validation.

NOT VERIFIED — Required validation could not be performed.

For optional incomplete features, clearly state that they are not implemented or not verified.

Report actual deployment status and measured or estimated operating costs separately.

Require owner acceptance and an appropriate accountant's review of the financial rules before live financial use.

## 46. Ongoing execution and checkpoints

After every development phase:

1. Inspect implemented files.
2. Run relevant tests.
3. Correct discovered problems.
4. Update the requirements traceability matrix.
5. Update docs/BUILD_STATE.md.
6. Record actual test results.
7. Identify remaining work.
8. Continue the next safe local development phase.

Do not remove failing tests to claim successful implementation.

Do not bypass permission checks or financial validation.

Do not request production credentials during routine development.

Never perform unapproved destructive operations, deployments, billing changes or source-code pushes.

When development resumes in a new Codex session, inspect the existing repository and continue from the next incomplete milestone.

## 47. Final execution instruction

Build OperiLedger as a genuinely useful, innovative, professional, secure, affordable and installable business operating system.

Every sale must be recorded once and automatically update all relevant inventory, financial, payment, employee, owner and reporting records.

Every important business transaction must be traceable.

Every financial calculation must be explainable.

Every sensitive operation must be authorised.

Every discrepancy must be reviewable.

Every expense must be correctly classified.

Every correction must retain the original history.

Every dashboard metric must derive from reliable authoritative records.

Prioritise real working functionality, modern interface design, financial integrity, security, accessibility and affordability.

Read all existing project requirements.

Begin actual implementation in the current Visual Studio Code workspace immediately.

Do not finish with a theoretical explanation.

Implement, test, validate, correct, document and prepare the actual application for controlled deployment and business use.