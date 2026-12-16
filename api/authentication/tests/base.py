from datetime import timedelta

from django.contrib.auth.hashers import make_password
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from api.authentication.enums import OTPServiceEnums
from api.authentication.models import LoginAttempt, OTPVerificationToken, User


@override_settings(
    ALLOWED_HOSTS=["testserver"],
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DEFAULT_FROM_EMAIL="noreply@example.com",
)
class AuthAPITestCase(TestCase):
    """Shared setup and helpers. Holds no tests itself."""

    def setUp(self):
        self.client = APIClient()
        self.password = "StrongPassword123!"
        cache.clear()

        self.user = User.objects.create_user(
            email="john@example.com",
            password=self.password,
            first_name="John",
            last_name="Doe",
        )

        self.user.email_verification_datetime = timezone.now()
        self.user.save(update_fields=["email_verification_datetime"])

    def login(self, email="john@example.com"):
        response = self.client.post(
            "/api/v1/auth/login",
            {
                "email": email,
                "password": self.password,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            LoginAttempt.objects.filter(
                user=self.user,
                is_successful=True,
            ).exists()
        )
        return response.data

    def authenticate(self, access_token):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")

    def create_otp(
        self,
        user,
        otp="123456",
        service=OTPServiceEnums.EMAIL_VERIFICATION.value,
        expires_at=None,
    ):
        return OTPVerificationToken.objects.create(
            user=user,
            otp_hash=make_password(otp),
            service=service,
            expires_at=expires_at or timezone.now() + timedelta(minutes=10),
        )
