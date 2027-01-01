"""Reglas del envío de avisos por correo."""

import logging

from django.utils import timezone

from notifications.clients import auth, brevo
from notifications.repositories.email_delivery_repository import EmailDeliveryRepository
from notifications.services.preference_service import PreferenceService

logger = logging.getLogger(__name__)


class EmailService:
    @staticmethod
    def send_notification(notification):
        """Envía el aviso por correo y guarda el resultado.

        Devuelve None si no toca enviarlo: Brevo sin configurar o correo desactivado.
        """
        if not brevo.is_configured():
            return None
        if not PreferenceService.accepts_email(notification.user_id, notification.type):
            return None

        delivery = EmailDeliveryRepository.get_or_create(notification)
        address = auth.get_user_email(notification.user_id)
        if address is None:
            return EmailService._fail(
                delivery, "No se conoce el correo del usuario: Auth aún no lo da."
            )

        delivery.attempt_count += 1
        delivery.last_attempt_at = timezone.now()
        try:
            brevo.send_email(address, notification.title, notification.message)
        except brevo.BrevoError as exc:
            return EmailService._fail(delivery, str(exc))
        delivery.status = "sent"
        delivery.error_message = ""
        return EmailDeliveryRepository.save(delivery)

    @staticmethod
    def _fail(delivery, reason):
        logger.warning(
            "Correo no enviado (notificación %s): %s", delivery.notification_id, reason
        )
        delivery.status = "failed"
        delivery.error_message = reason
        return EmailDeliveryRepository.save(delivery)
