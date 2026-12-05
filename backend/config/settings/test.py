import os
import secrets

from cryptography.fernet import Fernet
from django.core.exceptions import ImproperlyConfigured

if os.environ.get("OPERILEDGER_TEST_HOST") != "test-db":
    raise ImproperlyConfigured("Tests require the isolated Compose test-db service")
os.environ["DATABASE_URL"] = "postgresql://test_runner@test-db:5432/operiledger_test"
os.environ["DJANGO_SECRET_KEY"] = secrets.token_urlsafe(64)
os.environ["FIELD_ENCRYPTION_KEY"] = Fernet.generate_key().decode()
from .base import *

DATABASES["default"]["PASSWORD"] = os.environ["OPERILEDGER_TEST_PASSWORD"]
DATABASES["default"]["TEST"] = {"NAME": "test_operiledger"}
