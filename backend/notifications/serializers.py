from rest_framework import serializers


class NotificationSerializer(serializers.Serializer):
    """Read-only serializer for an employee's in-app notification items."""

    id = serializers.IntegerField()
    leave_request = serializers.IntegerField(source="leave_request_id", allow_null=True)
    message = serializers.CharField()
    is_read = serializers.BooleanField()
    created_at = serializers.DateTimeField()
