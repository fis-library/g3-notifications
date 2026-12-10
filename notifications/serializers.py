from rest_framework import serializers
from .models import Notification, NotificationPreference


class NotificationSerializer(serializers.ModelSerializer):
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
        read_only_fields = ["id", "created_at"]


class NotificationPreferenceSerializer(serializers.ModelSerializer):
    id = serializers.CharField(read_only=True)

    class Meta:
        model = NotificationPreference
        fields = [
            "id",
            "user_id",
            "in_app",
            "email",
            "book_completed",
            "club_activity",
            "recommendations",
            "loan_reminder",
            "updated_at",
        ]
        read_only_fields = ["id", "updated_at"]
