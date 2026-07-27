from django.db import models as dj_models
from django.conf import settings



"""
Model set for one time tokens for email verification.
"""

class EmailVerificationToken(dj_models.Model):
    user = dj_models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=dj_models.CASCADE,
        related_name="email_verification_tokens"
    )
    token = dj_models.CharField(max_length=255, unique=True)
    created_at = dj_models.DateField(auto_now_add=True)
    expires_at = dj_models.DateTimeField()

    class Meta:
        db_table = "email_verification_tokens"