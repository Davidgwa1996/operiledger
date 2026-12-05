from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models


def validate_timezone(value):
    try:
        ZoneInfo(value)
    except (ValueError, ZoneInfoNotFoundError) as exc:
        raise ValidationError("Use a valid IANA timezone.") from exc


class Business(models.Model):
    name = models.CharField(max_length=160)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="owned_businesses")
    currency = models.CharField(max_length=3, default="KES", validators=[RegexValidator(r"^[A-Z]{3}$")])
    timezone = models.CharField(max_length=64, default="Africa/Nairobi", validators=[validate_timezone])
    category = models.CharField(max_length=100, blank=True)
    operating_hours = models.JSONField(default=dict)
    financial_settings = models.JSONField(default=dict)
    inventory_settings = models.JSONField(default=dict)
    notification_preferences = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)


class Location(models.Model):
    business = models.ForeignKey(Business, on_delete=models.PROTECT, related_name="locations")
    name = models.CharField(max_length=120)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["business", "name"], name="business_location_name")]


class BusinessLogo(models.Model):
    business = models.OneToOneField(Business, on_delete=models.PROTECT, primary_key=True)
    image = models.BinaryField()
