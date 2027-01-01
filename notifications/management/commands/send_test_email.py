"""Envía un correo de verdad para comprobar la clave y el remitente de Brevo."""

from django.core.management.base import BaseCommand, CommandError

from notifications.clients import brevo
from notifications.services.brevo_service import BrevoService


class Command(BaseCommand):
    help = "Envía un correo de prueba con Brevo a la dirección indicada."

    def add_arguments(self, parser):
        parser.add_argument("address", help="Dirección que recibirá el correo.")

    def handle(self, *args, **options):
        try:
            BrevoService.send(
                options["address"],
                "Correo de prueba de bUkS",
                "Si lees esto, Notificaciones ya puede enviar correos con Brevo.",
            )
        except brevo.BrevoError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write("Brevo ha aceptado el correo. Mira también en spam.")
