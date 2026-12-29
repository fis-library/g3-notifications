"""Acceso a la colección de envíos de correo."""

from notifications.models import EmailDelivery


class EmailDeliveryRepository:
    @staticmethod
    def get_or_create(notification):
        delivery, _ = EmailDelivery.objects.get_or_create(notification=notification)
        return delivery

    @staticmethod
    def save(delivery):
        delivery.save()
        return delivery
