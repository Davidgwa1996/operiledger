"""Exercise actual pg_dump + authenticated encryption + fresh PostgreSQL recovery on synthetic data."""
import re
import base64
import os
import secrets
import subprocess
import tempfile
import time
from pathlib import Path
from uuid import uuid4

from local_recovery import COMPOSE, ROOT, TEST, backup_archive, pg, restore_archive

SQL = """
SELECT count(*) FROM pg_catalog.pg_tables WHERE schemaname = 'public';
SELECT count(*) FROM ledger_sale;
SELECT count(*) FROM ledger_journal;
SELECT count(*) FROM accounts_membership;
SELECT coalesce(sum(available),0),coalesce(sum(carrying_value),0) FROM ledger_product;
SELECT coalesce(sum(debit),0),coalesce(sum(credit),0) FROM ledger_journalline;
SELECT count(*), coalesce(sum(amount),0) FROM expenses_expense;
SELECT count(*), md5(coalesce(string_agg(encode(totp_ciphertext,'hex'), '' ORDER BY id),'')) FROM accounts_user;
"""


def signature(database):
    service, user, _ = TEST
    return subprocess.check_output(pg(service, "psql", "-X", "-At", "-v", "ON_ERROR_STOP=1",
                                      "-U", user, "-d", database, "-c", SQL))


def drop_drill_database(database):
    # Never accept the local business database, the shared test baseline, or an
    # externally supplied database name for destructive cleanup.
    if not re.fullmatch(r"(?:drill|restore)_[a-f0-9]{32}", database):
        raise ValueError("Refusing to drop a non-drill database")
    service, user, _ = TEST
    subprocess.run(pg(service, "dropdb", "--if-exists", "-U", user, database), check=True)


def main():
    start = time.monotonic()
    service, user, _ = TEST
    subprocess.run([*COMPOSE, "up", "-d", "--wait", service], check=True)
    original = "drill_" + uuid4().hex
    subprocess.run(pg(service, "createdb", "-U", user, original), check=True)
    print(f"Fresh synthetic recovery source: {original}", flush=True)
    child_env = os.environ.copy()
    ephemeral = {
        "OL_DRILL_SIGNING": secrets.token_urlsafe(64),
        "OL_DRILL_FIELD": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
        "OL_DRILL_ID": secrets.token_hex(12), "OL_DRILL_PASSWORD": secrets.token_urlsafe(32),
        "OL_DRILL_DB": original,
    }
    child_env.update(ephemeral)
    flags = [flag for name in ephemeral for flag in ("-e", name)]
    django = [*COMPOSE, "run", "--rm", "-T", "-e", "DJANGO_SETTINGS_MODULE=config.settings.recovery",
              *flags, "verify", "python", "manage.py"]
    try:
        subprocess.run([*django, "migrate", "--noinput"], check=True, env=child_env.copy())
        fixture = (ROOT / "scripts/recovery_fixture.py").read_bytes()
        subprocess.run([*django, "shell", "-c", "import sys; exec(sys.stdin.read())"],
                       input=fixture, env=child_env.copy(), check=True)
        expected = signature(original)
        with tempfile.TemporaryDirectory(prefix="ol-synthetic-restore-") as location:
            key = Path(location) / "drill.key"
            archive = Path(location) / "drill.olb"
            with key.open("xb") as target:
                target.write(secrets.token_bytes(32))
            backup_archive(service, user, original, key, archive)
            destination = restore_archive(key, archive)
            if signature(destination) != expected:
                raise RuntimeError("Restored record or financial control totals differ")
            child_env["OL_DRILL_DB"] = destination
            subprocess.run([*django, "shell", "-c", "import sys; exec(sys.stdin.read())"],
                           input=fixture, env=child_env.copy(), check=True)
        drop_drill_database(destination)
        drop_drill_database(original)
    except Exception:
        print(f"Recovery drill failed; synthetic source was {original}. Inspect test-db only.", flush=True)
        raise
    print(f"Local encrypted restore checked in {time.monotonic()-start:.1f}s. Both disposable databases removed.")


if __name__ == "__main__":
    main()
