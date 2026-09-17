from enum import Enum
from django.db import models as dj_models


class OTPServiceEnums(dj_models.TextChoices):
    EMAIL_VERIFICATION = "EMAIL_VERIFICATION"
    FORGOT_PASSWORD = "FORGOT_PASSWORD"
    REACTIVATE_ACCOUNT = "REACTIVATE_ACCOUNT"

class SocialAuthProvider(dj_models.TextChoices):
    GOOGLE = "google", "Google"
    FACEBOOK = "facebook", "Facebook"
    TWITTER = "twitter", "Twitter"
    GITHUB = "github", "GitHub"
    LINKEDIN = "linkedin", "LinkedIn"