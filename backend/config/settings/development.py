from .base import *

# Only the loopback development preview can issue operator-assisted codes.
LOCAL_PASSWORD_ONLY = os.environ.get("LOCAL_PASSWORD_ONLY") == "1"
OWNER_SIGNUP_MODE = "local"
if os.environ.get("OWNER_SIGNUP_ENABLED") == "1" and os.environ.get("PUBLIC_DEMO_ENABLED") != "1":
    if OWNER_SIGNUP_PROVIDER not in {"brevo", "resend"} or not OWNER_SIGNUP_EMAIL_KEY or not OWNER_SIGNUP_FROM:
        raise ValueError("Owner registration email requires a configured provider")
    OWNER_SIGNUP_MODE = "email"

if os.environ.get("PUBLIC_DEMO_ENABLED") == "1":
    PUBLIC_DEMO_ENABLED = True
    OWNER_SIGNUP_MODE = "disabled"
