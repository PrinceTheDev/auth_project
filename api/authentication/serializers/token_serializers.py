from django.db import transaction
from rest_framework import exceptions as drf_exceptions
from rest_framework_simplejwt.serializers import (
    TokenObtainPairSerializer,
    TokenRefreshSerializer,
)
from rest_framework_simplejwt.tokens import RefreshToken, UntypedToken
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError

from includes.helpers import EmailNotVerifiedError
from api.authentication.services.tokens import (
    create_user_session,
    get_active_session,
    update_session_after_rotation,
)


class SessionTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        data = super().validate(attrs)

        if self.user.is_locked:
            raise drf_exceptions.PermissionDenied("This account is locked.")

        if not self.user.is_email_verified:
            raise EmailNotVerifiedError()

        refresh = RefreshToken(data["refresh"])

        create_user_session(
            user=self.user,
            refresh_token=refresh,
            request=self.context["request"],
        )

        data["user"] = {
            "id": self.user.id,
            "email": self.user.email,
            "first_name": self.user.first_name,
            "last_name": self.user.last_name,
            "is_email_verified": self.user.is_email_verified,
        }

        return data


class SessionTokenRefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        raw = attrs["refresh"]

        try:
            untyped = UntypedToken(raw)
        except TokenError as exc:
            raise InvalidToken(str(exc)) from exc

        is_replay = False

        with transaction.atomic():
            session, is_replay = get_active_session(
                jti=str(untyped["jti"]),
                user_id=str(untyped["user_id"]),
                lock=True,
            )

            if is_replay:
                if session is not None:
                    session.revoke()

            elif session is None or not session.is_active:
                session = None

            else:
                data = super().validate(attrs)

                update_session_after_rotation(
                    session=session,
                    refresh_token=RefreshToken(data["refresh"]),
                )

                return data

        if is_replay:
            raise InvalidToken(
                "Refresh token reuse detected. This session has been revoked"
            )

        raise InvalidToken("Session is inactive.")
