"""Backup and isolated restore drill for the two named local Compose databases."""
import argparse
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
        # Exclusively create staging and final files. An interrupted dump is never published.
        temp = options.archive.with_name(options.archive.name + "." + uuid4().hex + ".partial")
        import os
        try:
            with temp.open("xb") as stream:
                connect_processes(pg(service, "pg_dump", "-Fc", "--no-owner", "--no-acl", "-U", user, database),
                                  cipher("encrypt", options.key), dest=stream)
            os.link(temp, options.archive)
        finally:
            temp.unlink(missing_ok=True)
        print("Encrypted archive complete.")
    else:
        service, user, _ = TEST
        database = "restore_" + uuid4().hex
        subprocess.run(pg(service, "createdb", "-U", user, database), check=True)
        with options.archive.open("rb") as archived:
            connect_processes(cipher("decrypt", options.key), pg(service, "pg_restore", "--single-transaction",
                              "--exit-on-error", "--no-owner", "--no-acl", "-U", user, "-d", database), src=archived)
        print(f"Restored into a fresh, isolated database: {database}")
    print(f"Elapsed: {time.monotonic()-start:.1f} seconds")


if __name__ == "__main__":
    main()
