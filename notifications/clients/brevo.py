"""Cliente de Brevo, el proveedor de correo (https://developers.brevo.com)."""

import requests
from django.conf import settings

URL = "https://api.brevo.com/v3/smtp/email"
SENDER_NAME = "bUkS"
TIMEOUT_SECONDS = 5


class BrevoError(Exception):
    """El correo no se ha enviado. El mensaje no lleva la clave ni direcciones."""


class BrevoUnavailable(BrevoError):
    """El problema es de Brevo o de la red, no del correo."""


def is_configured():
    return bool(
        settings.NOTIFICATIONS_BREVO_API_KEY and settings.NOTIFICATIONS_EMAIL_FROM
    )


def send_email(to, subject, text):
    """Envía un correo de texto. Lanza BrevoError si Brevo no lo acepta."""
    try:
        response = requests.post(
            URL,
            headers={
                "api-key": settings.NOTIFICATIONS_BREVO_API_KEY,
                "accept": "application/json",
            },
            json={
                "sender": {
                    "name": SENDER_NAME,
                    "email": settings.NOTIFICATIONS_EMAIL_FROM,
                },
                "to": [{"email": to}],
                "subject": subject,
                "textContent": text,
            },
            timeout=TIMEOUT_SECONDS,
            allow_redirects=False,  # La clave no sale nunca hacia otra dirección.
        )
    except requests.Timeout as exc:
        raise BrevoUnavailable("Brevo no ha respondido a tiempo.") from exc
    except requests.RequestException as exc:
        raise BrevoUnavailable("No se ha podido conectar con Brevo.") from exc

    status = response.status_code
    if 200 <= status < 300:
        return
    message = f"Brevo ha respondido {status}{_code(response)}."
    if status == 429 or status >= 500:
        raise BrevoUnavailable(message)
    raise BrevoError(message)


def _code(response):
    """El código de error de Brevo. Su mensaje no se usa: puede llevar direcciones."""
    try:
        code = response.json().get("code")
    except (ValueError, AttributeError):
        return ""
    return f" ({code})" if code else ""
