from django.urls import path

from leaves.views import (
    LeaveBalanceListView,
    LeaveRequestCancelView,
    LeaveRequestDetailView,
    LeaveRequestListCreateView,
    LeaveRequestPreviewView,
    LeaveTypeListView,
)

urlpatterns = [
    path(
        "requests/",
        LeaveRequestListCreateView.as_view(),
        name="leave-request-list-create",
    ),
    path(
        "requests/preview/",
        LeaveRequestPreviewView.as_view(),
        name="leave-request-preview",
    ),
    path(
        "requests/<int:pk>/",
        LeaveRequestDetailView.as_view(),
        name="leave-request-detail",
    ),
    path(
        "requests/<int:pk>/cancel/",
        LeaveRequestCancelView.as_view(),
        name="leave-request-cancel",
    ),
    path("balances/", LeaveBalanceListView.as_view(), name="leave-balance-list"),
    path("types/", LeaveTypeListView.as_view(), name="leave-type-list"),
]
