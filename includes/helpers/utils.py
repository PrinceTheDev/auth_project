import secrets
from ipaddress import ip_address
from django.conf import settings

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
    """Return a validated client IP, trusting forwarded headers only behind proxies."""

    remote_addr = request.META.get("REMOTE_ADDR")
    if not remote_addr:
        return None

    try:
        remote_ip = str(ip_address(remote_addr.strip()))
    except ValueError:
        return None

    trusted_proxy_count = settings.TRUSTED_PROXY_COUNT
    if trusted_proxy_count <= 0:
        return remote_ip

    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if not forwarded:
        return remote_ip

    forwarded_ips = [part.strip() for part in forwarded.split(",")]
    if len(forwarded_ips) < trusted_proxy_count:
        return remote_ip

    client_ip = forwarded_ips[-trusted_proxy_count]
    try:
        return str(ip_address(client_ip))
    except ValueError:
        return remote_ip
