"""Create development-only secrets without printing them or replacing an existing file."""
import base64
from pathlib import Path
import secrets


def initialize():
    path = Path(__file__).resolve().parents[1] / ".env"
    if path.exists():
        print("Existing local .env retained.")
        return
    values = {
        "DJANGO_SECRET_KEY": secrets.token_urlsafe(64),
        "FIELD_ENCRYPTION_KEY": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
        "POSTGRES_PASSWORD": secrets.token_urlsafe(32),
        "OPERILEDGER_TEST_PASSWORD": secrets.token_urlsafe(32),
    }
    with path.open("x", encoding="utf-8") as stream:
        for name, value in values.items():
            stream.write(f"{name}={value}\n")
    print("Created ignored local .env with independent development and test secrets.")


if __name__ == "__main__":
    initialize()
