from django.db.models import Case, IntegerField, When
from rest_framework.permissions import BasePermission

from accounts.models import Employee, EmployeeRole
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


def format_employee_name(employee):
    """Return 'First Last' display name for an employee instance."""
    return f"{employee.first_name} {employee.last_name}"


def is_approver_for_applicant(approver, applicant):
    """Return True if approver may decide a leave request belonging to applicant."""
    if not approver or not approver.is_active or applicant is None:
        return False
    if applicant.pk == approver.pk:
        return False

    manager = applicant.manager
    if manager is not None and manager.is_active:
        # Active direct manager is the exclusive approver for their direct report.
        return manager.pk == approver.pk

    return approver.role in OUT_OF_TEAM_APPROVER_ROLES


def resolve_designated_approver(employee):
    """Return active direct manager or single active HR Director/Admin fallback (no locks)."""
    if employee is None:
        return None
    if employee.manager_id is not None:
        manager = (
            Employee.objects.filter(pk=employee.manager_id, is_active=True)
            .only("id", "first_name", "last_name", "role", "is_active")
            .first()
        )
        if manager is not None:
            return manager

    # Match Phase 4 preview priority: HR Director first, then Admin, excluding self.
    return (
        Employee.objects.filter(
            is_active=True,
            role__in=OUT_OF_TEAM_APPROVER_ROLES,
        )
        .exclude(pk=employee.pk)
        .annotate(
            role_priority=Case(
                When(role=EmployeeRole.HR_DIRECTOR, then=0),
                default=1,
                output_field=IntegerField(),
            )
        )
        .only("id", "first_name", "last_name", "role", "is_active")
        .order_by("role_priority", "id")
        .first()
    )
