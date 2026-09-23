from datetime import timedelta

from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone
from django.contrib.auth.hashers import make_password
from django.core.cache import cache
from rest_framework.test import APIClient

from api.authentication.enums import OTPServiceEnums
from api.authentication.models import OTPVerificationToken, User, UserSession


@override_settings(
    ALLOWED_HOSTS=["testserver"],
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DEFAULT_FROM_EMAIL="noreply@example.com",
)
class AuthenticatedAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.password = "StrongPassword123"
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

    def test_signup_creates_user_and_otp(self):
        response = self.client.post(
            "/api/v1/users/signup",
            {
                "email": "newuser@example.com",
                "first_name": "New",
                "last_name": "User",
                "password": "NewUserPassword123",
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
                "password": "DuplicatePassword123",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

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

        self.assertIn(response.status_code, [400, 403])
        self.assertFalse(UserSession.objects.filter(user=self.user).exists())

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

    def test_refresh_rotates_token_and_updates_session(self):
        data = self.login()
        old_refresh = data["refresh"]

        session = UserSession.objects.get(user=self.user)
        old_jti = session.refresh_token_jti

        response = self.client.post(
            "/api/v1/auth/token/refresh",
            {"refresh": old_refresh},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

        session.refresh_from_db()

        self.assertNotEqual(session.refresh_token_jti, old_jti)
        self.assertEqual(session.previous_jti, old_jti)

    def test_replayed_refresh_token_revokes_session(self):
        data = self.login()
        old_refresh = data["refresh"]

        first_refresh = self.client.post(
            "/api/v1/auth/token/refresh",
            {"refresh": old_refresh},
            format="json",
        )

        self.assertEqual(first_refresh.status_code, 200)

        session = UserSession.objects.get(user=self.user)
        self.assertIsNone(session.revoked_at)

        replay_response = self.client.post(
            "/api/v1/auth/token/refresh",
            {"refresh": old_refresh},
            format="json",
        )

        self.assertEqual(replay_response.status_code, 401)

        session.refresh_from_db()
        self.assertIsNotNone(session.revoked_at)

    def test_logout_revokes_one_session(self):
        data = self.login()
        refresh = data["refresh"]

        self.authenticate(data["access"])

        response = self.client.post(
            "/api/v1/auth/logout",
            {"refresh": refresh},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        session = UserSession.objects.get(user=self.user)
        self.assertIsNotNone(session.revoked_at)

    def test_logout_requires_access_token(self):
        data = self.login()

        response = self.client.post(
            "/api/v1/auth/logout",
            {"refresh": data["refresh"]},
            format="json",
        )

        self.assertEqual(response.status_code, 401)

    def test_logout_all_revokes_all_sessions(self):
        self.login()
        second_login = self.login()

        self.assertEqual(
            UserSession.objects.filter(user=self.user).count(),
            2,
        )

        self.authenticate(second_login["access"])

        response = self.client.post(
            "/api/v1/auth/logout-all",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["data"]["revoked_sessions_count"],
            2,
        )

        self.assertFalse(
            UserSession.objects.filter(
                user=self.user,
                revoked_at__isnull=True,
            ).exists()
        )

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
