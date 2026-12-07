from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.permissions import IsActiveEmployee
from leaves import request_services
from leaves.models import LeaveStatus, LeaveType
from leaves.serializers import (
    LeaveBalanceItemSerializer,
    LeaveRequestCancelSerializer,
    LeaveRequestCreateSerializer,
    LeaveRequestDetailSerializer,
    LeaveRequestPreviewResponseSerializer,
    LeaveRequestPreviewSerializer,
    LeaveRequestSerializer,
    LeaveTypeSerializer,
)
from leaves.services import LeaveRuleError


class LeaveRequestPagination(PageNumberPagination):
    """Small page-number pagination scoped to employee leave request lists."""

    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 50


def _leave_rule_error_response(exc):
    """Map domain LeaveRuleError to a uniform HTTP 400 detail payload."""
    return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class LeaveRequestListCreateView(APIView):
    """List the caller's leave requests or create a new Pending leave request."""

    permission_classes = [IsAuthenticated, IsActiveEmployee]

    def get(self, request):
        status_param = request.query_params.get("status")
        if status_param is not None and status_param not in LeaveStatus.values:
            return Response(
                {
                    "status": [
                        f"Invalid status '{status_param}'. "
                        f"Valid choices are: {', '.join(LeaveStatus.values)}."
                    ]
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = request_services.get_my_leave_requests_queryset(
            request.user,
            status_filter=status_param,
        )
        paginator = LeaveRequestPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = LeaveRequestSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        serializer = LeaveRequestCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            leave_request = request_services.create_leave_request(
                employee=request.user,
                **serializer.validated_data,
            )
        except LeaveRuleError as exc:
            return _leave_rule_error_response(exc)

        return Response(
            LeaveRequestSerializer(leave_request).data,
            status=status.HTTP_201_CREATED,
        )


class LeaveRequestDetailView(APIView):
    """Retrieve a single leave request owned by the authenticated employee."""

    permission_classes = [IsAuthenticated, IsActiveEmployee]

    def get(self, request, pk):
        leave_request = (
            request_services.get_my_leave_requests_queryset(
                request.user, include_history=True
            )
            .filter(pk=pk)
            .first()
        )
        if leave_request is None:
            raise NotFound("Leave request not found.")
        return Response(
            LeaveRequestDetailSerializer(leave_request).data,
            status=status.HTTP_200_OK,
        )


class LeaveRequestCancelView(APIView):
    """Cancel caller's Pending or pre-start Approved leave request."""

    permission_classes = [IsAuthenticated, IsActiveEmployee]

    def post(self, request, pk):
        serializer = LeaveRequestCancelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            leave_request = request_services.cancel_leave_request(
                employee=request.user,
                request_id=pk,
                comment=serializer.validated_data.get("comment", ""),
            )
        except LeaveRuleError as exc:
            return _leave_rule_error_response(exc)

        if leave_request is None:
            raise NotFound("Leave request not found.")
        return Response(
            LeaveRequestDetailSerializer(leave_request).data,
            status=status.HTTP_200_OK,
        )


class LeaveRequestPreviewView(APIView):
    """Preview working days, balance impact, approver, and validity without writing."""

    permission_classes = [IsAuthenticated, IsActiveEmployee]

    def post(self, request):
        serializer = LeaveRequestPreviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        preview = request_services.preview_leave_request(
            employee=request.user,
            **serializer.validated_data,
        )
        return Response(
            LeaveRequestPreviewResponseSerializer(preview).data,
            status=status.HTTP_200_OK,
        )


class LeaveBalanceListView(APIView):
    """List the authenticated employee's leave balances for a calendar year."""

    permission_classes = [IsAuthenticated, IsActiveEmployee]

    def get(self, request):
        year_param = request.query_params.get("year")
        if year_param is None:
            year = request_services.get_current_date().year
        else:
            if not year_param.isdigit() or int(year_param) <= 0:
                return Response(
                    {"year": ["Enter a valid positive year."]},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            year = int(year_param)

        balances = request_services.get_employee_balances(request.user, year)
        return Response(
            LeaveBalanceItemSerializer(balances, many=True).data,
            status=status.HTTP_200_OK,
        )


class LeaveTypeListView(APIView):
    """List available leave types for the apply-leave form."""

    permission_classes = [IsAuthenticated, IsActiveEmployee]

    def get(self, request):
        leave_types = LeaveType.objects.all().order_by("name")
        return Response(
            LeaveTypeSerializer(leave_types, many=True).data,
            status=status.HTTP_200_OK,
        )
