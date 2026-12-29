"""Endpoints de preferencias."""

from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from notifications.serializers import ErrorSerializer, NotificationPreferenceSerializer
from notifications.services.preference_service import PreferenceService


class PreferenceController(APIView):
    @extend_schema(
        operation_id="getPreferences",
        summary="Consulta tus preferencias (si no existen, crea las predeterminadas)",
        responses={200: NotificationPreferenceSerializer, 401: ErrorSerializer},
    )
    def get(self, request):
        preferences = PreferenceService.get_preferences(request.user.id)
        return Response(NotificationPreferenceSerializer(preferences).data)

    @extend_schema(
        operation_id="updatePreferences",
        summary="Cambia tus preferencias; lo que no envíes se queda como estaba",
        request=NotificationPreferenceSerializer,
        responses={
            200: NotificationPreferenceSerializer,
            400: ErrorSerializer,
            401: ErrorSerializer,
        },
    )
    def put(self, request):
        serializer = NotificationPreferenceSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        preferences = PreferenceService.update_preferences(
            request.user.id, serializer.validated_data
        )
        return Response(NotificationPreferenceSerializer(preferences).data)
