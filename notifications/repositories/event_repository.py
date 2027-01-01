"""Acceso a la colección de eventos recibidos de otros micros."""

from notifications.models import NotificationEvent


class EventRepository:
    @staticmethod
    def exists(source_service, event_id):
        return NotificationEvent.objects.filter(
            source_service=source_service, event_id=event_id
        ).exists()

    @staticmethod
    def create(data):
        """Lanza IntegrityError si ese micro ya había enviado el evento."""
        return NotificationEvent.objects.create(**data)
