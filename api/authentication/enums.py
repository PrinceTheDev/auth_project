from enum import Enum
from django.db import models as dj_models


class SocialAuthProvider(dj_models.TextChoices):
    GOOGLE = "google", "Google"
    FACEBOOK = "facebook", "Facebook"
    TWITTER = "twitter", "Twitter"
    GITHUB = "github", "GitHub"
    LINKEDIN = "linkedin", "LinkedIn"