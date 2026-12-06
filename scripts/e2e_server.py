"""Run a synthetic browser fixture in a dedicated schema of the private test database."""
import json
import os
from pathlib import Path
import secrets
import signal
import sys
from uuid import uuid4

import django
from django.conf import settings
from django.core.management import call_command
from django.db import connection, connections, transaction
from psycopg import connect, sql


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def main():
    if os.environ.get("DJANGO_SETTINGS_MODULE") != "config.settings.test":
        raise RuntimeError("Browser tests require config.settings.test.")
    django.setup()
    config = settings.DATABASES["default"]
    if (config["HOST"], config["USER"], config["NAME"]) != ("test-db", "test_runner", "operiledger_test"):
        raise RuntimeError("Browser tests require the private synthetic test database.")
    schema = "browser_" + uuid4().hex
    with connection.cursor() as cursor:
        cursor.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    connection.close()
    config.setdefault("OPTIONS", {})["options"] = "-c search_path=" + schema
    def stop_server(signum, frame):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, stop_server)
    try:
        call_command("migrate", verbosity=0, interactive=False)
        credentials = seed_business("browser", "Browser test shop")
        credentials["financial"] = seed_business("financial", "Fictional acceptance forecourt")
        fixture_path = Path(os.environ["OPERILEDGER_E2E_FIXTURE"])
        descriptor = os.open(fixture_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w") as fixture:
            json.dump(credentials, fixture)
        call_command("runserver", "127.0.0.1:8765", use_reloader=False, verbosity=0)

    finally:
        connections.close_all()
        # Use a fresh maintenance connection with the already checked synthetic
        # identity. Never enumerate or delete another test run's schemas.
        with connect(host=config["HOST"], port=config.get("PORT") or 5432,
                     dbname=config["NAME"], user=config["USER"], password=config["PASSWORD"],
                     autocommit=True, options="-c lock_timeout=5000 -c statement_timeout=15000") as cleanup:
            cleanup.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
        print("Removed browser fixture schema: " + schema, flush=True)


@transaction.atomic
def seed_business(tag, business_name):
    from apps.accounts.factors import enrollment_secret
    from apps.accounts.models import Membership, User
    from apps.business.models import Business

    result = {}
    for role in ("owner", "employee"):
        email = f"{role}@{tag}.example.test"
        password = secrets.token_urlsafe(32)
        user = User.objects.create_user(email, password, name=f"Browser {role}")
        result[role] = {"email": email, "password": password}
        if role == "owner":
            business = Business.objects.create(name=business_name, owner=user)
            result[role]["totp_secret"] = enrollment_secret(user)
            user.totp_confirmed = True
            user.save(update_fields=["totp_confirmed"])
        Membership.objects.create(user=user, business=business, role=role, status="approved")
    return result


if __name__ == "__main__":
    main()
