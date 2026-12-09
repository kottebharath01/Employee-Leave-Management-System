from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.permissions import IsActiveEmployee
from leaves.views import LeaveRequestPagination
from notifications import services
from notifications.serializers import NotificationSerializer

ERR_INVALID_IS_READ = "Invalid 'is_read' filter. Use 'true' or 'false'."


class NotificationListView(APIView):
    """List paginated notifications belonging to the authenticated active employee."""

    permission_classes = [IsAuthenticated, IsActiveEmployee]

    def get(self, request):
        is_read = None
        is_read_param = request.query_params.get("is_read")
        if is_read_param is not None:
            normalized = is_read_param.strip().lower()
            if normalized not in services.VALID_IS_READ_VALUES:
                return Response(
                    {"is_read": [ERR_INVALID_IS_READ]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            is_read = services.VALID_IS_READ_VALUES[normalized]

        queryset = services.list_my_notifications(request.user, is_read=is_read)
        paginator = LeaveRequestPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = NotificationSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class NotificationUnreadCountView(APIView):
    """Return unread notification count for the authenticated active employee."""

    permission_classes = [IsAuthenticated, IsActiveEmployee]

    def get(self, request):
        count = services.get_unread_count(request.user)
        return Response({"unread_count": count}, status=status.HTTP_200_OK)


class NotificationMarkReadView(APIView):
    """Idempotently mark one owned notification as read."""

    permission_classes = [IsAuthenticated, IsActiveEmployee]

    def post(self, request, pk):
        notification = services.mark_notification_read(request.user, pk)
        if notification is None:
            raise NotFound("Notification not found.")
        return Response(
            NotificationSerializer(notification).data,
            status=status.HTTP_200_OK,
        )


class NotificationMarkAllReadView(APIView):
    """Mark all unread notifications owned by the caller as read."""

    permission_classes = [IsAuthenticated, IsActiveEmployee]

    def post(self, request):
        updated_count = services.mark_all_notifications_read(request.user)
        return Response({"updated_count": updated_count}, status=status.HTTP_200_OK)
