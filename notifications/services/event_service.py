"""Convierte los eventos de otros micros en avisos.

Para añadir un evento: una clase con sus datos, una función que devuelva el aviso, una línea
en HANDLERS y su cola en notifications/messaging/broker.py.
"""

from django.db import IntegrityError
from rest_framework import serializers

from notifications.errors import DuplicateEvent
from notifications.repositories.event_repository import EventRepository
from notifications.services.notification_service import NotificationService


class InvalidEvent(Exception):
    """El mensaje no cumple el contrato. El texto no lleva datos del usuario."""


class EnvelopeSerializer(serializers.Serializer):
    """Sobre común de todos los eventos (docs/infrastructure/broker.md)."""

    id = serializers.UUIDField()
    type = serializers.CharField(max_length=100)
    source = serializers.CharField(max_length=100)
    occurredAt = serializers.DateTimeField()
    data = serializers.DictField()


class BookCompletedData(serializers.Serializer):
    userId = serializers.CharField(max_length=100)
    bookId = serializers.CharField(max_length=100)
    completedAt = serializers.DateTimeField()


class CheckpointUnlockedData(serializers.Serializer):
    userId = serializers.CharField(max_length=100)
    title = serializers.CharField(max_length=500)


def book_completed(data):
    # El evento no trae el título del libro.
    return {
        "type": "book_completed",
        "title": "¡Has terminado un libro!",
        "message": "Enhorabuena por completar tu lectura.",
    }


def checkpoint_unlocked(data):
    return {
        "type": "club_activity",
        "title": "Nuevo punto de control desbloqueado",
        "message": f"Se ha desbloqueado «{data['title']}» en tu lectura conjunta.",
    }


# Tipo de evento -> (datos que trae, aviso que genera).
HANDLERS = {
    "stats-progress.progress.completed": (BookCompletedData, book_completed),
    "buddy-reads.checkpoint.unlocked": (CheckpointUnlockedData, checkpoint_unlocked),
}


class EventService:
    @staticmethod
    def process(body):
        """Crea el aviso del evento. Si ya se había procesado, no hace nada."""
        event = _validate(EnvelopeSerializer, body)
        if event["type"] not in HANDLERS:
            raise InvalidEvent("tipo de evento desconocido")
        data_class, build_notification = HANDLERS[event["type"]]
        data = _validate(data_class, event["data"])

        source, event_id = event["source"], str(event["id"])
        if EventRepository.exists(source, event_id):
            return

        # El evento se apunta al final. Si el proceso muere antes, el mensaje vuelve a llegar:
        # el aviso que ya existe da DuplicateEvent y solo falta apuntarlo.
        try:
            NotificationService.create_notification(
                {
                    "user_id": data["userId"],
                    "source_service": source,
                    "event_id": event_id,
                    **build_notification(data),
                }
            )
        except DuplicateEvent:
            pass
        try:
            EventRepository.create(
                {
                    "event_id": event_id,
                    "event_type": event["type"],
                    "source_service": source,
                    "user_id": data["userId"],
                    "occurred_at": event["occurredAt"],
                    # Solo los campos conocidos: si llega algo de más, no se guarda.
                    "payload": {name: event["data"][name] for name in data},
                }
            )
        except IntegrityError:
            pass  # Otro proceso lo acaba de apuntar.


def _validate(serializer_class, values):
    serializer = serializer_class(data=values)
    if not serializer.is_valid():
        raise InvalidEvent(
            f"campos incorrectos: {', '.join(sorted(serializer.errors))}"
        )
    return serializer.validated_data
