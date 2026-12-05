import { database, defineRailway, github, project, service } from "railway/iac";

export default defineRailway((ctx) => {
  const postgres = database("postgres", "postgres", {
    image: "ghcr.io/railwayapp-templates/postgres-ssl:16@sha256:23ef97fcbcb56aa3e737cc4449f4bf81ea7c4fefe463dcae213e50c11edbb8cb",
    output: "DATABASE_URL",
    defaultMountPath: "/var/lib/postgresql/data",
  });
  const app = service("app", {
    source: github("Davidgwa1996/operiledger", { branch: "main" }),
    build: { builder: "DOCKERFILE", dockerfilePath: "Dockerfile" },
    replicas: 1,
    healthcheck: "/health/ready",
    healthcheckTimeout: 90,
    env: {
      DJANGO_SETTINGS_MODULE: "config.settings.production",
      WEB_CONCURRENCY: "2",
      DATABASE_URL: ctx.shared.OPERILEDGER_RUNTIME_DATABASE_URL,
      DJANGO_SECRET_KEY: ctx.shared.OPERILEDGER_DJANGO_SECRET_KEY,
      FIELD_ENCRYPTION_KEY: ctx.shared.OPERILEDGER_FIELD_ENCRYPTION_KEY,
      DJANGO_ALLOWED_HOSTS: ctx.shared.OPERILEDGER_ALLOWED_HOSTS,
      DJANGO_CSRF_TRUSTED_ORIGINS: ctx.shared.OPERILEDGER_CSRF_TRUSTED_ORIGINS,
    },
  });
  return project("OperiLedger", { resources: [app, postgres] });
});
