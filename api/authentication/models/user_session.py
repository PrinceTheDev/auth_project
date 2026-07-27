from django.db import models as dj_models
from django.conf import settings



"""
This is used to track active login sessions for users.
Each session is associated with a refresh token, device name, and IP address.
The session has a creation timestamp and an expiration timestamp to manage session validity.
"""


class UserSession(dj_models.models):
    user = dj_models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=dj_models.CASCADE,
        related_name="user_sessions",
    )
    refresh_token = dj_models.TextField()
    device_name = dj_models.CharField(max_length=255)
    ip_address = dj_models.GenericIPAddressField()
    created_at = dj_models.DateTimeField(auto_now_add=True)
    expires_at = dj_models.DateTimeField()

    class Meta:
        db_table = "user_sessions"