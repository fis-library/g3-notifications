"""Contador de correos de cada día."""

from django.db.models import F

from notifications.models import EmailQuota


class EmailQuotaRepository:
    @staticmethod
    def reserve(day, limit):
        """Reserva un correo. Devuelve False si ya no quedan ese día.

        Comprueba y suma en una sola operación de MongoDB: aunque lleguen dos peticiones a
        la vez, el último hueco solo se lo lleva una.
        """
        EmailQuota.objects.get_or_create(day=day)
        reserved = EmailQuota.objects.filter(day=day, used__lt=limit).update(
            used=F("used") + 1
        )
        return reserved == 1
