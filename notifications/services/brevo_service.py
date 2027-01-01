"""Protege las llamadas a Brevo. Todos los correos pasan por aquí.

- Circuit breaker: si Brevo falla varias veces seguidas, se deja de llamar un rato.
    - Cerrado (normal): se llama a Brevo.
    - Abierto: no se llama. Así no se espera a un servicio caído.
    - Semiabierto: pasado el rato, se deja pasar una llamada de prueba. Si va bien, se
      cierra; si falla, sigue abierto otro rato.
- Rate limit: no se pasa del máximo de correos al día del plan de Brevo.
"""

from datetime import UTC, timedelta

from django.conf import settings
from django.utils import timezone

from notifications.clients import brevo
from notifications.repositories.circuit_repository import CircuitRepository
from notifications.repositories.email_quota_repository import EmailQuotaRepository

CIRCUIT = "brevo"


class EmailNotAttempted(brevo.BrevoError):
    """No se ha llegado a llamar a Brevo."""


class BrevoService:
    @staticmethod
    def send(address, subject, text):
        """Envía un correo. Lanza BrevoError si no sale."""
        if not brevo.is_configured():
            raise EmailNotAttempted(
                "Faltan NOTIFICATIONS_BREVO_API_KEY o NOTIFICATIONS_EMAIL_FROM."
            )

        # Primero el circuito: si está abierto, no se gasta un correo del límite diario.
        now = timezone.now()
        if not CircuitRepository.allow(CIRCUIT, now, _next_retry_at(now)):
            raise EmailNotAttempted("Brevo está fallando: no se le llama por ahora.")
        today = now.astimezone(UTC).date()
        if not EmailQuotaRepository.reserve(
            today, settings.NOTIFICATIONS_BREVO_DAILY_LIMIT
        ):
            raise EmailNotAttempted("Se ha alcanzado el límite de correos de hoy.")

        try:
            brevo.send_email(address, subject, text)
        except brevo.BrevoUnavailable:
            CircuitRepository.add_failure(
                CIRCUIT,
                settings.NOTIFICATIONS_BREVO_MAX_FAILURES,
                _next_retry_at(timezone.now()),
            )
            raise
        except brevo.BrevoError:
            # Brevo funciona, pero rechaza este correo. No cuenta como fallo.
            CircuitRepository.close_if_open(CIRCUIT)
            raise
        CircuitRepository.close(CIRCUIT)


def _next_retry_at(now):
    return now + timedelta(seconds=settings.NOTIFICATIONS_BREVO_OPEN_SECONDS)
