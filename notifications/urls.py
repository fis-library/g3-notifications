from django.urls import path

from notifications.controllers.notification_controller import (
    notification_list_create,
    notification_detail,
)
from notifications.controllers.preference_controller import (
    notification_preferences,
)

urlpatterns = [
    path(
        "notifications/",
        notification_list_create,
        name="notification-list-create",
    ),
    path(
        "notifications/preferences/",
        notification_preferences,
        name="notification-preferences",
    ),
    path(
        "notifications/<str:notification_id>/",
        notification_detail,
        name="notification-detail",
    ),
]
