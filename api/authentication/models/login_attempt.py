from django.db import models as dj_models
from django.conf import settings


"""
Model set for rate limiting and tracking failed login attempts.
"""


class LoginAttempt(dj_models.Model):
    user = dj_models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=dj_models.SET_NULL,
        related_name="login_attempts",
        null=True,
        blank=True,
    )
    email = dj_models.EmailField(db_index=True)
    ip_address = dj_models.GenericIPAddressField()
    created_at = dj_models.DateTimeField(auto_now_add=True)
    is_successful = dj_models.BooleanField(default=False)

    class Meta:
        db_table = "login_attempts"
