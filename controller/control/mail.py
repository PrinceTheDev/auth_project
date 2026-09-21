from decouple import config

"""

"""


EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
DEFAULT_FROM_EMAIL = config("DEFAULT_FROM_EMAIL")
OTP_LENGTH = config("OTP_LENGTH", cast=int)
