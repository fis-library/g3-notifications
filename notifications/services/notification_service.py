"""Reglas de las notificaciones."""

import logging
from uuid import uuid4

from django.db import IntegrityError
from django.utils import timezone

from notifications.errors import DuplicateEvent, NotificationNotFound
from notifications.repositories.notification_repository import NotificationRepository
from notifications.services.email_service import EmailService
from notifications.services.preference_service import PreferenceService

logger = logging.getLogger(__name__)


class NotificationService:
    @staticmethod
    def list_notifications(user_id, read=None, type=None):
        return NotificationRepository.get_all(user_id, read=read, type=type)

    @staticmethod
    def get_notification(notification_id, user_id):
        notification = NotificationRepository.get_by_id(notification_id, user_id)
        if notification is None:
            raise NotificationNotFound
        return notification

    @staticmethod
    def create_notification(data):
        """Guarda el aviso. Devuelve None si el usuario ha desactivado ese tipo de avisos."""
        if not PreferenceService.accepts_in_app(data["user_id"], data["type"]):
            return None
        try:
            notification = NotificationRepository.create(
                {"event_id": str(uuid4()), **data}
            )
        except IntegrityError as exc:
            raise DuplicateEvent from exc

        try:
            EmailService.send_notification(notification)
        except Exception:  # El aviso ya está guardado: el correo nunca lo estropea.
            logger.exception("Error al enviar el correo de %s", notification.id)
        return notification

    @staticmethod
    def set_read(notification_id, user_id, read):
        notification = NotificationService.get_notification(notification_id, user_id)
        if not read:
            notification.read_at = None
        elif (
            notification.read_at is None
        ):  # Si ya estaba leída, conserva la primera fecha.
            notification.read_at = timezone.now()
        return NotificationRepository.save(notification)

    @staticmethod
    def delete_notification(notification_id, user_id):
        notification = NotificationService.get_notification(notification_id, user_id)
        NotificationRepository.delete(notification)
