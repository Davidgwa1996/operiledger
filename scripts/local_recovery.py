"""Backup and isolated restore drill for the two named local Compose databases."""
import argparse
import os
import re
from pathlib import Path
import secrets
import subprocess
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ["docker", "compose", "-f", str(ROOT / "compose.yaml")]
TEST = ["test-db", "test_runner", "operiledger_test"]
DEV = ["db", "operiledger", "operiledger_local"]


def pg(service, *command):
    return [*COMPOSE, "exec", "-T", service, *command]


def cipher(mode, key):
    return ["docker", "run", "--rm", "-i", "--network", "none", "--read-only",
            "--tmpfs", "/tmp:rw,noexec,nosuid,mode=1777",
            "--mount", f"type=bind,src={key.resolve()},dst=/run/archive-key,readonly",
            "operiledger-tools:local", "python", "-m", "config.archive", mode, "/run/archive-key"]


def connect_processes(first, second, *, src=None, dest=None):
    with subprocess.Popen(first, stdin=src, stdout=subprocess.PIPE) as producer:
        try:
            with subprocess.Popen(second, stdin=producer.stdout, stdout=dest) as consumer:
                producer.stdout.close()
                result = consumer.wait()
        finally:
            producer.stdout.close()
        if producer.wait() or result:
            raise RuntimeError("Archive pipeline failed")


def backup_archive(service, user, database, key, archive):
    # The public CLI can only select TEST or DEV. The recovery drill may use its
    # own generated source database on the isolated test service.
    identity = (service, user, database)
    if identity not in (tuple(TEST), tuple(DEV)) and not (
        (service, user) == tuple(TEST[:2]) and re.fullmatch(r"drill_[a-f0-9]{32}", database)
    ):
        raise ValueError("Unsupported local backup source")
    if key.stat().st_size != 32:
        raise ValueError("Backup key must be 32 bytes")
    temp = archive.with_name(archive.name + "." + uuid4().hex + ".partial")
    try:
        with temp.open("xb") as stream:
            connect_processes(pg(service, "pg_dump", "-Fc", "--no-owner", "--no-acl", "-U", user, database),
                              cipher("encrypt", key), dest=stream)
        os.link(temp, archive)
    finally:
        temp.unlink(missing_ok=True)
    print("Encrypted archive complete.")


def restore_archive(key, archive):
    if key.stat().st_size != 32:
        raise ValueError("Backup key must be 32 bytes")
    service, user, _ = TEST
    database = "restore_" + uuid4().hex
    subprocess.run(pg(service, "createdb", "-U", user, database), check=True)
    try:
        with archive.open("rb") as archived:
            connect_processes(cipher("decrypt", key), pg(service, "pg_restore", "--single-transaction",
                              "--exit-on-error", "--no-owner", "--no-acl", "-U", user, "-d", database), src=archived)
    except Exception:
        print(f"Restore failed; isolated target retained for inspection: {database}", flush=True)
        raise
    print(f"Restored into a fresh, isolated database: {database}")
    return database


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("keygen", "backup", "restore-test"))
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--source", choices=("test", "local"), default="test")
    options = parser.parse_args()
    if options.operation == "keygen":
        with options.key.open("xb") as target:
            target.write(secrets.token_bytes(32))
        return
    if options.archive is None or options.key.stat().st_size != 32:
        parser.error("Supply an archive and a separate 32-byte key file")
    start = time.monotonic()
    if options.operation == "backup":
        service, user, database = TEST if options.source == "test" else DEV
        backup_archive(service, user, database, options.key, options.archive)
    else:
        restore_archive(options.key, options.archive)
    print(f"Elapsed: {time.monotonic()-start:.1f} seconds")


if __name__ == "__main__":
    main()
