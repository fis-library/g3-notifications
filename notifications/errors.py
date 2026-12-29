"""Formato de error común de bUkS: {code, message, details?} (conventions.md, punto 3)."""

from django.http import JsonResponse
from rest_framework import exceptions, status
from rest_framework.views import exception_handler as drf_exception_handler

CODES = {
    400: "VALIDATION_ERROR",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    415: "UNSUPPORTED_MEDIA_TYPE",
}


class NotificationNotFound(exceptions.APIException):
    status_code = status.HTTP_404_NOT_FOUND
    default_code = "NOTIFICATION_NOT_FOUND"
    default_detail = "La notificación no existe."


class DuplicateEvent(exceptions.APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "DUPLICATE_EVENT"
    default_detail = "Este evento ya generó una notificación para el usuario."


def error_body(code, message, details=None):
    body = {"code": code, "message": message}
    if details:
        body["details"] = details
    return body


def exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    if response is None:
        return None  # Error inesperado: responde server_error_view.

    code = CODES.get(response.status_code) or "ERROR"
    if isinstance(exc, (NotificationNotFound, DuplicateEvent)):
        code = exc.default_code

    if isinstance(exc, exceptions.ValidationError):
        response.data = error_body(
            code, "Los datos enviados no son válidos.", exc.detail
        )
    else:
        response.data = error_body(code, str(getattr(exc, "detail", "No encontrado.")))
    return response


def not_found_view(request, exception=None):
    return JsonResponse(error_body("NOT_FOUND", "La ruta no existe."), status=404)


def server_error_view(request):
    return JsonResponse(
        error_body("INTERNAL_ERROR", "Error interno del servidor."), status=500
    )
