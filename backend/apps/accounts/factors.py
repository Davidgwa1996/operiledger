import hashlib
import hmac
import secrets

import pyotp
from cryptography.fernet import Fernet
from django.conf import settings
from django.utils import timezone

from .models import RecoveryCode, SecurityEvent


def digest(purpose, value):
    return hmac.new(settings.SECRET_KEY.encode(), f"{purpose}:{value}".encode(), hashlib.sha256).hexdigest()


def enrollment_secret(user):
    cipher = Fernet(settings.FIELD_ENCRYPTION_KEY)
    if user.totp_ciphertext:
        return cipher.decrypt(bytes(user.totp_ciphertext)).decode()
    secret = pyotp.random_base32()
    user.totp_ciphertext = cipher.encrypt(secret.encode())
    user.save(update_fields=["totp_ciphertext"])
    return secret


def consume_totp(user, code):
    if not user.totp_ciphertext or not (code.isascii() and code.isdigit() and len(code) == 6):
        return False
    totp = pyotp.TOTP(enrollment_secret(user))
    step = int(timezone.now().timestamp()) // totp.interval
    for candidate in (step, step - 1, step + 1):
        if candidate > user.last_totp_step and hmac.compare_digest(totp.generate_otp(candidate), code):
            user.last_totp_step = candidate
            user.totp_confirmed = True
            user.save(update_fields=["last_totp_step", "totp_confirmed"])
            return True
    return False


def recovery_codes(user):
    codes = [secrets.token_hex(12) for _ in range(8)]
    RecoveryCode.objects.bulk_create([RecoveryCode(user=user, digest=digest("recovery", code)) for code in codes])
    return codes


def consume_recovery(user, code):
    if len(code) != 24:
        return False
    return bool(RecoveryCode.objects.filter(
        user=user, digest=digest("recovery", code), used_at__isnull=True,
    ).update(used_at=timezone.now()))


def audit(member, action, subject=None, **details):
    from uuid import NAMESPACE_URL, uuid5

    from apps.ledger.posting import event_fields, log_event

    event = SecurityEvent.objects.create(
        business_id=member.business_id, actor_id=member.user_id,
        subject_id=subject.pk if subject else member.user_id, action=action, details=details,
    )
    if action != "signed_in":
        event_id = uuid5(NAMESPACE_URL, f"operiledger:security:{event.business_id}:{event.pk}")
        log_event(event_fields(member), "registration" if action == "membership_requested" else "security", event_id)
    return event
