from datetime import datetime, timezone as dt_timezone

from django.utils import timezone
from rest_framework_simplejwt.tokens import RefreshToken

from api.authentication.models import UserSession
from includes.helpers import get_client_ip


def token_expiry(token: RefreshToken):
    return datetime.fromtimestamp(
        token["exp"],
        tz=dt_timezone.utc,
    )


def create_user_session(*, user, refresh_token: RefreshToken, request) -> UserSession:
    return UserSession.objects.create(
        user=user,
        refresh_token_jti=str(refresh_token["jti"]),
        expires_at=token_expiry(refresh_token),
        device_name=request.headers.get("X-Device-Name", "")[:500],
        ip_address=get_client_ip(request),
        user_agent=request.META.get("HTTP_USER_AGENT", "")[:1000],
    )


def get_active_session(*, jti: str, user_id, lock: bool = False):
    qs = UserSession.objects.select_for_update() if lock else UserSession.objects.all()

    session = qs.filter(
        refresh_token_jti=jti,
        user_id=user_id,
        revoked_at__isnull=True,
    ).first()
    if session is not None:
        return session, False

    replayed = qs.filter(
        previous_jti=jti,
        user_id=user_id,
        revoked_at__isnull=True,
    ).first()
    return replayed, replayed is not None


def update_session_after_rotation(
    *, session: UserSession, refresh_token: RefreshToken
) -> None:
    session.previous_jti = session.refresh_token_jti
    session.refresh_token_jti = str(refresh_token["jti"])
    session.expires_at = token_expiry(refresh_token)
    session.last_used_at = timezone.now()

    session.save(
        update_fields=[
            "previous_jti",
            "refresh_token_jti",
            "expires_at",
            "last_used_at",
            "updated_at",
        ]
    )
