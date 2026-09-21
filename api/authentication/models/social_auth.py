from django.db import models as dj_models
from django.conf import settings
from api.authentication.enums import SocialAuthProvider


"""
Model set for one time tokens for social OAuth tokens.
"""


class SocialAuthToken(dj_models.Model):
    user = dj_models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=dj_models.CASCADE,
        related_name="social_auth_tokens",
    )
    provider = dj_models.CharField(
        max_length=50,
        choices=SocialAuthProvider.choices,
        verbose_name="Social Auth Provider",
    )
    provider_user_id = dj_models.CharField(
        max_length=255, verbose_name="Provider User ID"
    )
    access_token = dj_models.TextField()
    refresh_token = dj_models.TextField(blank=True, null=True)
    created_at = dj_models.DateTimeField(auto_now_add=True)
    expires_at = dj_models.DateTimeField()

    class Meta:
        db_table = "social_auth_tokens"

        constraints = [
            dj_models.UniqueConstraint(
                fields=["provider", "provider_user_id"], name="unique_provider_user"
            )
        ]
