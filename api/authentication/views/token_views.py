from django.utils import timezone
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView
from rest_framework_simplejwt .views import (
    TokenObtainPairView,
    TokenRefreshView
)
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError

from includes.helpers import api_response, InvalidInputError
from api.authentication.models import UserSession
from api.authentication.serializers import (
    SessionTokenObtainPairSerializer,
    SessionTokenRefreshSerializer
)



class SessionTokenObtainPairView(TokenObtainPairView):
    permission_classes = [AllowAny]
    serializer_class = SessionTokenObtainPairSerializer

class SessionTokenRefreshView(TokenRefreshView):
    permission_classes = [AllowAny]
    serializer_class = SessionTokenRefreshSerializer

class LogoutView(APIView):
    """ Revoke the session bound to one refresh token and blacklist it"""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        raw = request.data.get("refresh")
        if not raw:
            raise InvalidInputError("Refresh token is required")

        try:
            token = RefreshToken(raw)

        except TokenError as exc:
            raise InvalidToken(str(exc)) from exc

        if str(token["user_id"]) != str(request.user.id):
            raise InvalidToken("Token does not belong to the authenticated user")

        UserSession.objects.filter(
            user=request.user,
            refresh_token_jti=str(token["jti"]),
            revoked_at__isnull=True,
        ).update(revoked_at=timezone.now(), updated_at=timezone.now())

        token.blacklist()
        return api_response(message="Logged out")


class LogoutAllView(APIView):
    """ Revoke all sessions for the user """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        revoked = UserSession.objects.filter(
            user=request.user,
            revoked_at__isnull=True,
        ).update(revoked_at=timezone.now(), updated_at=timezone.now())

        return api_response(
            message="All sessions successfully logged out",
            data={"revoked_sessions_count": revoked}
        )