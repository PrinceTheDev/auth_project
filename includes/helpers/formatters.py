from drf_standardized_errors.formatter import ExceptionFormatter
from drf_standardized_errors.types import ErrorResponse


class APIExceptionFormatter(ExceptionFormatter):
    def format_error_response(self, error_response: ErrorResponse):
        errors = [
            {
                "code": error.code,
                "message": error.detail,
                "field_name": error.attr,
            }
            for error in error_response.errors
        ]

        return {
            "status": self.exc.status_code,
            "success": False,
            "message": errors[0]["message"] if errors else "Request failed",
            "data": {
                "type": error_response.type,
                "errors": errors,
            },
        }
            
