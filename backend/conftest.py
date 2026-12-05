from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from config.test_settings_guard import is_local_test_database


def pytest_sessionstart(session):
    db = settings.DATABASES["default"]
    if settings.SETTINGS_MODULE != "config.settings.test" or not is_local_test_database(db):
        raise ImproperlyConfigured("Tests require the isolated PostgreSQL service.")
