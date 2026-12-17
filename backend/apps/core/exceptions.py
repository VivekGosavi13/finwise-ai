"""Consistent error envelope: {"error": {"code", "message", "details"}}."""
import logging

from django.db.models import ProtectedError
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


def _first_message(data):
    if isinstance(data, dict):
        for key, val in data.items():
            msg = _first_message(val)
            if msg:
                return msg if key in ("non_field_errors", "detail") else f"{key}: {msg}"
    elif isinstance(data, (list, tuple)):
        for item in data:
            msg = _first_message(item)
            if msg:
                return msg
    elif data:
        return str(data)
    return None


def api_exception_handler(exc, context):
    if isinstance(exc, ProtectedError):
        return Response(
            {"error": {"code": "protected", "message": "This item is in use and cannot be deleted.", "details": {}}},
            status=status.HTTP_409_CONFLICT,
        )
    response = exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled error")  # message only; no request bodies are logged
        return Response(
            {"error": {"code": "server_error", "message": "An unexpected error occurred.", "details": {}}},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    if isinstance(exc, ValidationError):
        response.data = {
            "error": {"code": "validation_error", "message": _first_message(response.data) or "Invalid input.",
                      "details": response.data}
        }
    else:
        detail = response.data.get("detail") if isinstance(response.data, dict) else None
        code = getattr(exc, "default_code", "error")
        if response.status_code == 429:
            code = "throttled"
        response.data = {"error": {"code": code, "message": str(detail or "Request failed."), "details": {}}}
    return response
