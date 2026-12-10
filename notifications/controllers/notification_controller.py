from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from notifications.serializers import NotificationSerializer
from notifications.services.notification_service import NotificationService


@api_view(["GET", "POST"])
def notification_list_create(request):
    if request.method == "GET":
        user_id = request.query_params.get("user_id")

        if not user_id:
            return Response(
                {"error": "user_id is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        notifications = NotificationService.list_notifications(user_id)
        serializer = NotificationSerializer(notifications, many=True)

        return Response(serializer.data)

    serializer = NotificationSerializer(data=request.data)

    if serializer.is_valid():
        notification = NotificationService.create_notification(
            serializer.validated_data
        )

        return Response(
            NotificationSerializer(notification).data,
            status=status.HTTP_201_CREATED
        )

    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST
    )


@api_view(["GET", "PATCH", "DELETE"])
def notification_detail(request, notification_id):
    user_id = request.query_params.get("user_id")

    if not user_id:
        return Response(
            {"error": "user_id is required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    notification = NotificationService.get_notification(
        notification_id, user_id
    )

    if notification is None:
        return Response(
            {"error": "Notification not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    if request.method == "GET":
        serializer = NotificationSerializer(notification)
        return Response(serializer.data)

    if request.method == "PATCH":
        notification = NotificationService.mark_as_read(
            notification_id, user_id
        )
        return Response(NotificationSerializer(notification).data)

    if request.method == "DELETE":
        NotificationService.delete_notification(
            notification_id, user_id
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
