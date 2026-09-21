from rest_framework.exceptions import ValidationError


class InvalidInputError(ValidationError):
    status_code = 400
    default_detail = "Invalid input provided"
    default_code = "invalid_input"


class EmailNotVerifiedError(ValidationError):
    status_code = 400
    default_detail = "Email address is not verified"
    default_code = "email_not_verified"
