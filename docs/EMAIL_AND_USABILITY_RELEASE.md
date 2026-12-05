# Email and usability release candidate — 5 December 2026

This incremental source patch follows the previous registration update. It changes signup email transport and UX, not the financial transaction services or schema. Apply only against the compatible source snapshot. Do not expose public registration until real delivery and all required reviews pass.

## Local real email

1. Create a Brevo Free account; verify a sender email you control under Settings > Senders, Domains, IPs > Senders. Request transactional sending activation if needed. A free-mail sender may be rewritten by Brevo; reliable delivery is not guaranteed without an authenticated domain. Use a standard API key with the minimum transactional email permissions, not an SMTP or MCP key. Keep it secret.
2. In VS Code open the existing ignored `.env`, retain all existing values, and add/update each of the following once (replace placeholders in the file, never in Git or chat):

```dotenv
OWNER_SIGNUP_ENABLED=1
OWNER_SIGNUP_PROVIDER=brevo
OWNER_SIGNUP_EMAIL_KEY=YOUR_PRIVATE_BREVO_API_KEY
OWNER_SIGNUP_FROM=YOUR_VERIFIED_SENDER_EMAIL
OWNER_SIGNUP_DAILY_LIMIT=240
```

3. Run `powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/start-local.ps1`. `curl.exe http://localhost:18000/api/v1/auth/owner-signup` should report mode email. This is a configuration check, not a delivery test.
4. Open `http://localhost:18000/register` in an InPrivate browser, enter a real mailbox you control, and receive the six-digit code. Use the same browser for the entire registration. Enter the latest code within 20 minutes, create the fictional business, enroll MFA, save recovery codes securely and sign in with a fresh authenticator code. Verify a second mailbox at a different provider. Check Brevo transactional logs for delivery or rejection. Never share email codes, API keys, passwords or TOTP keys.
5. If you need the original local-only operator-assisted registration, set `OWNER_SIGNUP_ENABLED=0` in `.env` and restart. The local command `issue_owner_signup` is not usable in email or production mode. The production default remains closed.

The app uses fixed HTTPS endpoints. Brevo accepts a verified sender, a recipient, a subject and plain-text body. The code is random, HMAC-protected in server session storage and bound to the email and browser; expiry is 20 minutes, resend invalidates the previous challenge, and existing database-backed throttle limits sends to 3 per recipient and verification to 5 per recipient per 10-minute window. The global signup delivery cap defaults to 240 per UTC day (max 250) including failed attempts. Brevo's own quota, retries, other uses and reset time may differ; review the provider account and monitor abuse. Existing shared-proxy IP throttling can affect legitimate users; validate real traffic in staging. Registration does not prove a business is legally registered. Employee invitations continue under existing approval rules, not this owner signup transport.

## Validation

Use this package's Run-validation.ps1 from the project root. It uses isolated test-db for backend/e2e tests. New tests check Brevo HTTPS payload, code delivery failure, browser binding, expiry, resend, attempts, global budget and complete email-mode account creation. The UI test checks numeric code and resend. These are not claims that the suite has passed. Validate old accounts, tenant separation, mobile and desktop, financial benchmark, and recovery. Verify actual email provider delivery manually. Conduct usability sessions with representative owners and cashiers; do not claim WCAG conformance without testing. All features must be reviewed by an appropriate accountant and security reviewer before production. The patch includes English copy, not translation/audio assistance.

## Hosting

Follow docs/DEPLOYMENT.md and docs/BACKUP_RESTORE.md, retaining restricted runtime database credentials and separate migration credentials. Use approved staging only initially. Keep OWNER_SIGNUP_ENABLED unset/0 until public signup controls pass. In Railway service Variables set OWNER_SIGNUP_PROVIDER, OWNER_SIGNUP_EMAIL_KEY, OWNER_SIGNUP_FROM, OWNER_SIGNUP_DAILY_LIMIT (as above) and only then enable signup for controlled tests. Do not store the key in repository files or `.railway/railway.ts`. If applying IaC, ensure it preserves private dashboard variables; preview the plan before applying. Verify provider approval, sender deliverability, MFA, quotas and abuse protections. A Railway domain is for hosting the web app, not sender-domain authentication. If testing fails, close signup rather than bypassing email verification. Verify HTTPS, backup restoration, production cost, privacy notices, real device installation and owner acceptance before live trading.
