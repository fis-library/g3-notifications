from django.urls import path
from drf_spectacular.renderers import OpenApiJsonRenderer
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from notifications.controllers.health_controller import health, ready
from notifications.controllers.notification_controller import (
    NotificationDetailController,
    NotificationListController,
)
from notifications.controllers.preference_controller import PreferenceController

# Las rutas fijas van antes que <notification_id>, que aceptaría cualquier texto.
urlpatterns = [
    path("", NotificationListController.as_view(), name="notification-list"),
    path("/health", health, name="health"),
    path("/ready", ready, name="ready"),
    path(
        "/openapi.json",
        SpectacularAPIView.as_view(renderer_classes=[OpenApiJsonRenderer]),
        name="schema",
    ),
    path("/docs", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
    path("/preferences", PreferenceController.as_view(), name="preferences"),
    path(
        "/<str:notification_id>",
        NotificationDetailController.as_view(),
        name="notification-detail",
    ),
]
