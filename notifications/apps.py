from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    default_auto_field = "django_mongodb_backend.fields.ObjectIdAutoField"
    name = "notifications"

    def ready(self):
        from notifications import schema  # noqa: F401  Registra la extensión de OpenAPI.
