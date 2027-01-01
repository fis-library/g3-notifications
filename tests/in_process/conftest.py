import pytest
import requests
from rest_framework.test import APIClient

from notifications.clients import auth, brevo
from notifications.models import Notification

API = "/api/v1/notifications"
ANA = "675f1a2b3c4d5e6f7a8b9c01"
LUIS = "675f1a2b3c4d5e6f7a8b9c02"

KEY = "clave-de-prueba"
SENDER = "remitente@example.com"
ADDRESS = "ana@example.com"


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


class FakeBrevo:
    """Sustituye a requests.post: apunta las llamadas y responde lo que se le diga."""

    def __init__(self):
        self.calls = []
        self.status = 201
        self.body = b'{"messageId": "<1@brevo>"}'
        self.error = None

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if self.error:
            raise self.error
        response = requests.Response()
        response.status_code = self.status
        response._content = self.body
        return response


@pytest.fixture
def fake_brevo(monkeypatch, settings):
    """Brevo simulado y configurado: no sale ningún correo."""
    settings.NOTIFICATIONS_BREVO_API_KEY = KEY
    settings.NOTIFICATIONS_EMAIL_FROM = SENDER
    fake = FakeBrevo()
    monkeypatch.setattr(brevo.requests, "post", fake.post)
    monkeypatch.setattr(auth, "get_user_email", lambda user_id: ADDRESS)
    return fake


@pytest.fixture
def ana_with_email(ana):
    """Ana, con los avisos por correo activados."""
    ana.put(f"{API}/preferences", {"email": True}, format="json")
    return ana
