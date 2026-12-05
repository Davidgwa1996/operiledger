from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from .factors import digest
from .models import AuthThrottle

WINDOW = timedelta(minutes=10)


def allow_attempt(request, account, account_limit=12):
    now = timezone.now()
    # REMOTE_ADDR comes from the HTTP server. A shared reverse proxy shares the IP limit.
    # A client-supplied forwarded-for header is never a trustworthy rate-limit identity.
    keys = [(digest("throttle-ip", request.META.get("REMOTE_ADDR", "")), 100),
            (digest("throttle-account", account.lower()), account_limit)]
    with transaction.atomic():
        for key, limit in keys:
            counter, _ = AuthThrottle.objects.select_for_update().get_or_create(
                digest=key, defaults={"window_start": now},
            )
            if now - counter.window_start >= WINDOW:
                counter.window_start = now
                counter.attempts = 0
            if counter.attempts >= limit:
                return False
            counter.attempts += 1
            counter.save(update_fields=["window_start", "attempts"])
        if counter.attempts == 1:
            # Bounded cleanup amortises storage for anonymous rate-limit identities.
            expired = list(AuthThrottle.objects.filter(window_start__lt=now - WINDOW * 2)
                           .order_by("window_start").values_list("pk", flat=True)[:16])
            AuthThrottle.objects.filter(pk__in=expired, window_start__lt=now - WINDOW * 2).delete()
    return True
