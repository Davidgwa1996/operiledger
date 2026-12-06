"""Restricted settings for a local encrypted restore drill and its disposable signing keys."""
import os
import re

from django.core.exceptions import ImproperlyConfigured

# The base test settings reject external hosts and discard any inherited runtime URL.
from .test import *

target = os.environ["OL_DRILL_DB"]
if not re.fullmatch(r"(?:drill|restore)_[a-f0-9]{32}", target):
    raise ImproperlyConfigured("The recovery drill accepts only a generated synthetic source or restore database")
DATABASES["default"]["NAME"] = target
SECRET_KEY = os.environ["OL_DRILL_SIGNING"]
FIELD_ENCRYPTION_KEY = os.environ["OL_DRILL_FIELD"]
ALLOWED_HOSTS = ["testserver", "localhost"]
