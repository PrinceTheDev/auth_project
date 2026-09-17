import secrets

from .errors import InvalidInputError



def generate_otp(length: int) -> str:
    """Generates a cryptographically secure OTP"""

    if length < 1:
        raise InvalidInputError("OTP Length must be greater than 0")

    return f"{secrets.randbelow(10 ** length):0{length}d}"      # Generates a random number with leading zeros if necessary



def validate_password(password: str) -> bool:
    """Validates password for user"""

    if len(password) < 8:
        raise InvalidInputError("Password must be atleast 8 characters long")
    
    if not any(c.isdigit() for c in password):
        raise InvalidInputError("Password must contain at least one digit")

    if not any(c.isalpha() for c in password):
        raise InvalidInputError("Password must contain at least one character")



def get_client_ip(request) -> str | None:
    "Returns the client IP address from the request headers"

    forwarded = request.META.get("HTTP_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")