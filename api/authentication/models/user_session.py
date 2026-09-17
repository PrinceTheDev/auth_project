"""
Tracks active login sessions. Each session is bound to a refresh token's JTI
(never the token itself), plus the device and IP it was issued to.
"""

from django.conf import settings
from django.db import models as dj_models
from includes.helpers import PrimaryKeyMixin, DateHistoryMixin

from django.utils import timezone


class UserSession(PrimaryKeyMixin, DateHistoryMixin):
    user = dj_models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=dj_models.CASCADE,
        related_name="user_sessions",
    )
    refresh_token_jti = dj_models.CharField(max_length=64, unique=True)
    previous_jti = dj_models.CharField(
        max_length=64, null=True, default="", db_index=True
    )
    device_name = dj_models.CharField(max_length=255, blank=True)
    user_agent = dj_models.TextField(blank=True)
    ip_address = dj_models.GenericIPAddressField(null=True, blank=True)
    expires_at = dj_models.DateTimeField()
    last_used_at = dj_models.DateTimeField(null=True, blank=True)
    revoked_at = dj_models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "user_sessions"
        indexes = [dj_models.Index(fields=["user", "revoked_at"])]

    def __str__(self):
        return f"{self.user_id} · {self.device_name or 'unknown device'}"

    @property
    def is_active(self) -> bool:
        return self.revoked_at is None and self.expires_at > timezone.now()

    def revoke(self) -> None:
        if self.revoked_at is None:
            self.revoked_at = timezone.now()
            self.save(update_fields=["revoked_at", "updated_at"])
