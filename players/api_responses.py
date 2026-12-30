"""Shared response formatting for multiplayer REST views."""

import logging

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.exceptions import ObjectDoesNotExist
from rest_framework import status
from rest_framework.response import Response

from .services import GameStateConflict

logger = logging.getLogger(__name__)


def success_response(data, message, *, status_code=status.HTTP_200_OK, **extra):
    return Response({"success": True, "message": message, "data": data, **extra}, status=status_code)


class ResponseFormatMixin:
    def handle_exception(self, exc):
        if isinstance(exc, GameStateConflict):
            return Response({"success": False, "message": exc.messages[0], "errors": {}},
                            status=status.HTTP_409_CONFLICT)
        if isinstance(exc, ObjectDoesNotExist):
            return Response({"success": False, "message": "Resource not found.", "errors": {}},
                            status=status.HTTP_404_NOT_FOUND)
        if isinstance(exc, DjangoValidationError):
            errors = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            message = exc.messages[0] if exc.messages else "Invalid request."
            return Response({"success": False, "message": message, "errors": errors},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            response = super().handle_exception(exc)
        except Exception:
            logger.exception("Unexpected multiplayer API error")
            return Response({"success": False, "message": "Unexpected server error.", "errors": {}},
                            status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        messages = {
            400: "Invalid request.",
            403: "Permission denied.",
            404: "Resource not found.",
            409: "Conflict with the current state.",
        }
        detail = response.data.get("detail") if isinstance(response.data, dict) else None
        response.data = {
            "success": False,
            "message": str(detail) if detail else messages.get(response.status_code, "Request failed."),
            "errors": response.data if isinstance(response.data, (dict, list)) else {},
        }
        return response
