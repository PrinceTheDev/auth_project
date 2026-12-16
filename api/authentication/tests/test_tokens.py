from api.authentication.models import (
    UserSession,
)
from .base import AuthAPITestCase


class TokenTests(AuthAPITestCase):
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
