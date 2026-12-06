import os

from .base import *

for name in ("DJANGO_ALLOWED_HOSTS", "DJANGO_CSRF_TRUSTED_ORIGINS"):
    if not os.environ.get(name):
        raise ValueError(f"{name} must be set in production")
if any("*" in host or host.startswith(".") for host in ALLOWED_HOSTS) or any(
    not origin.startswith("https://") or "*" in origin for origin in CSRF_TRUSTED_ORIGINS
):
    raise ValueError("Explicit HTTPS hosts and origins are required")
SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_REDIRECT_EXEMPT = [r"^health/(live|ready)$"]
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# Explicit opt-in for controlled hosted password-only sign-in.
PASSWORD_ONLY_AUTH = os.environ.get("PASSWORD_ONLY_AUTH", "0") == "1"

if os.environ.get("OWNER_SIGNUP_ENABLED") == "1":
    if OWNER_SIGNUP_PROVIDER not in {"brevo", "resend"} or not OWNER_SIGNUP_EMAIL_KEY or not OWNER_SIGNUP_FROM:
        raise ValueError("Owner registration requires a configured verification email provider")
    OWNER_SIGNUP_MODE = "email"
