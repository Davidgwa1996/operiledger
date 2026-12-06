from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        user = self.model(email=email.strip().lower(), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def get_by_natural_key(self, username):
        return super().get_by_natural_key(username.strip().lower())


class User(AbstractBaseUser):
    email = models.EmailField(unique=True)
    name = models.CharField(max_length=120, blank=True)
    is_active = models.BooleanField(default=True)
    totp_ciphertext = models.BinaryField(default=bytes, editable=False)
    totp_confirmed = models.BooleanField(default=False)
    last_totp_step = models.BigIntegerField(default=-1, editable=False)

    USERNAME_FIELD = "email"
    objects = UserManager()

    class Meta:
        constraints = [models.UniqueConstraint(Lower("email"), name="identity_email_ci")]


class Membership(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner"
        CO_OWNER = "co_owner", "Co-owner"
        MANAGER = "manager"
        EMPLOYEE = "employee"

    class Status(models.TextChoices):
        PENDING = "pending"
        APPROVED = "approved"
        REJECTED = "rejected"
        SUSPENDED = "suspended"
        REVOKED = "revoked"

    business = models.ForeignKey("business.Business", on_delete=models.PROTECT)
    user = models.ForeignKey(User, on_delete=models.PROTECT)
    role = models.CharField(max_length=10, choices=Role, default=Role.EMPLOYEE)
    status = models.CharField(max_length=10, choices=Status, default=Status.PENDING)
    permissions = models.JSONField(default=list)
    session_version = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["business", "user"], name="member_business_user"),
            models.UniqueConstraint(fields=["business", "id"], name="member_business_id"),
            models.UniqueConstraint(fields=["business"], condition=Q(role="owner"), name="single_business_owner"),
            models.CheckConstraint(condition=Q(role__in=["owner", "co_owner", "manager", "employee"]), name="member_role_valid"),
            models.CheckConstraint(condition=Q(status__in=["pending", "approved", "rejected", "suspended", "revoked"]), name="member_status_valid"),
        ]


class Invitation(models.Model):
    business = models.ForeignKey("business.Business", on_delete=models.PROTECT)
    email = models.EmailField()
    role = models.CharField(max_length=10, choices=Membership.Role)
    digest = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True)
    issued_by = models.ForeignKey(Membership, on_delete=models.PROTECT)
    verified_flow = models.BooleanField(default=False)
    grants = models.JSONField(default=list)
    revoked_at = models.DateTimeField(null=True)


class RecoveryCode(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="recovery_codes")
    digest = models.CharField(max_length=64, unique=True)
    used_at = models.DateTimeField(null=True)


class SecurityEvent(models.Model):
    business = models.ForeignKey("business.Business", on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    subject = models.ForeignKey(User, related_name="+", on_delete=models.PROTECT)
    action = models.CharField(max_length=64)
    details = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["business", "-created_at"], name="sec_event_business_time")]


class AuthThrottle(models.Model):
    digest = models.CharField(max_length=64, primary_key=True)
    window_start = models.DateTimeField()
    attempts = models.PositiveIntegerField(default=0)
