from django.conf import settings
from django.urls import include, path

urlpatterns = [
    path(settings.API_PREFIX, include("notifications.urls")),
]

handler404 = "notifications.errors.not_found_view"
handler500 = "notifications.errors.server_error_view"
