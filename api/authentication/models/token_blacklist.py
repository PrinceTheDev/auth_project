from django.db import models as dj_models


"""
In this module we define the models related to storing invalidated JWT tokens
"""

class TokenBlackList(dj_models.Model):
    token = dj_models.CharField(max_length=500, unique=True)
    created_at = dj_models.DateField(auto_now_add=True)
    expires_at = dj_models.DateTimeField()

    class Meta:
        db_table = "token_blacklist"