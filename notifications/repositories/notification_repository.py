from notifications.models import Notification


class NotificationRepository:

    @staticmethod
    def get_all(user_id):
        return Notification.objects.filter(
            user_id=user_id
        ).order_by("-created_at")

    @staticmethod
    def get_by_id(notification_id, user_id):
        return Notification.objects.filter(
            id=notification_id,
            user_id=user_id
        ).first()

    @staticmethod
    def create(data):
        return Notification.objects.create(**data)

    @staticmethod
    def delete(notification):
        notification.delete()

    @staticmethod
    def save(notification):
        notification.save()
        return notification
