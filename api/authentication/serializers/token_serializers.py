from datetime import timedelta
from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import exceptions as drf_exceptions
from django.utils import timezone
from rest_framework_simplejwt.serializers import (
    TokenObtainPairSerializer,
    TokenRefreshSerializer,
)
from rest_framework_simplejwt.tokens import RefreshToken, UntypedToken
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from api.authentication.models import LoginAttempt
from includes.helpers import EmailNotVerifiedError, get_client_ip
from api.authentication.services.tokens import (
    create_user_session,
    get_active_session,
    update_session_after_rotation,
)


User = get_user_model()

GENERIC_LOGIN_ERROR = "Invalid email or password."

LOCKOUT_RULES = (
    (10, timedelta(minutes=15)),
    (5, timedelta(minutes=5)),
)


class SessionTokenObtainPairSerializer(TokenObtainPairSerializer):
    def _record_attempt(self, *, user, email, request, is_successful):
        LoginAttempt.objects.create(
            user=user,
            email=email,
            ip_address=get_client_ip(request) or "0.0.0.0",
            is_successful=is_successful,
        )

    def _apply_failed_login(self, user):
        user.failed_login_attempts += 1

        for threshold, duration in LOCKOUT_RULES:
            if user.failed_login_attempts >= threshold:
                user.is_locked = True
                user.locked_until = timezone.now() + duration
                break

        user.save(
            update_fields=[
                "failed_login_attempts",
                "is_locked",
                "locked_until",
                "updated_at",
            ]
        )

    def validate(self, attrs):
        request = self.context["request"]
        email = (attrs.get("email") or "").strip().lower()
        attrs["email"] = email
        user = User.objects.filter(email__iexact=email).first()

        if user and user.is_locked:
            if user.locked_until is None or user.locked_until > timezone.now():
                self._record_attempt(
                    user=user,
                    email=email,
                    request=request,
                    is_successful=False,
                )
                raise drf_exceptions.AuthenticationFailed(GENERIC_LOGIN_ERROR)

            # The temporary lock has expired.
            user.is_locked = False
            user.locked_until = None
            user.save(update_fields=["is_locked", "locked_until", "updated_at"])

        try:
            data = super().validate(attrs)
        except drf_exceptions.AuthenticationFailed as exc:
            self._record_attempt(
                user=user,
                email=email,
                request=request,
                is_successful=False,
            )

            if user is not None:
                self._apply_failed_login(user)

            raise drf_exceptions.AuthenticationFailed(GENERIC_LOGIN_ERROR) from exc

        self._record_attempt(
            user=self.user,
            email=email,
            request=request,
            is_successful=True,
        )
        self.user.failed_login_attempts = 0
        self.user.is_locked = False
        self.user.locked_until = None
        self.user.save(
            update_fields=[
                "failed_login_attempts",
                "is_locked",
                "locked_until",
                "updated_at",
            ]
        )

        if not self.user.is_email_verified:
            raise EmailNotVerifiedError()

        ip = get_client_ip(request)
        if ip:
            self.user.last_login_ip = ip
            self.user.save(update_fields=["last_login_ip", "updated_at"])

        refresh = RefreshToken(data["refresh"])
        create_user_session(
            user=self.user,
            refresh_token=refresh,
            request=request,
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
