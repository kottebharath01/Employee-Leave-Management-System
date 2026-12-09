from django.urls import path

from approvals.views import (
    ApproveLeaveRequestView,
    PendingApprovalsListView,
    RejectLeaveRequestView,
)

urlpatterns = [
    path("pending/", PendingApprovalsListView.as_view(), name="approval-pending-list"),
    path(
        "<int:pk>/approve/",
        ApproveLeaveRequestView.as_view(),
        name="approval-approve",
    ),
    path(
        "<int:pk>/reject/",
        RejectLeaveRequestView.as_view(),
        name="approval-reject",
    ),
]
