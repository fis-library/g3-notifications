"""Acceso a la colección de preferencias."""

from notifications.models import NotificationPreference


class PreferenceRepository:
    @staticmethod
    def get_or_create(user_id):
        preferences, _ = NotificationPreference.objects.get_or_create(user_id=user_id)
        return preferences

    @staticmethod
    def update(user_id, data):
        preferences = PreferenceRepository.get_or_create(user_id)
        for field, value in data.items():
            setattr(preferences, field, value)
        preferences.save()
        return preferences
