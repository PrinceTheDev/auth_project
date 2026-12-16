from django.utils import timezone


from api.authentication.models import (
    User,
    UserSession,
)
from .base import AuthAPITestCase


class SessionsTests(AuthAPITestCase):
    def test_user_can_list_own_sessions(self):
        data = self.login()
        self.authenticate(data["access"])

        response = self.client.get("/api/v1/auth/sessions")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["data"]), 1)

    def test_user_can_revoke_own_session(self):
        data = self.login()
        session = UserSession.objects.get(user=self.user)

        self.authenticate(data["access"])

        response = self.client.post(f"/api/v1/auth/sessions/{session.id}/revoke")

        self.assertEqual(response.status_code, 200)

        session.refresh_from_db()
        self.assertIsNotNone(session.revoked_at)

    def test_user_cannot_revoke_another_users_session(self):
        other_user = User.objects.create_user(
            email="other@example.com",
            password=self.password,
            first_name="Other",
            last_name="User",
        )

        other_user.email_verification_datetime = timezone.now()
        other_user.save(update_fields=["email_verification_datetime"])

        other_login = self.client.post(
            "/api/v1/auth/login",
            {
                "email": other_user.email,
                "password": self.password,
            },
            format="json",
        )
        self.assertEqual(other_login.status_code, 200)

        own_data = self.login()
        self.authenticate(own_data["access"])

        other_session = UserSession.objects.get(user=other_user)

        response = self.client.post(f"/api/v1/auth/sessions/{other_session.id}/revoke")

        self.assertEqual(response.status_code, 404)

        other_session.refresh_from_db()
        self.assertIsNone(other_session.revoked_at)
