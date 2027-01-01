"""Publica un evento de ejemplo, como si fuera otro micro. Solo para desarrollo."""

from datetime import UTC, datetime
from uuid import uuid4

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from notifications.messaging import broker

EXAMPLES = {
    "stats-progress.progress.completed": {
        "bookId": "libro-1",
        "completedAt": "2027-01-01T10:00:00Z",
    },
    "buddy-reads.checkpoint.unlocked": {"title": "Capítulo 3"},
}


class Command(BaseCommand):
    help = "Publica un evento de ejemplo en RabbitMQ (solo con ENV=local o ENV=ci)."

    def add_arguments(self, parser):
        parser.add_argument("--type", choices=EXAMPLES, default=next(iter(EXAMPLES)))
        parser.add_argument("--user", default="ana", help="Id del usuario (ana).")
        parser.add_argument("--id", default=None, help="Id del evento, para repetirlo.")

    def handle(self, *args, **options):
        if settings.ENV not in ("local", "ci"):
            raise CommandError("Solo se puede usar en local.")
        if not settings.BROKER_URL:
            raise CommandError("Falta BROKER_URL.")
        event_type = options["type"]
        event = {
            "id": options["id"] or str(uuid4()),
            "type": event_type,
            "source": event_type.split(".")[0],
            "occurredAt": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "data": {"userId": options["user"], **EXAMPLES[event_type]},
        }
        with broker.connect() as connection:
            connection.Producer().publish(
                event,
                exchange=broker.events_exchange,
                routing_key=event_type,
                declare=[broker.events_exchange],
                serializer="json",
                delivery_mode=2,
            )
        self.stdout.write(f"Publicado {event_type} con id {event['id']}")
