import pytest
from rest_framework.test import APIClient

from notifications.models import Notification

API = "/api/v1/notifications"
ANA = "675f1a2b3c4d5e6f7a8b9c01"
LUIS = "675f1a2b3c4d5e6f7a8b9c02"


@pytest.fixture
def anon():
    """Cliente sin token."""
    return APIClient(raise_request_exception=False)


@pytest.fixture
def ana():
    """Cliente con el token de prueba de Ana."""
    client = APIClient(raise_request_exception=False)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer dummy-{ANA}")
    return client


@pytest.fixture
def payload():
    """Cuerpo válido para crear una notificación."""
    return {
        "type": "loan_reminder",
        "title": "Devuelve «Dune»",
        "message": "El préstamo vence mañana.",
        "sourceService": "library",
        "eventId": "evento-1",
    }


@pytest.fixture
def make_notification(db):
    """Guarda notificaciones directamente en la base de datos."""

    def make(user_id=ANA, **fields):
        number = Notification.objects.count()
        values = {
            "type": "book_completed",
            "title": f"Aviso {number}",
            "message": "Texto",
            "source_service": "stats-progress",
            "event_id": f"evento-{number}",
        }
        return Notification.objects.create(user_id=user_id, **{**values, **fields})

    return make
