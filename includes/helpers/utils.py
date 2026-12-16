import secrets

from django.contrib.auth.password_validation import validate_password as django_validate
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .errors import InvalidInputError


def generate_otp(length: int) -> str:
    """Generate a cryptographically secure numeric OTP, keeping leading zeros."""
    if length < 1:
        raise InvalidInputError("OTP Length must be greater than 0")

    return f"{secrets.randbelow(10**length):0{length}d}"


def validate_django_password(value: str, user=None) -> str:
    """
    Run every validator in AUTH_PASSWORD_VALIDATORS.

    Django raises its own ValidationError; DRF only turns *its* ValidationError
    into a 400, so convert here. Pass `user` (saved or not) so
    UserAttributeSimilarityValidator can compare against email and names.
    """
    try:
        django_validate(value, user=user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(exc.messages) from exc
    return value


def get_client_ip(request) -> str | None:
    """Return the client IP address from the request headers."""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")
