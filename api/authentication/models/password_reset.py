from django.db import models as dj_models
from django.conf import settings


"""
One time tokens for password reset. Expires 1 hour from creation.
"""


class PasswordResetCreation(dj_models.Model):
    user = dj_models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=dj_models.CASCADE,
        related_name="password_reset_tokens"
    )
    token = dj_models.CharField(max_length=255, unique=True)
    created_at = dj_models.DateField(auto_now_add=True)
    expires_at = dj_models.DateTimeField()

    class Meta:
        db_table = "password_reset_tokens"