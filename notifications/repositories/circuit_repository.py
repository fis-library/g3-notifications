"""Estado del circuit breaker. Está en MongoDB porque lo comparten todos los procesos."""

from django.db.models import F

from notifications.models import Circuit


class CircuitRepository:
    @staticmethod
    def allow(name, now, next_retry_at):
        """Dice si se puede llamar al servicio.

        Si ya toca probar de nuevo, solo una petición consigue el permiso: al llevárselo
        aplaza la siguiente prueba. Así, si esa petición muere a medias, habrá otra prueba.
        """
        circuit, _ = Circuit.objects.get_or_create(name=name)
        if circuit.retry_at is None:
            return True
        claimed = Circuit.objects.filter(name=name, retry_at__lte=now).update(
            retry_at=next_retry_at
        )
        return claimed == 1

    @staticmethod
    def add_failure(name, max_failures, next_retry_at):
        """Suma un fallo y abre el circuito si ya hay demasiados seguidos."""
        Circuit.objects.filter(name=name).update(failures=F("failures") + 1)
        Circuit.objects.filter(name=name, failures__gte=max_failures).update(
            retry_at=next_retry_at
        )

    @staticmethod
    def close(name):
        Circuit.objects.filter(name=name).update(failures=0, retry_at=None)

    @staticmethod
    def close_if_open(name):
        Circuit.objects.filter(name=name, retry_at__isnull=False).update(
            failures=0, retry_at=None
        )
