"""Envío de avisos por correo. Brevo está simulado: aquí no sale ningún correo."""

import logging
from io import StringIO

import pytest
import requests
from django.core.management import CommandError, call_command

from notifications.clients import auth, brevo
from notifications.models import EmailDelivery, Notification
from tests.in_process.conftest import API

pytestmark = pytest.mark.django_db

KEY = "clave-de-prueba"
SENDER = "remitente@example.com"
ADDRESS = "ana@example.com"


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


@pytest.fixture(autouse=True)
def fake_brevo(monkeypatch, settings):
    settings.NOTIFICATIONS_BREVO_API_KEY = KEY
    settings.NOTIFICATIONS_EMAIL_FROM = SENDER
    fake = FakeBrevo()
    monkeypatch.setattr(brevo.requests, "post", fake.post)
    monkeypatch.setattr(auth, "get_user_email", lambda user_id: ADDRESS)
    return fake


@pytest.fixture
def ana_with_email(ana):
    ana.put(f"{API}/preferences", {"email": True}, format="json")
    return ana


def test_email_is_sent(ana_with_email, payload, fake_brevo):
    assert ana_with_email.post(API, payload, format="json").status_code == 201

    [(url, call)] = fake_brevo.calls
    assert url == "https://api.brevo.com/v3/smtp/email"
    assert call["headers"]["api-key"] == KEY
    assert call["timeout"] == 5
    assert call["json"] == {
        "sender": {"name": "bUkS", "email": SENDER},
        "to": [{"email": ADDRESS}],
        "subject": payload["title"],
        "textContent": payload["message"],
    }
    delivery = EmailDelivery.objects.get()
    assert (delivery.status, delivery.attempt_count) == ("sent", 1)
    assert delivery.last_attempt_at is not None
    assert delivery.error_message == ""


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (requests.Timeout(ADDRESS), "Brevo no ha respondido a tiempo."),
        (requests.ConnectionError(ADDRESS), "No se ha podido conectar con Brevo."),
    ],
)
def test_network_failure_keeps_the_notification(
    ana_with_email, payload, fake_brevo, error, message
):
    fake_brevo.error = error
    assert ana_with_email.post(API, payload, format="json").status_code == 201
    assert Notification.objects.count() == 1
    delivery = EmailDelivery.objects.get()
    assert (delivery.status, delivery.attempt_count) == ("failed", 1)
    assert delivery.last_attempt_at is not None
    assert delivery.error_message == message


@pytest.mark.parametrize(
    ("status", "body", "message"),
    [
        (401, b'{"code": "unauthorized"}', "Brevo ha respondido 401 (unauthorized)."),
        (429, b"[]", "Brevo ha respondido 429."),
        (500, b"<html>", "Brevo ha respondido 500."),
        (302, b"", "Brevo ha respondido 302."),
    ],
)
def test_brevo_error_keeps_the_notification(
    ana_with_email, payload, fake_brevo, status, body, message
):
    fake_brevo.status, fake_brevo.body = status, body
    assert ana_with_email.post(API, payload, format="json").status_code == 201
    delivery = EmailDelivery.objects.get()
    assert (delivery.status, delivery.error_message) == ("failed", message)


def test_logs_do_not_show_the_key_or_the_address(
    ana_with_email, payload, fake_brevo, caplog
):
    fake_brevo.status = 400
    fake_brevo.body = b'{"code": "invalid_parameter", "message": "ana@example.com"}'
    with caplog.at_level(logging.DEBUG):
        ana_with_email.post(API, payload, format="json")
    assert "Correo no enviado" in caplog.text
    for secret in (KEY, ADDRESS):
        assert secret not in caplog.text
        assert secret not in EmailDelivery.objects.get().error_message


@pytest.mark.parametrize(
    "preferences", [{"email": False}, {"email": True, "loanReminder": False}]
)
def test_disabled_email_is_not_sent(ana, payload, fake_brevo, preferences):
    ana.put(f"{API}/preferences", preferences, format="json")
    ana.post(API, payload, format="json")
    assert fake_brevo.calls == []
    assert EmailDelivery.objects.count() == 0


@pytest.mark.parametrize(
    "missing", ["NOTIFICATIONS_BREVO_API_KEY", "NOTIFICATIONS_EMAIL_FROM"]
)
def test_without_configuration_nothing_is_sent(
    ana_with_email, payload, fake_brevo, settings, missing
):
    setattr(settings, missing, "")
    assert ana_with_email.post(API, payload, format="json").status_code == 201
    assert fake_brevo.calls == []
    assert EmailDelivery.objects.count() == 0


def test_unknown_address(ana_with_email, payload, fake_brevo, monkeypatch):
    monkeypatch.setattr(auth, "get_user_email", lambda user_id: None)
    assert ana_with_email.post(API, payload, format="json").status_code == 201
    assert fake_brevo.calls == []
    delivery = EmailDelivery.objects.get()
    assert (delivery.status, delivery.attempt_count) == ("failed", 0)
    assert "No se conoce el correo" in delivery.error_message


def test_duplicate_event_sends_one_email(ana_with_email, payload, fake_brevo):
    assert ana_with_email.post(API, payload, format="json").status_code == 201
    assert ana_with_email.post(API, payload, format="json").status_code == 409
    assert len(fake_brevo.calls) == 1


def test_unexpected_error_keeps_the_notification(ana_with_email, payload, monkeypatch):
    def broken(user_id):
        raise RuntimeError

    monkeypatch.setattr(auth, "get_user_email", broken)
    assert ana_with_email.post(API, payload, format="json").status_code == 201
    assert Notification.objects.count() == 1


def test_command_sends_an_email(fake_brevo):
    out = StringIO()
    call_command("send_test_email", ADDRESS, stdout=out)
    assert fake_brevo.calls[0][1]["json"]["to"] == [{"email": ADDRESS}]
    assert "aceptado" in out.getvalue()


def test_command_explains_the_failure(fake_brevo):
    fake_brevo.status = 401
    with pytest.raises(CommandError, match="401"):
        call_command("send_test_email", ADDRESS)
