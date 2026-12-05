"""Run only as a separate migration job with the schema-owner connection injected."""
import os
import sys

os.environ["DATABASE_URL"] = os.environ.pop("MIGRATION_DATABASE_URL")
os.execv(sys.executable, [sys.executable, "manage.py", "migrate", "--noinput"])
