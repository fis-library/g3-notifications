"""Reglas de las preferencias de cada usuario."""

from notifications.repositories.preference_repository import PreferenceRepository

# Qué preferencia controla cada tipo de notificación.
PREFERENCE_BY_TYPE = {
    "book_completed": "book_completed",
    "club_activity": "club_activity",
    "recommendation": "recommendations",
    "loan_reminder": "loan_reminder",
}


class PreferenceService:
    @staticmethod
    def get_preferences(user_id):
        return PreferenceRepository.get_or_create(user_id)

    @staticmethod
    def update_preferences(user_id, data):
        return PreferenceRepository.update(user_id, data)

    @staticmethod
    def accepts_email(user_id, notification_type):
        preferences = PreferenceRepository.get_or_create(user_id)
        return preferences.email and getattr(
            preferences, PREFERENCE_BY_TYPE[notification_type]
        )

    @staticmethod
    def accepts_in_app(user_id, notification_type):
        preferences = PreferenceRepository.get_or_create(user_id)
        return preferences.in_app and getattr(
            preferences, PREFERENCE_BY_TYPE[notification_type]
        )
