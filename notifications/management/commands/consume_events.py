"""Proceso que escucha los eventos de otros micros. Va aparte del servidor web."""

import logging
import signal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from notifications.messaging import broker
from notifications.messaging.consumer import EventConsumer

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Escucha los eventos de RabbitMQ y los convierte en avisos."

    def handle(self, *args, **options):
        if not settings.BROKER_URL:
            raise CommandError("Falta BROKER_URL.")
        with broker.connect() as connection:
            consumer = EventConsumer(connection)

            def stop(signum, frame):
                consumer.should_stop = True  # Termina el mensaje actual y sale.

            signal.signal(signal.SIGTERM, stop)
            signal.signal(signal.SIGINT, stop)
            logger.info("Escuchando: %s", ", ".join(broker.EVENT_BY_QUEUE))
            consumer.run()
