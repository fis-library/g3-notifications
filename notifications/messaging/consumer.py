"""Escucha las colas de RabbitMQ. Las reglas de cada evento están en EventService."""

import logging

from django.db import close_old_connections
from kombu.mixins import ConsumerMixin

from notifications.messaging import broker
from notifications.services.event_service import EventService, InvalidEvent

logger = logging.getLogger(__name__)

ATTEMPT_HEADER = "x-attempt"


class EventConsumer(ConsumerMixin):
    """ConsumerMixin vuelve a conectar solo si se pierde la conexión."""

    def __init__(self, connection):
        self.connection = connection

    def get_consumers(self, Consumer, channel):
        # Las de errores y espera, primero: las principales envían mensajes a ellas.
        for name in broker.EVENT_BY_QUEUE:
            broker.dead_letter_queue(name)(channel).declare()
            broker.retry_queue(name)(channel).declare()
        return [
            Consumer(
                [broker.main_queue(name)],
                callbacks=[self._callback(name)],
                accept=["json"],
                prefetch_count=1,
            )
            for name in broker.EVENT_BY_QUEUE
        ]

    def on_decode_error(self, message, exc):
        logger.error("Mensaje que no es JSON, a la cola de errores")
        message.reject()

    def _callback(self, queue_name):
        return lambda body, message: self.process(queue_name, body, message)

    def process(self, queue_name, body, message):
        """Procesa un mensaje. Solo lo confirma (ACK) cuando está todo guardado."""
        close_old_connections()
        try:
            EventService.process(body)
        except InvalidEvent as exc:
            logger.error(
                "Evento no válido en %s, a la cola de errores: %s", queue_name, exc
            )
            message.reject()  # Repetirlo daría el mismo error.
        except Exception:  # noqa: BLE001  Falle lo que falle, se reintenta.
            self._retry(queue_name, body, message)
        else:
            message.ack()
        finally:
            close_old_connections()

    def _retry(self, queue_name, body, message):
        attempt = message.headers.get(ATTEMPT_HEADER, 1)
        logger.exception("Fallo en %s (intento %s)", queue_name, attempt)
        if attempt >= broker.MAX_ATTEMPTS:
            message.reject()
            return
        # Primero se guarda la copia y después se confirma el original: si el proceso muere
        # en medio, el mensaje se repite, pero no se pierde.
        self.publish_retry(queue_name, body, {ATTEMPT_HEADER: attempt + 1})
        message.ack()

    def publish_retry(self, queue_name, body, headers):
        # Conexión aparte: mientras se espera la confirmación no llegan otros mensajes.
        with self.connection.clone() as connection:
            connection.Producer().publish(
                body,
                routing_key=broker.retry_queue_name(queue_name),
                headers=headers,
                serializer="json",
                delivery_mode=2,
                # Error si la cola de espera no existe, en vez de perder el mensaje.
                mandatory=True,
            )
