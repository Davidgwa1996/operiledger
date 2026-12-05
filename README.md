# OperiLedger

A same-origin business inventory and financial ledger application built with Django, PostgreSQL and React. The implementation and acceptance status are tracked in [the development checkpoint](docs/BUILD_STATE.md) and [requirements matrix](docs/REQUIREMENTS_MATRIX.md).

## Local development

From the repository's PowerShell terminal, start Docker Desktop using Linux containers. Run the following to build the application, keep the database across restarts and prepare the fictional fuel business.

```powershell
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/start-local.ps1 -Demo
```

Open the URL printed by the script after the readiness checks. This workstation publishes http://localhost:18000/. Fresh checkouts default to 8000. The ignored local `.env` can set `OPERILEDGER_HTTP_PORT`.

### Demo sign-in

In a private interactive terminal, activate the roles you want to try. Each command prompts for a password of at least 12 characters. For the owner, enter the setup key into a TOTP authenticator and confirm its code. Save the single-use recovery codes in your password manager.

```powershell
docker compose exec app python manage.py seed_demo --activate owner
docker compose exec app python manage.py seed_demo --activate employee
```

Use `owner@demo.operiledger.invalid` with your chosen password and the **next** authenticator code, or `employee@demo.operiledger.invalid` with the employee password. Repeated startup retains your accounts and transactions. On an empty development database where you want your own initial business instead, omit `-Demo` and run `docker compose exec app python manage.py bootstrap_owner`.

### Restart and checks

```powershell
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/stop-local.ps1
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/start-local.ps1
powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/check-local.ps1
docker compose run --rm --build verify python -m pytest -q
docker compose exec app python manage.py verify_ledger
docker compose logs -f app
```

For backend-only work use `docker compose build tools` then `docker compose run --rm tools python -m pytest`. The tools profile mounts backend source into the test container. To work on the frontend separately use Node LTS, run `npm ci` in `frontend`, then `npm run dev`. The development server proxies /api to Django. The compiled application is served by Django on the same origin.

Deployment and production use are gated by [the release checklist](docs/RELEASE_CHECKLIST.md).
