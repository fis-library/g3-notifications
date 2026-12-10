
from notifications.repositories.preference_repository import (
    PreferenceRepository,
)


class PreferenceService:

    @staticmethod
    def get_preferences(user_id):
        return PreferenceRepository.get_or_create(user_id)

    @staticmethod
    def update_preferences(user_id, data):
        allowed_fields = {
            "in_app",
            "email",
            "book_completed",
            "club_activity",
            "recommendations",
            "loan_reminder",
        }

        filtered_data = {
            key: value
            for key, value in data.items()
            if key in allowed_fields
        }

        return PreferenceRepository.update(user_id, filtered_data)
