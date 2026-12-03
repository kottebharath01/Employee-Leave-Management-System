from rest_framework.permissions import BasePermission

from core.constants import (
    ADMIN_ROLES,
    HR_VIEW_ALL_ROLES,
    OUT_OF_TEAM_APPROVER_ROLES,
)


def can_employee_approve(user):
    """Return True if an active employee has active direct reports or out-of-team approver role."""
    if not user or not user.is_authenticated or not user.is_active:
        return False
    if user.role in OUT_OF_TEAM_APPROVER_ROLES:
        return True
    return user.direct_reports.filter(is_active=True).exists()


def can_employee_view_all(user):
    """Return True if an active employee holds an HR or Admin role."""
    if not user or not user.is_authenticated or not user.is_active:
        return False
    return user.role in HR_VIEW_ALL_ROLES


class IsActiveEmployee(BasePermission):
    """Allow access only to authenticated, active employees."""

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active)


class IsHRStaff(BasePermission):
    """Allow access to active HR staff and Admin roles."""

    def has_permission(self, request, view):
        return can_employee_view_all(request.user)


class IsApprover(BasePermission):
    """Allow access to active employees who can approve leave requests."""

    def has_permission(self, request, view):
        return can_employee_approve(request.user)


class IsOutOfTeamApprover(BasePermission):
    """Allow access only to active HR Director and Admin roles."""

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and user.role in OUT_OF_TEAM_APPROVER_ROLES
        )


class IsAdminRole(BasePermission):
    """Allow access only to active employees with the Admin role."""

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and user.role in ADMIN_ROLES
        )
