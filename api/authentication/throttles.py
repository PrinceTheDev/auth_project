from hashlib import sha256

from rest_framework.throttling import SimpleRateThrottle


def hash_value(value: str) -> str:
    return sha256(value.strip().lower().encode()).hexdigest()[:32]


class OTPRequestEmailThrottle(SimpleRateThrottle):
    rate = "3/minute"

    def get_cache_key(self, request, view):
        email = request.data.get("email")
        service = request.data.get("service")

        if not email or not service:
            return None

        return f"otp:request:email:{hash_value(email)}:{service}"


class OTPRequestIPThrottle(SimpleRateThrottle):
    rate = "10/h"

    def get_cache_key(self, request, view):
        service = request.data.get("service")

        if not service:
            return None

        return f"otp:request:ip:{self.get_ident(request)}:{service}"


class OTPVerificationIPThrottle(SimpleRateThrottle):
    rate = "20/h"

    def get_cache_key(self, request, view):
        action = getattr(view, "action", None)

        if action == "forgotten_password_reset":
            bucket = action
        else:
            bucket = request.data.get("service")

        if not bucket:
            return None

        return f"otp:verify:ip:{self.get_ident(request)}:{bucket}"
