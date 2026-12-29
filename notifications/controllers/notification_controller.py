"""Endpoints de notificaciones. Traducen HTTP a llamadas al servicio."""

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.reverse import reverse
from rest_framework.views import APIView

from notifications.pagination import ItemsPagination
from notifications.serializers import (
    ErrorSerializer,
    NotificationCreateSerializer,
    NotificationFilterSerializer,
    NotificationPageSerializer,
    NotificationSerializer,
    NotificationUpdateSerializer,
)
from notifications.services.notification_service import NotificationService


class NotificationListController(APIView):
    @extend_schema(
        operation_id="listNotifications",
        summary="Lista tus notificaciones, de la más nueva a la más antigua",
        parameters=[
            NotificationFilterSerializer,
            OpenApiParameter(
                "limit", int, description="Cuántas devolver (20, máximo 100)."
            ),
            OpenApiParameter("offset", int, description="Cuántas saltar."),
        ],
        responses={
            200: NotificationPageSerializer,
            400: ErrorSerializer,
            401: ErrorSerializer,
        },
    )
    def get(self, request):
        filters = NotificationFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        notifications = NotificationService.list_notifications(
            request.user.id, **filters.validated_data
        )

        paginator = ItemsPagination()
        page = paginator.paginate_queryset(notifications, request)
        return paginator.get_paginated_response(
            NotificationSerializer(page, many=True).data
        )

    @extend_schema(
        operation_id="createNotification",
        summary="Crea una notificación",
        description=(
            "Un usuario solo puede crearse avisos a sí mismo; un administrador, a cualquiera. "
            "Responde 204, sin guardar nada, si el destinatario ha desactivado ese tipo de avisos."
        ),
        request=NotificationCreateSerializer,
        responses={
            201: NotificationSerializer,
            204: None,
            400: ErrorSerializer,
            401: ErrorSerializer,
            403: ErrorSerializer,
            409: ErrorSerializer,
        },
    )
    def post(self, request):
        serializer = NotificationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = {"user_id": request.user.id, **serializer.validated_data}

        if data["user_id"] != request.user.id and not request.user.is_admin:
            raise PermissionDenied("No puedes crear notificaciones para otro usuario.")

        notification = NotificationService.create_notification(data)
        if notification is None:
            return Response(status=status.HTTP_204_NO_CONTENT)

        location = reverse("notification-detail", args=[str(notification.id)])
        return Response(
            NotificationSerializer(notification).data,
            status=status.HTTP_201_CREATED,
            headers={"Location": location},
        )


class NotificationDetailController(APIView):
    @extend_schema(
        operation_id="getNotification",
        summary="Consulta una de tus notificaciones",
        responses={
            200: NotificationSerializer,
            401: ErrorSerializer,
            404: ErrorSerializer,
        },
    )
    def get(self, request, notification_id):
        notification = NotificationService.get_notification(
            notification_id, request.user.id
        )
        return Response(NotificationSerializer(notification).data)

    @extend_schema(
        operation_id="updateNotification",
        summary="Marca una notificación como leída o no leída",
        request=NotificationUpdateSerializer,
        responses={
            200: NotificationSerializer,
            400: ErrorSerializer,
            401: ErrorSerializer,
            404: ErrorSerializer,
        },
    )
    def put(self, request, notification_id):
        serializer = NotificationUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        notification = NotificationService.set_read(
            notification_id, request.user.id, serializer.validated_data["read"]
        )
        return Response(NotificationSerializer(notification).data)

    @extend_schema(
        operation_id="deleteNotification",
        summary="Borra una de tus notificaciones",
        responses={204: None, 401: ErrorSerializer, 404: ErrorSerializer},
    )
    def delete(self, request, notification_id):
        NotificationService.delete_notification(notification_id, request.user.id)
        return Response(status=status.HTTP_204_NO_CONTENT)
