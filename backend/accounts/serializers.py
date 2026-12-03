from django.contrib.auth import get_user_model
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings

from accounts.services import authenticate_employee, ensure_active_employee_exists

Employee = get_user_model()


class LoginSerializer(serializers.Serializer):
    """Validate email/password credentials and attach authenticated employee."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        employee = authenticate_employee(
            request=self.context.get("request"),
            email=attrs["email"],
            password=attrs["password"],
        )
        attrs["employee"] = employee
        return attrs


class ActiveTokenRefreshSerializer(TokenRefreshSerializer):
    """Ensure refresh fails with 401 if the employee was deleted or deactivated."""

    def validate(self, attrs):
        try:
            data = super().validate(attrs)
        except Employee.DoesNotExist as exc:
            raise AuthenticationFailed("Invalid or expired refresh token.") from exc

        token = self.token_class(attrs["refresh"])
        user_id = token.get(api_settings.USER_ID_CLAIM)
        ensure_active_employee_exists(user_id)
        return data


class ManagerSummarySerializer(serializers.Serializer):
    """Nested manager summary returned in profile responses."""

    id = serializers.IntegerField()
    name = serializers.CharField()


class EmployeeProfileSerializer(serializers.Serializer):
    """Read-only employee profile response (never includes password)."""

    id = serializers.IntegerField()
    email = serializers.EmailField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    employee_code = serializers.CharField()
    role = serializers.CharField()
    department = serializers.CharField()
    manager = ManagerSummarySerializer(allow_null=True)
    can_approve = serializers.BooleanField()
    can_view_all_requests = serializers.BooleanField()
