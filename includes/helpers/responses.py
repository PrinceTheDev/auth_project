from rest_framework.response import Response


def api_response(
    *,
    status: int = 200,
    message: str = "",
    data=None,
) -> Response:
    """
    Helper function to create a standardized API response.

    Args:
        status (int): HTTP status code for the response. Default is 200.
        message (str): A message describing the response. Default is an empty string.
        data: The data to be included in the response. Default is None.

    Returns:
        Response: A DRF Response object with the specified status, message, and data.
    """
    return Response(
        {
            "status": status,
            "success": True,
            "message": message,
            "data": {} if data is None else data,
        },
        status=status,
    )
