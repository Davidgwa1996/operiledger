# Controlled Railway deployment

The local deployment definition uses the current Railway TypeScript SDK. It declares one application replica built from this repository's root Dockerfile and a PostgreSQL database pinned to the verified digest of Railway's SSL-enabled PostgreSQL 16 image. The application receives a separate runtime database URL. The readiness path is `/health/ready`. The provider manages the database volume, mounted at `/var/lib/postgresql/data`. [Local definition](../.railway/railway.ts) · [Railway infrastructure reference](https://docs.railway.com/infrastructure-as-code/reference) · [Railway PostgreSQL image](https://github.com/railwayapp-templates/postgres-ssl)

To inspect the declaration locally with Node 24, run `npm ci --prefix .railway --ignore-scripts` followed by `npm --prefix .railway run check`. This evaluates the local service definitions. A hosted plan and deployment have separate operator approval gates. Railway reads the TypeScript definition during its infrastructure plan/apply workflow. [Railway workflow](https://docs.railway.com/infrastructure-as-code)

Before approving a hosted plan, review the private source branch, region, database image, volume and billing estimate. Set the environment's shared `OPERILEDGER_RUNTIME_DATABASE_URL`, `OPERILEDGER_DJANGO_SECRET_KEY`, `OPERILEDGER_FIELD_ENCRYPTION_KEY`, `OPERILEDGER_ALLOWED_HOSTS` and `OPERILEDGER_CSRF_TRUSTED_ORIGINS` in private configuration. The runtime URL must identify a non-owner role on the private database. Supply the schema-owner URL only to the migration job. Apply `scripts/roles.sql` after migrations and verify runtime access. Use the linked staging environment's `railway config plan` to review the actual changes before approving any resource creation. Enable the public HTTPS origin and verify persistence and backups before opening financial access.

Release status and approval belong in BUILD_STATE.md. Prepare a private Railway project only after operator approval. Configure one application service from the root Dockerfile, final stage production, and a private PostgreSQL service with a persistent volume. Match the PostgreSQL major to local/CI before migrating. Start with one replica. Confirm the selected region, backup entitlement, projected usage and alerts in the account before activation.

| Variable | Production value source |
| --- | --- |
| DJANGO_SETTINGS_MODULE | config.settings.production |
| DJANGO_SECRET_KEY | Secret manager, randomly generated signing secret |
| FIELD_ENCRYPTION_KEY | Valid Fernet key from a separate recovery vault |
| DATABASE_URL | Private connection for a restricted runtime role |
| DJANGO_ALLOWED_HOSTS | Explicit Railway-generated or approved custom hostname and `healthcheck.railway.app` for the Railway readiness probe |
| DJANGO_CSRF_TRUSTED_ORIGINS | Exact HTTPS origin |
| PORT | Railway injected |
| WEB_CONCURRENCY | Start at 2, measure under synthetic workload |
| MIGRATION_DATABASE_URL | Inject into the controlled migration job only |

Set the Railway health check to /health/ready. The image binds Gunicorn to PORT. /health/live checks the process. Readiness checks database connectivity, migration state and the built frontend. Verify Railway proxy HTTPS handling and host routing before enabling business access. [Railway health checks](https://docs.railway.com/deployments/healthchecks)

Run `python /app/scripts/predeploy.py` from /app/backend in a dedicated private migration job using schema-owner credentials. For a shared service environment an operator must arrange separate credential injection before deploying. The web runtime must never receive the schema owner credential. Review SQL privileges after each schema change. Verify a restricted user cannot alter tables, disable triggers or change posted journals. Railway's pre-deploy step runs before web startup, in a separate container with private networking. [Railway pre-deploy documentation](https://docs.railway.com/deployments/pre-deploy-command)

Use expand-and-contract migrations. Preserve the old application's read/write compatibility during rollout. Take and verify a restorable backup first. If readiness fails, retain the previous compatible image and investigate the failed migration using a restored private copy. Record commit, image digest, schema version and recovery checkpoint for each release.

## Budget and measurements

On 4 December 2026 the local four-cashier benchmark confirmed 100 sales with 1,560.5 ms p95 latency. A separate Docker Desktop sample measured 107.6 MiB and 0.04% CPU for the preview app and 30.16 MiB and 18.25% CPU for its PostgreSQL container. The development database occupied 15 MB. These are point-in-time workstation measurements. Post-deployment billing and normal-load measurements require the approved hosting environment.

The operating target is USD 10/month. No hosting expenditure or deployed workload has been measured. Before release record plan fees, app CPU/RAM, Postgres storage, transfer, backup costs, taxes and billing alerts. Record actual usage after deployment. A hard spending cap may interrupt service. Keep the financial and recovery controls intact.
