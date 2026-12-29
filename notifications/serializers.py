from rest_framework import serializers

from notifications.models import Notification, NotificationPreference


class NotificationSerializer(serializers.ModelSerializer):
    """Lo que devuelve la API."""

    id = serializers.CharField(read_only=True)

    class Meta:
        model = Notification
        fields = [
            "id",
            "user_id",
            "type",
            "title",
            "message",
            "source_service",
            "event_id",
            "read_at",
            "created_at",
        ]
        read_only_fields = fields


class NotificationCreateSerializer(serializers.Serializer):
    """Cuerpo del POST."""

    user_id = serializers.CharField(
        max_length=100,
        required=False,
        help_text="Destinatario. Si falta, el usuario del token.",
    )
    type = serializers.ChoiceField(choices=Notification.TYPE_CHOICES)
    title = serializers.CharField(max_length=150)
    message = serializers.CharField(max_length=2000)
    source_service = serializers.CharField(max_length=100)
    event_id = serializers.CharField(
        max_length=100,
        required=False,
        help_text="Id del evento. Si falta, se genera uno.",
    )


class NotificationUpdateSerializer(serializers.Serializer):
    """Cuerpo del PUT: lo único que cambia de un aviso es si está leído."""

    read = serializers.BooleanField()


class NotificationFilterSerializer(serializers.Serializer):
    """Filtros del listado."""

    read = serializers.BooleanField(required=False, allow_null=True, default=None)
    type = serializers.ChoiceField(choices=Notification.TYPE_CHOICES, required=False)


class NotificationPageSerializer(serializers.Serializer):
    items = NotificationSerializer(many=True)
    total = serializers.IntegerField()
    limit = serializers.IntegerField()
    offset = serializers.IntegerField()


class NotificationPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationPreference
        fields = [
            "user_id",
            "in_app",
            "email",
            "book_completed",
            "club_activity",
            "recommendations",
            "loan_reminder",
            "updated_at",
        ]
        read_only_fields = ["user_id", "updated_at"]


class ErrorSerializer(serializers.Serializer):
    code = serializers.CharField()
    message = serializers.CharField()
    details = serializers.DictField(required=False)
