"""Exercise actual pg_dump + authenticated encryption + fresh PostgreSQL recovery on synthetic data."""
import re
import base64
import os
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from local_recovery import COMPOSE, ROOT, TEST, pg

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


def main():
    # The integration database has fixed network identity. Production URLs are ignored.
    start = time.monotonic()
    _, _, original = TEST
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
    subprocess.run([*django, "migrate", "--noinput"], check=True, env=child_env)
    fixture = (ROOT / "scripts/recovery_fixture.py").read_bytes()
    subprocess.run([*django, "shell", "-c", "import sys; exec(sys.stdin.read())"],
                   input=fixture, env=child_env, check=True)
    expected = signature(original)
    with tempfile.TemporaryDirectory(prefix="ol-synthetic-restore-") as location:
        cmd = [sys.executable, str(ROOT / "scripts/local_recovery.py")]
        key = ["--key", str(Path(location) / "drill.key")]
        archive = ["--archive", str(Path(location) / "drill.olb")]
        subprocess.run([*cmd, "keygen", *key], check=True)
        subprocess.run([*cmd, "backup", *key, *archive], check=True)
        report = subprocess.check_output([*cmd, "restore-test", *key, *archive], text=True)
        match = re.search(r"restore_[a-f0-9]{32}", report)
        if not match:
            raise RuntimeError("No restored database returned")
        destination = match[0]
        if signature(destination) != expected:
            raise RuntimeError("Restored record or financial control totals differ")
        child_env["OL_DRILL_DB"] = destination
        subprocess.run([*django, "shell", "-c", "import sys; exec(sys.stdin.read())"],
                       input=fixture, env=child_env, check=True)
        print(f"Local encrypted restore checked in {time.monotonic()-start:.1f}s. Target {destination}.")


if __name__ == "__main__":
    main()
