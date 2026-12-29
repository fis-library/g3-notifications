"""Acceso a la colección de notificaciones. Aquí no hay reglas de negocio."""

from django.core.exceptions import ValidationError

from notifications.models import Notification


class NotificationRepository:
    @staticmethod
    def get_all(user_id, read=None, type=None):
        notifications = Notification.objects.filter(user_id=user_id)
        if read is not None:
            notifications = notifications.filter(read_at__isnull=not read)
        if type is not None:
            notifications = notifications.filter(type=type)
        return notifications.order_by("-created_at")

    @staticmethod
    def get_by_id(notification_id, user_id):
        try:
            return Notification.objects.filter(
                id=notification_id, user_id=user_id
            ).first()
        except ValidationError:  # El id no tiene forma de ObjectId.
            return None

    @staticmethod
    def create(data):
        return Notification.objects.create(**data)

    @staticmethod
    def save(notification):
        notification.save()
        return notification

    @staticmethod
    def delete(notification):
        notification.delete()
