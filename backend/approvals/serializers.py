from rest_framework import serializers


class LeaveApprovalCommentSerializer(serializers.Serializer):
    """Validate optional approval comment."""

    comment = serializers.CharField(
        max_length=500,
        required=False,
        allow_blank=True,
        default="",
        trim_whitespace=True,
    )


class LeaveRejectionSerializer(serializers.Serializer):
    """Validate required non-blank rejection comment."""

    comment = serializers.CharField(
        max_length=500,
        required=True,
        allow_blank=False,
        trim_whitespace=True,
    )
