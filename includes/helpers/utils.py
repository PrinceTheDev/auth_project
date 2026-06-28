import random
import string
from .errors import InvalidInputError



def generate_otp(length: int) -> str:
    """Generates a random OTP of the specifued length"""

    if length < 1:
        raise InvalidInputError("Lenngth must be greater than 1")
    
    otp_char = string.digits[1:]
    first_char = random.choice(string.digits[1:])
    otp = first_char + ''.join(random.choice(otp_char) for _ in range(length - 1))

    return otp[:length]


def validate_password(password: str) -> bool:
    """Validates password for user"""
    if len(password) < 8:
        raise InvalidInputError("Password must be atleast 8 characters long")
    
    if not any(c in string.digits for c in password) or not any(
        c in string.ascii_letters for c in password
    ):
        raise InvalidInputError("Password must contain at least one letter and one digit")

