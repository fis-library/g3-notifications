
from notifications.models import NotificationPreference


class PreferenceRepository:

    @staticmethod
    def get_or_create(user_id):
        preference, created = NotificationPreference.objects.get_or_create(
            user_id=user_id
        )
        return preference

    @staticmethod
    def update(user_id, data):
        preference = PreferenceRepository.get_or_create(user_id)

        for field, value in data.items():
            setattr(preference, field, value)

        preference.save()
        return preference
