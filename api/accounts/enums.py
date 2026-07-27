from enum import Enum
from django.db import models as dj_models



class OTPServiceEnums(dj_models.TextChoices):
    EMAIL_VERIFICATION = "EMAIL_VERIFICATION", "email_verification"
    FORGOT_PASSWORD = "FORGOT_PASSWORD", "forgot_password"
    REACTIVATE_ACCOUNT = "REACTIVATE_ACCOUNT", "reactivate_account"