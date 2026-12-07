from rest_framework import serializers

from leaves.models import LeaveType
from leaves.request_services import format_employee_name


class EmployeeNameMixin(serializers.Serializer):
    """Provide a computed 'name' field formatted from first_name and last_name."""

    name = serializers.SerializerMethodField()

    def get_name(self, obj):
        return format_employee_name(obj)


class LeaveTypeSerializer(serializers.ModelSerializer):
    """Read-only leave type serializer for the apply-leave form."""

    class Meta:
        model = LeaveType
        fields = ("id", "name", "default_days_per_year", "requires_balance")


class LeaveEmployeeSummarySerializer(EmployeeNameMixin):
    """Nested applicant summary included in leave request responses."""

    id = serializers.IntegerField()
    employee_code = serializers.CharField()


class LeaveTypeSummarySerializer(serializers.Serializer):
    """Nested leave type summary included in leave request responses."""

    id = serializers.IntegerField()
    name = serializers.CharField()
    requires_balance = serializers.BooleanField()


class ApproverSummarySerializer(EmployeeNameMixin):
    """Nested actor summary for ApprovalHistory rows."""

    id = serializers.IntegerField()


class ApprovalHistoryItemSerializer(serializers.Serializer):
    """Read-only serializer for immutable approval/cancellation history entries."""

    id = serializers.IntegerField()
    action = serializers.CharField()
    approver = ApproverSummarySerializer()
    comment = serializers.CharField()
    created_at = serializers.DateTimeField()


class LeaveRequestSerializer(serializers.Serializer):
    """Read-only serializer for employee leave request items."""

    id = serializers.IntegerField()
    employee = LeaveEmployeeSummarySerializer()
    leave_type = LeaveTypeSummarySerializer()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    total_days = serializers.IntegerField()
    reason = serializers.CharField()
    status = serializers.CharField()
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()


class LeaveRequestDetailSerializer(LeaveRequestSerializer):
    """Read-only serializer for leave request detail including history entries."""

    approval_history = ApprovalHistoryItemSerializer(many=True)


class LeaveRequestPreviewSerializer(serializers.Serializer):
    """Validate leave type and date inputs shared by preview and create endpoints."""

    leave_type = serializers.PrimaryKeyRelatedField(queryset=LeaveType.objects.all())
    start_date = serializers.DateField()
    end_date = serializers.DateField()


class LeaveRequestCreateSerializer(LeaveRequestPreviewSerializer):
    """Validate inputs for creating a leave request (ignores client status/employee/days)."""

    reason = serializers.CharField(
        max_length=1000,
        allow_blank=False,
        trim_whitespace=True,
    )


class LeaveRequestCancelSerializer(serializers.Serializer):
    """Validate optional cancellation comment."""

    comment = serializers.CharField(
        max_length=500,
        required=False,
        allow_blank=True,
        default="",
        trim_whitespace=True,
    )


class LeaveRequestPreviewResponseSerializer(serializers.Serializer):
    """Serialize leave preview calculation and validation result."""

    working_days = serializers.IntegerField()
    balance_now = serializers.IntegerField(allow_null=True)
    balance_after = serializers.IntegerField(allow_null=True)
    approver = serializers.CharField(allow_null=True)
    valid = serializers.BooleanField()
    message = serializers.CharField(allow_null=True)


class BalanceLeaveTypeSerializer(serializers.Serializer):
    """Nested leave type identifier/name for balance responses."""

    id = serializers.IntegerField()
    name = serializers.CharField()


class LeaveBalanceItemSerializer(serializers.Serializer):
    """Serialize an employee's annual leave balance summary."""

    leave_type = BalanceLeaveTypeSerializer()
    year = serializers.IntegerField()
    total = serializers.IntegerField()
    used = serializers.IntegerField()
    pending = serializers.IntegerField()
    available = serializers.IntegerField()
