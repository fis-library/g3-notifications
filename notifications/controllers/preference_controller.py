from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from notifications.serializers import NotificationPreferenceSerializer
from notifications.services.preference_service import PreferenceService


@api_view(["GET", "PUT"])
def notification_preferences(request):

    user_id = request.query_params.get("user_id")

    if not user_id:
        return Response(
            {"error": "user_id is required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    if request.method == "GET":
        preferences = PreferenceService.get_preferences(user_id)
        serializer = NotificationPreferenceSerializer(preferences)

        return Response(serializer.data)

    serializer = NotificationPreferenceSerializer(
        data=request.data,
        partial=True
    )

    if serializer.is_valid():
        preferences = PreferenceService.update_preferences(
            user_id,
            serializer.validated_data
        )

        return Response(
            NotificationPreferenceSerializer(preferences).data
        )

    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST
    )
