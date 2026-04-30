from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    """Custom exception handler that wraps errors in a consistent format."""
    response = exception_handler(exc, context)

    if response is not None:
        data = {
            "error": True,
            "status_code": response.status_code,
        }

        if isinstance(response.data, dict):
            data["detail"] = response.data.get("detail", response.data)
            if "detail" not in response.data:
                data["errors"] = response.data
        elif isinstance(response.data, list):
            data["errors"] = response.data
        else:
            data["detail"] = str(response.data)

        response.data = data

    return response
