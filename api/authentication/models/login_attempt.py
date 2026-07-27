from django.db import models as dj_models
from django.conf import settings



"""
Model set for rate limiting and tracking failed login attempts.
"""

class LoginAttempt(dj_models.Model):
    user = dj_models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=dj_models.SET_NULL,
        related_name="login_attempt",
        null=True,
    )
    email = dj_models.EmailField()
    ip_address = dj_models.GenericIPAddressField()
    timestamps = dj_models.DateField(auto_now_add=True)
    is_successful = dj_models.BooleanField(default=False)

    class Meta:
        db_table = "login_attempt"