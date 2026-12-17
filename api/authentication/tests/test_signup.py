from django.core import mail

from api.authentication.enums import OTPServiceEnums

from api.authentication.models import (
    OTPVerificationToken,
    User,
)
from .base import AuthAPITestCase


class SignupTests(AuthAPITestCase):
    def test_signup_creates_user_and_otp(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                "/api/v1/users/signup",
                {
                    "email": "newuser@example.com",
                    "first_name": "New",
                    "last_name": "User",
                    "password": "NewUserPassword@123",
                },
                format="json",
            )

        self.assertEqual(response.status_code, 201)

        user = User.objects.get(email="newuser@example.com")

        self.assertFalse(user.is_email_verified)
        self.assertTrue(
            OTPVerificationToken.objects.filter(
                user=user,
                service=OTPServiceEnums.EMAIL_VERIFICATION.value,
                is_used=False,
            ).exists()
        )

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to[0], "newuser@example.com")

    def test_signup_rejects_duplicate_email(self):
        response = self.client.post(
            "/api/v1/users/signup",
            {
                "email": self.user.email,
                "first_name": "Duplicate",
                "last_name": "User",
                "password": "Duplicate@Password123",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_signup_rejects_digit_in_name_on_first_name_field(self):
        response = self.client.post(
            "/api/v1/users/signup",
            {
                "email": "digitname@example.com",
                "first_name": "Jo3hn",
                "last_name": "User",
                "password": "NewUserPassword@123",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(
            "first_name",
            [error["field_name"] for error in response.data["data"]["errors"]],
        )

    def test_signup_rejects_invalid_password(self):
        response = self.client.post(
            "/api/v1/users/signup",
            {
                "email": "weak@example.com",
                "first_name": "Weak",
                "last_name": "Password",
                "password": "password",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_reject_password_no_symbol(self):
        response = self.client.post(
            "/api/v1/users/signup",
            {
                "email": "weak@example.com",
                "first_name": "Weak",
                "last_name": "Password",
                "password": "StrongPassword123",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
