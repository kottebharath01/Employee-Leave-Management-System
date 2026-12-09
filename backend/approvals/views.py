from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from approvals import services
from approvals.serializers import (
    LeaveApprovalCommentSerializer,
    LeaveRejectionSerializer,
)
from core.permissions import IsActiveEmployee, IsApprover
from leaves.serializers import LeaveRequestDetailSerializer, LeaveRequestSerializer
from leaves.services import LeaveRuleError
from leaves.views import LeaveRequestPagination, _leave_rule_error_response


def _handle_decision(request, pk, serializer_cls, service_fn):
    """Validate comment input, run decision service, and return detail payload."""
    serializer = serializer_cls(data=request.data)
    serializer.is_valid(raise_exception=True)
    comment = serializer.validated_data.get("comment", "")

    try:
        leave_request = service_fn(
            approver=request.user,
            request_id=pk,
            comment=comment,
        )
    except LeaveRuleError as exc:
        return _leave_rule_error_response(exc)

    if leave_request is None:
        raise NotFound("Leave request not found.")
    return Response(
        LeaveRequestDetailSerializer(leave_request).data,
        status=status.HTTP_200_OK,
    )


class PendingApprovalsListView(APIView):
    """List oldest-first Pending leave requests the authenticated approver may decide."""

    permission_classes = [IsAuthenticated, IsApprover]

    def get(self, request):
        queryset = services.list_pending_approvals(request.user)
        paginator = LeaveRequestPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = LeaveRequestSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class ApproveLeaveRequestView(APIView):
    """Approve a Pending leave request owned by an eligible applicant."""

    permission_classes = [IsAuthenticated, IsActiveEmployee]

    def post(self, request, pk):
        return _handle_decision(
            request,
            pk,
            LeaveApprovalCommentSerializer,
            services.approve_leave_request,
        )


class RejectLeaveRequestView(APIView):
    """Reject a Pending leave request with a mandatory comment."""

    permission_classes = [IsAuthenticated, IsActiveEmployee]

    def post(self, request, pk):
        return _handle_decision(
            request,
            pk,
            LeaveRejectionSerializer,
            services.reject_leave_request,
        )
