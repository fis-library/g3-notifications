"""Acceso a la colección de eventos recibidos de otros micros."""

from notifications.models import NotificationEvent


class EventRepository:
    @staticmethod
    def create(data):
        """Lanza IntegrityError si ese micro ya había enviado el evento."""
        return NotificationEvent.objects.create(**data)
