from api.authentication.models import UserSession
from .base import AuthAPITestCase


class ProfileAndPasswordTests(AuthAPITestCase):
    profile_url = "/api/v1/users/me"
    change_password_url = "/api/v1/users/me/change-password"

    def test_profile_requires_authentication(self):
        response = self.client.get(self.profile_url)
        self.assertEqual(response.status_code, 401)

        response = self.client.patch(
            self.profile_url,
            {"first_name": "Janet"},
            format="json",
        )
        self.assertEqual(response.status_code, 401)

    def test_get_and_update_profile(self):
        self.authenticate(self.login()["access"])

        response = self.client.get(self.profile_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["data"]["email"], self.user.email)
        self.assertEqual(response.data["data"]["first_name"], self.user.first_name)
        self.assertIn("date_joined", response.data["data"])

        response = self.client.patch(
            self.profile_url,
            {"first_name": "Janet", "email": "changed@example.com"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)

        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Janet")
        self.assertEqual(self.user.email, "john@example.com")

    def test_profile_rejects_digit_in_name(self):
        self.authenticate(self.login()["access"])

        response = self.client.patch(
            self.profile_url,
            {"first_name": "Jo3hn"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(
            "first_name",
            [error["field_name"] for error in response.data["data"]["errors"]],
        )

    def test_change_password_requires_authentication(self):
        response = self.client.post(
            self.change_password_url,
            {
                "current_password": self.password,
                "new_password": "BrandNewSecurePassword987!",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 401)

    def test_change_password_rejects_wrong_current_password(self):
        self.authenticate(self.login()["access"])

        response = self.client.post(
            self.change_password_url,
            {
                "current_password": "WrongCurrentPassword!",
                "new_password": "BrandNewSecurePassword987!",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_change_password_revokes_old_sessions_and_returns_new_tokens(self):
        self.authenticate(self.login()["access"])
        old_session = UserSession.objects.get(user=self.user, revoked_at__isnull=True)

        response = self.client.post(
            self.change_password_url,
            {
                "current_password": self.password,
                "new_password": "BrandNewSecurePassword987!",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data["data"])
        self.assertIn("refresh", response.data["data"])
        old_session.refresh_from_db()
        self.assertIsNotNone(old_session.revoked_at)
        self.assertEqual(
            UserSession.objects.filter(
                user=self.user,
                revoked_at__isnull=True,
            ).count(),
            1,
        )

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("BrandNewSecurePassword987!"))
