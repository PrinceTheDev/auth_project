"""
Custom password validators for AUTH_PASSWORD_VALIDATORS.

Django calls every validator listed in settings through two methods:
    validate(password, user=None)  -> raise django ValidationError or return None
    get_help_text()                -> str shown in forms and the admin
OPTIONS from settings are passed to __init__ as keyword arguments.
"""

from django.core.exceptions import ValidationError
from django.utils.translation import ngettext


class MaximumLengthValidator:
    """
    Reject very long passwords.

    Hashing cost grows with input length, so an unbounded password is a cheap
    way for an attacker to burn server CPU on every signup or reset.
    """

    def __init__(self, max_length: int = 128):
        self.max_length = max_length

    def validate(self, password: str, user=None) -> None:
        if len(password) > self.max_length:
            raise ValidationError(
                ngettext(
                    "This password is too long. It must contain at most %(max_length)d character.",
                    "This password is too long. It must contain at most %(max_length)d characters.",
                    self.max_length,
                ),
                code="password_too_long",
                params={"max_length": self.max_length},
            )

    def get_help_text(self) -> str:
        return ngettext(
            "Your password must contain at most %(max_length)d character.",
            "Your password must contain at most %(max_length)d characters.",
            self.max_length,
        ) % {"max_length": self.max_length}


class SymbolRequiredValidator:
    """
    Validate whether the password contains at least one symbol.
    """

    def validate(self, password: str, user=None) -> None:
        has_symbol = any(not char.isalnum() and not char.isspace() for char in password)

        if not has_symbol:
            raise ValidationError(
                "Password must contain at least one symbol.",
                code="password_no_symbol",
            )

    def get_help_text(self) -> str:
        return "Your password must contain at least one symbol."
