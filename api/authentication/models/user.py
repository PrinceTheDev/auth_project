from django.db import models as dj_models
from django.db.models.functions import Lower
from django.core.exceptions import ValidationError
from django.contrib.auth.models import AbstractUser
from includes.helpers import PrimaryKeyMixin, DateHistoryMixin
from .manager import CustomUserManager

import re
from datetime import timedelta
from django.utils import timezone


"""
This module defines the custom user model for the
authentication system.
"""

OTP_COOLDOWN = timedelta(minutes=5)  # Cooldown period for requesting a new OTP
NAME_PATTERN = re.compile(r"[^\W\d_]+(?:[ '’-][^\W\d_]+)*")


class User(AbstractUser, PrimaryKeyMixin, DateHistoryMixin):
    username = None

    email = dj_models.EmailField(unique=True)
    phone = dj_models.CharField(max_length=15, blank=True, null=True)
    profile_picture = dj_models.ImageField(upload_to="", blank=True, null=True)
    last_login_ip = dj_models.GenericIPAddressField(blank=True, null=True)
    is_active = dj_models.BooleanField(default=True)
    is_superuser = dj_models.BooleanField(default=False)
    failed_login_attempts = dj_models.IntegerField(default=0)
    email_verification_datetime = dj_models.DateTimeField(blank=True, null=True)
    phone_verification_datetime = dj_models.DateTimeField(blank=True, null=True)
    is_locked = dj_models.BooleanField(default=False)
    locked_until = dj_models.DateTimeField(blank=True, null=True)

    objects = CustomUserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"
        db_table = "user"
        constraints = [
            dj_models.UniqueConstraint(
                Lower("email"),
                name="unique_user_email_case_insensitive",
            ),
        ]

    def __str__(self):
        return self.email

    def save(self, *args, **kwargs):
        self.clean_names()
        super().save(*args, **kwargs)

    def validate_name(self, value: str) -> str:
        value = value.strip()

        if len(value) < 2 or len(value) > 50:
            raise ValidationError("Name must be between 2 and 50 characters")

        if not NAME_PATTERN.fullmatch(value):
            raise ValidationError("Name contains invalid characters")

        return value

    def clean_names(self):
        if self.first_name:
            self.first_name = self.validate_name(self.first_name)
        if self.last_name:
            self.last_name = self.validate_name(self.last_name)

    def get_full_names(self):
        return " ".join(filter(None, [self.first_name, self.last_name]))

    @property
    def is_email_verified(self) -> bool:
        return self.email_verification_datetime is not None

    # @property
    # def is_phone_verified(self) -> bool:
    #     return self.phone_verification_datetime is not None

    def can_request_new_otp(self, service) -> bool:
        latest = self.otp_tokens.filter(service=service).order_by("-created_at").first()
        return latest is None or timezone.now() - latest.created_at >= OTP_COOLDOWN
