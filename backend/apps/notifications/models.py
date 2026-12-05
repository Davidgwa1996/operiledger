from django.db import models

from apps.ledger.models import PROTECT, TenantRecord


class Notice(TenantRecord):
    event = models.ForeignKey("ledger.OutboxEvent", on_delete=PROTECT)
    recipient = models.ForeignKey("accounts.Membership", on_delete=PROTECT)
    title = models.CharField(max_length=120)
    category = models.CharField(max_length=40)
    severity = models.CharField(max_length=12, default="info")
    target = models.CharField(max_length=60)
    read_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["event", "recipient"], name="notice_once_per_recipient")]
        indexes = [models.Index(fields=["business", "recipient", "read_at"])]


class NoticePreference(TenantRecord):
    member = models.OneToOneField("accounts.Membership", on_delete=PROTECT)
    muted_categories = models.JSONField(default=list)


class Delivery(TenantRecord):
    notice = models.ForeignKey(Notice, on_delete=PROTECT)
    channel = models.CharField(max_length=10)
    attempts = models.PositiveSmallIntegerField(default=0)
    status = models.CharField(max_length=18, default="pending")
    next_attempt = models.DateTimeField()
    error_code = models.CharField(max_length=32, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["notice", "channel"], name="notice_channel_once")]
        indexes = [models.Index(fields=["status", "next_attempt"])]
