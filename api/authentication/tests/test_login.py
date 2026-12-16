from django.utils import timezone

from api.authentication.models import (
    LoginAttempt,
)
from .base import AuthAPITestCase


class LoginTests(AuthAPITestCase):
    def test_wrong_password_is_rejected(self):
        response = self.client.post(
            "/api/v1/auth/login",
            {
                "email": self.user.email,
                "password": "WrongPassword123",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 401)

    def test_unknown_email_returns_generic_error(self):
        response = self.client.post(
            "/api/v1/auth/login",
            {
                "email": "unknown@example.com",
                "password": self.password,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 401)
        self.assertIn(
            "Invalid email or password",
            str(response.data),
        )

        self.assertTrue(
            LoginAttempt.objects.filter(
                email="unknown@example.com",
                user__isnull=True,
                is_successful=False,
            ).exists()
        )

    def test_wrong_password_records_failed_attempt(self):
        response = self.client.post(
            "/api/v1/auth/login",
            {
                "email": self.user.email,
                "password": "WrongPassword123",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 401)

        self.user.refresh_from_db()

        self.assertEqual(self.user.failed_login_attempts, 1)

        self.assertTrue(
            LoginAttempt.objects.filter(
                user=self.user,
                is_successful=False,
            ).exists()
        )

    def test_locked_account_returns_generic_error(self):
        self.user.is_locked = True
        self.user.save(update_fields=["is_locked"])

        response = self.client.post(
            "/api/v1/auth/login",
            {
                "email": self.user.email,
                "password": self.password,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 401)
        self.assertNotIn("account is locked", str(response.data).lower())

    def test_successful_login_resets_failed_counter(self):
        self.user.failed_login_attempts = 4
        self.user.locked_until = None
        self.user.save(
            update_fields=[
                "failed_login_attempts",
                "locked_until",
            ]
        )

        response = self.client.post(
            "/api/v1/auth/login",
            {
                "email": self.user.email,
                "password": self.password,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.user.refresh_from_db()

        self.assertEqual(self.user.failed_login_attempts, 0)
        self.assertIsNone(self.user.locked_until)

    def test_fifth_failed_login_temporarily_locks_account(self):
        for _ in range(5):
            response = self.client.post(
                "/api/v1/auth/login",
                {
                    "email": self.user.email,
                    "password": "WrongPassword123",
                },
                format="json",
            )

        self.assertEqual(response.status_code, 401)

        self.user.refresh_from_db()

        self.assertEqual(self.user.failed_login_attempts, 5)
        self.assertIsNotNone(self.user.locked_until)
        self.assertGreater(
            self.user.locked_until,
            timezone.now(),
        )

        self.assertEqual(
            LoginAttempt.objects.filter(
                user=self.user,
                is_successful=False,
            ).count(),
            5,
        )

    def test_locked_account_matches_wrong_password_response(self):
        wrong_password_response = self.client.post(
            "/api/v1/auth/login",
            {
                "email": self.user.email,
                "password": "WrongPassword123",
            },
            format="json",
        )

        self.user.is_locked = True
        self.user.save(update_fields=["is_locked"])

        locked_account_response = self.client.post(
            "/api/v1/auth/login",
            {
                "email": self.user.email,
                "password": self.password,
            },
            format="json",
        )

        self.assertEqual(
            locked_account_response.status_code,
            wrong_password_response.status_code,
        )
        self.assertEqual(
            locked_account_response.data["message"],
            wrong_password_response.data["message"],
        )
