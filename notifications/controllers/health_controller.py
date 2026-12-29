"""Estado del micro. Son vistas de Django normales: no piden token."""

import logging

from django.db import connection
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from pymongo.errors import PyMongoError

from notifications.errors import error_body

logger = logging.getLogger(__name__)


def ping_database():
    connection.get_database().command("ping")


@require_GET
def health(request):
    """El proceso está vivo. No toca la base de datos."""
    return JsonResponse({"status": "ok"})


@require_GET
def ready(request):
    """El micro puede atender peticiones: MongoDB responde."""
    try:
        ping_database()
    except PyMongoError:
        logger.exception("MongoDB no responde")
        return JsonResponse(
            error_body("NOT_READY", "La base de datos no responde."), status=503
        )
    return JsonResponse({"status": "ok"})
