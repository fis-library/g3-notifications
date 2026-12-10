
from django.utils import timezone

from notifications.repositories.notification_repository import (
    NotificationRepository,
)


class NotificationService:

    @staticmethod
    def list_notifications(user_id):
        return NotificationRepository.get_all(user_id)

    @staticmethod
    def get_notification(notification_id, user_id):
        return NotificationRepository.get_by_id(
            notification_id, user_id
        )

    @staticmethod
    def create_notification(data):
        return NotificationRepository.create(data)

    @staticmethod
    def mark_as_read(notification_id, user_id):
        notification = NotificationRepository.get_by_id(
            notification_id, user_id
        )

        if notification is None:
            return None

        notification.read_at = timezone.now()
        return NotificationRepository.save(notification)

    @staticmethod
    def delete_notification(notification_id, user_id):
        notification = NotificationRepository.get_by_id(
            notification_id, user_id
        )

        if notification is None:
            return False

        NotificationRepository.delete(notification)
        return True
