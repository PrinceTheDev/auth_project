from datetime import timedelta
from django.utils import timezone

from django.contrib.auth.hashers import make_password

from api.authentication.enums import OTPServiceEnums

from api.authentication.models import (
    OTPVerificationToken,
    User,
    UserSession,
)
from .base import AuthAPITestCase


class OTPTests(AuthAPITestCase):
    def test_email_otp_verification_marks_user_verified(self):
        user = User.objects.create_user(
            email="unverified@example.com",
            password=self.password,
            first_name="Unverified",
            last_name="User",
        )

        self.create_otp(user=user, otp="654321")

        response = self.client.post(
            "/api/v1/users/otp-verification",
            {
                "email": user.email,
                "otp": "654321",
                "service": OTPServiceEnums.EMAIL_VERIFICATION.value,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        user.refresh_from_db()
        self.assertTrue(user.is_email_verified)

        otp = OTPVerificationToken.objects.get(user=user)

        self.assertNotEqual(otp.otp_hash, "123456")
        self.assertTrue(otp.otp_hash.startswith("pbkdf2_"))
        self.assertTrue(otp.is_used)

    def test_invalid_otp_is_rejected(self):
        user = User.objects.create_user(
            email="invalidotp@example.com",
            password=self.password,
            first_name="Invalid",
            last_name="Otp",
        )

        self.create_otp(user=user, otp="654321")

        response = self.client.post(
            "/api/v1/users/otp-verification",
            {
                "email": user.email,
                "otp": "111111",
                "service": OTPServiceEnums.EMAIL_VERIFICATION.value,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

        otp = OTPVerificationToken.objects.get(user=user)
        self.assertEqual(otp.attempts, 1)
        self.assertFalse(otp.is_used)

    def test_expired_otp_is_rejected(self):
        user = User.objects.create_user(
            email="expired@example.com",
            password=self.password,
            first_name="Expired",
            last_name="Otp",
        )

        self.create_otp(
            user=user,
            expires_at=timezone.now() - timedelta(minutes=1),
        )

        response = self.client.post(
            "/api/v1/users/otp-verification",
            {
                "email": user.email,
                "otp": "123456",
                "service": OTPServiceEnums.EMAIL_VERIFICATION.value,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_login_returns_tokens_and_creates_session(self):
        data = self.login()

        self.assertIn("access", data)
        self.assertIn("refresh", data)
        self.assertIn("user", data)

        self.assertEqual(
            UserSession.objects.filter(user=self.user).count(),
            1,
        )

        session = UserSession.objects.get(user=self.user)
        self.assertTrue(session.refresh_token_jti)
        self.assertIsNotNone(session.expires_at)

    def test_unverified_user_cannot_login(self):
        user = User.objects.create_user(
            email="notverified@example.com",
            password=self.password,
            first_name="Not",
            last_name="Verified",
        )

        response = self.client.post(
            "/api/v1/auth/login",
            {
                "email": user.email,
                "password": self.password,
            },
            format="json",
        )

        self.assertIn(response.status_code, [400, 403])
        self.assertFalse(UserSession.objects.filter(user=user).exists())

    def test_locked_user_cannot_login(self):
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
        self.assertFalse(UserSession.objects.filter(user=self.user).exists())

    def test_otp_cooldown_is_scoped_to_service(self):
        user = self.user

        OTPVerificationToken.objects.create(
            user=user,
            service=OTPServiceEnums.EMAIL_VERIFICATION.value,
            otp_hash=make_password("123456"),
            expires_at=timezone.now() + timedelta(minutes=10),
        )

        self.assertFalse(
            user.can_request_new_otp(OTPServiceEnums.EMAIL_VERIFICATION.value)
        )

        self.assertTrue(user.can_request_new_otp(OTPServiceEnums.FORGOT_PASSWORD.value))

    def test_otp_request_refreshes_cooldown_and_invalidates_previous_code(self):
        service = OTPServiceEnums.FORGOT_PASSWORD.value
        previous_otp = self.create_otp(
            user=self.user,
            service=service,
            expires_at=timezone.now() + timedelta(minutes=10),
        )
        OTPVerificationToken.objects.filter(pk=previous_otp.pk).update(
            created_at=timezone.now() - timedelta(minutes=6)
        )

        response = self.client.post(
            "/api/v1/users/otp-request",
            {"email": self.user.email, "service": service},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        previous_otp.refresh_from_db()
        self.assertTrue(previous_otp.is_used)
        self.assertEqual(
            OTPVerificationToken.objects.filter(
                user=self.user, service=service
            ).count(),
            2,
        )
        self.assertFalse(self.user.can_request_new_otp(service))

    def test_otp_request_is_throttled_by_email_and_service(self):
        for _ in range(3):
            response = self.client.post(
                "/api/v1/users/otp-request",
                {
                    "email": self.user.email,
                    "service": "FORGOT_PASSWORD",
                },
                format="json",
            )

        response = self.client.post(
            "/api/v1/users/otp-request",
            {
                "email": self.user.email,
                "service": "FORGOT_PASSWORD",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 429)

    def test_otp_request_throttle_is_scoped_to_service(self):
        for _ in range(3):
            self.client.post(
                "/api/v1/users/otp-request",
                {
                    "email": self.user.email,
                    "service": "FORGOT_PASSWORD",
                },
                format="json",
            )

        response = self.client.post(
            "/api/v1/users/otp-request",
            {
                "email": self.user.email,
                "service": "EMAIL_VERIFICATION",
            },
            format="json",
        )

        self.assertNotEqual(response.status_code, 429)

    def test_otp_verification_is_throttled_by_ip(self):
        user = User.objects.create_user(
            email="otp-limit@example.com",
            password=self.password,
            first_name="Otp",
            last_name="Limit",
        )

        self.create_otp(user=user, otp="654321")

        for _ in range(20):
            self.client.post(
                "/api/v1/users/otp-verification",
                {
                    "email": user.email,
                    "otp": "111111",
                    "service": "EMAIL_VERIFICATION",
                },
                format="json",
            )

        response = self.client.post(
            "/api/v1/users/otp-verification",
            {
                "email": user.email,
                "otp": "111111",
                "service": "EMAIL_VERIFICATION",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 429)

    def test_password_reset_with_valid_otp_changes_password(self):
        new_password = "NewStrongPassword456!"
        self.create_otp(
            user=self.user,
            otp="654321",
            service=OTPServiceEnums.FORGOT_PASSWORD.value,
        )

        response = self.client.post(
            "/api/v1/users/forgotten-password-reset",
            {
                "email": self.user.email,
                "otp": "654321",
                "password": new_password,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_password))

    def test_password_reset_with_invalid_otp_returns_400(self):
        self.create_otp(
            user=self.user,
            otp="654321",
            service=OTPServiceEnums.FORGOT_PASSWORD.value,
        )

        response = self.client.post(
            "/api/v1/users/forgotten-password-reset",
            {
                "email": self.user.email,
                "otp": "111111",
                "password": "NewStrongPassword456!",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.password))

    def test_correct_otp_is_rejected_after_five_wrong_attempts(self):
        user = User.objects.create_user(
            email="capped@example.com",
            password=self.password,
            first_name="Capped",
            last_name="User",
        )
        self.create_otp(user=user, otp="654321")

        for _ in range(5):
            response = self.client.post(
                "/api/v1/users/otp-verification",
                {
                    "email": user.email,
                    "otp": "111111",
                    "service": OTPServiceEnums.EMAIL_VERIFICATION.value,
                },
                format="json",
            )
            self.assertEqual(response.status_code, 400)

        response = self.client.post(
            "/api/v1/users/otp-verification",
            {
                "email": user.email,
                "otp": "654321",
                "service": OTPServiceEnums.EMAIL_VERIFICATION.value,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        user.refresh_from_db()
        self.assertFalse(user.is_email_verified)
