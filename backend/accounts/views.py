from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenRefreshView

from accounts.serializers import (
    ActiveTokenRefreshSerializer,
    EmployeeProfileSerializer,
    LoginSerializer,
)
from accounts.services import (
    get_employee_profile_data,
    get_employee_with_relations,
    issue_tokens_for_employee,
)
from core.permissions import IsActiveEmployee


class LoginView(APIView):
    """Authenticate an employee with email and password and issue JWT tokens."""

    authentication_classes = ()
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def get_authenticate_header(self, request):
        # Preserve 401 status for AuthenticationFailed when authentication_classes is empty.
        return 'Bearer realm="api"'

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        employee = get_employee_with_relations(serializer.validated_data["employee"].pk)
        tokens = issue_tokens_for_employee(employee)
        profile = get_employee_profile_data(employee)
        return Response(
            {
                "access": tokens["access"],
                "refresh": tokens["refresh"],
                "user": EmployeeProfileSerializer(profile).data,
            },
            status=status.HTTP_200_OK,
        )


class RefreshView(TokenRefreshView):
    """Issue a new access token from a valid refresh token for an active employee."""

    authentication_classes = ()
    permission_classes = [AllowAny]
    serializer_class = ActiveTokenRefreshSerializer


class MeView(APIView):
    """Return the authenticated employee's profile and permission flags."""

    permission_classes = [IsAuthenticated, IsActiveEmployee]

    def get(self, request):
        employee = get_employee_with_relations(request.user.pk)
        profile = get_employee_profile_data(employee)
        return Response(
            EmployeeProfileSerializer(profile).data,
            status=status.HTTP_200_OK,
        )
