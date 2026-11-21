"""One error shape for the whole API: {"error": {"code", "message", "fields"}}."""

import logging

from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


def _first_message(detail):
    if isinstance(detail, list) and detail:
        return _first_message(detail[0])
    if isinstance(detail, dict) and detail:
        return _first_message(next(iter(detail.values())))
    return str(detail)


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        # Unexpected error: log the details, show the user nothing internal.
        logger.exception("Unhandled API error", exc_info=exc)
        return Response(
            {"error": {"code": "server_error", "message": "Something went wrong. Please try again."}},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    code = getattr(exc, "default_code", "error")
    fields = None
    if isinstance(exc, exceptions.ValidationError) and isinstance(response.data, dict):
        fields = {key: [str(m) for m in (value if isinstance(value, list) else [value])] for key, value in response.data.items()}
        message = _first_message(response.data)
        code = "invalid"
    else:
        message = _first_message(response.data.get("detail", response.data) if isinstance(response.data, dict) else response.data)
        if isinstance(exc, exceptions.Throttled):
            message = "Too many requests. Please wait a little and try again."

    body = {"error": {"code": code, "message": message}}
    if fields:
        body["error"]["fields"] = fields
    response.data = body
    return response
