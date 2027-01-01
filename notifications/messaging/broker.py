"""Exchanges y colas de RabbitMQ, según docs/infrastructure/broker.md.

Cada evento llega a su cola. Si falla al procesarlo, espera 10 s en `<cola>.retry` y vuelve.
Tras 3 intentos, o si está mal formado, acaba en `<cola>.dlq` para revisarlo a mano.
"""

from django.conf import settings
from kombu import Connection, Exchange, Queue

MAX_ATTEMPTS = 3
RETRY_DELAY_SECONDS = 10

events_exchange = Exchange("buks.events", type="topic", durable=True)
dead_letter_exchange = Exchange("buks.dlx", type="direct", durable=True)

# Cola -> evento que escucha.
EVENT_BY_QUEUE = {
    "notifications.completed-books": "stats-progress.progress.completed",
    "notifications.buddy-read-checkpoints": "buddy-reads.checkpoint.unlocked",
}


def connect():
    return Connection(
        settings.BROKER_URL,
        heartbeat=30,
        # Publicar espera a que RabbitMQ confirme que ha guardado el mensaje.
        transport_options={"confirm_publish": True},
    )


def retry_queue_name(queue_name):
    return f"{queue_name}.retry"


def dead_letter_queue_name(queue_name):
    return f"{queue_name}.dlq"


def main_queue(name):
    return Queue(
        name,
        events_exchange,
        routing_key=EVENT_BY_QUEUE[name],
        durable=True,
        queue_arguments={
            "x-queue-type": "quorum",
            # Red de seguridad: el proceso se cae varias veces con el mismo mensaje.
            "x-delivery-limit": MAX_ATTEMPTS,
            "x-dead-letter-exchange": dead_letter_exchange.name,
            "x-dead-letter-routing-key": dead_letter_queue_name(name),
        },
    )


def retry_queue(name):
    """Nadie la escucha: al pasar el tiempo, RabbitMQ devuelve el mensaje a su cola."""
    return Queue(
        retry_queue_name(name),
        durable=True,
        queue_arguments={
            "x-queue-type": "quorum",
            "x-message-ttl": RETRY_DELAY_SECONDS * 1000,
            "x-dead-letter-exchange": "",
            "x-dead-letter-routing-key": name,
        },
    )


def dead_letter_queue(name):
    return Queue(
        dead_letter_queue_name(name),
        dead_letter_exchange,
        routing_key=dead_letter_queue_name(name),
        durable=True,
        queue_arguments={"x-queue-type": "quorum"},
    )
