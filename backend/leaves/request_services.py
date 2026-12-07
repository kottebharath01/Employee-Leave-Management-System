"""Transactional workflows and preview queries for employee leave requests.

Lock acquisition order across write workflows (Phase 5 must follow the same
order and lock the Employee row):
    Employee -> LeaveRequest -> LeaveBalance
- create_leave_request locks Employee, then LeaveBalance (if tracked), then
  inserts LeaveRequest.
- cancel_leave_request locks LeaveRequest (using select_for_update(of=("self",))
  with select_related, never locking Employee), then LeaveBalance (if Approved
  and tracked).
"""

from django.db import transaction
from django.db.models import Case, IntegerField, Sum, When
from django.db.models.functions import Coalesce
from django.utils import timezone

from accounts.models import Employee, EmployeeRole
from approvals.models import ApprovalAction, ApprovalHistory
from core.constants import OUT_OF_TEAM_APPROVER_ROLES
from leaves.models import LeaveBalance, LeaveRequest, LeaveStatus
from leaves.services import (
    LeaveRuleError,
    count_working_days,
    get_available_balance,
    validate_leave_request,
)


def get_current_date():
    """Return today's local date in the configured project time zone."""
    return timezone.localdate()


def format_employee_name(employee):
    """Return 'First Last' display name for an employee instance."""
    return f"{employee.first_name} {employee.last_name}"


def _lock_balance(employee, leave_type, year):
    """Acquire FOR UPDATE lock on the tracked LeaveBalance row for a year."""
    if not leave_type.requires_balance:
        return None
    return (
        LeaveBalance.objects.select_for_update()
        .filter(employee=employee, leave_type=leave_type, year=year)
        .first()
    )


def get_preview_approver(employee):
    """Return expected approver full name (active manager or HR Director/Admin) or None."""
    if employee.manager_id is not None:
        manager = (
            Employee.objects.filter(pk=employee.manager_id, is_active=True)
            .only("first_name", "last_name")
            .first()
        )
        if manager is not None:
            return format_employee_name(manager)

    fallback = (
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
        .only("first_name", "last_name")
        .order_by("role_priority", "id")
        .first()
    )
    if fallback is None:
        return None
    return format_employee_name(fallback)


def get_my_leave_requests_queryset(employee, status_filter=None, include_history=False):
    """Return caller's leave requests ordered newest first with relations loaded."""
    queryset = (
        LeaveRequest.objects.filter(employee=employee)
        .select_related("employee", "leave_type")
        .order_by("-created_at", "-id")
    )
    if include_history:
        queryset = queryset.prefetch_related("approval_history__approver")
    if status_filter:
        queryset = queryset.filter(status=status_filter)
    return queryset


def preview_leave_request(employee, leave_type, start_date, end_date, today=None):
    """Validate and preview working days, balance impact, and approver without writing."""
    reference_today = get_current_date() if today is None else today
    working_days = (
        count_working_days(start_date, end_date) if start_date <= end_date else 0
    )

    balance_now = None
    if leave_type.requires_balance:
        try:
            balance_now = get_available_balance(employee, leave_type, start_date.year)
        except LeaveRuleError:
            balance_now = None

    approver_name = get_preview_approver(employee)

    try:
        validated_days = validate_leave_request(
            employee=employee,
            leave_type=leave_type,
            start_date=start_date,
            end_date=end_date,
            today=reference_today,
        )
    except LeaveRuleError as exc:
        return {
            "working_days": working_days,
            "balance_now": balance_now,
            "balance_after": None,
            "approver": approver_name,
            "valid": False,
            "message": str(exc),
        }

    balance_after = (
        None if not leave_type.requires_balance else balance_now - validated_days
    )
    return {
        "working_days": validated_days,
        "balance_now": balance_now,
        "balance_after": balance_after,
        "approver": approver_name,
        "valid": True,
        "message": None,
    }


def create_leave_request(
    employee, leave_type, start_date, end_date, reason, today=None
):
    """Validate and create a Pending leave request under Employee -> LeaveBalance locks."""
    reference_today = get_current_date() if today is None else today

    with transaction.atomic():
        # Lock order: Employee -> LeaveBalance -> LeaveRequest INSERT.
        locked_employee = Employee.objects.select_for_update().get(pk=employee.pk)
        _lock_balance(locked_employee, leave_type, start_date.year)

        total_days = validate_leave_request(
            employee=locked_employee,
            leave_type=leave_type,
            start_date=start_date,
            end_date=end_date,
            today=reference_today,
        )
        leave_request = LeaveRequest.objects.create(
            employee=locked_employee,
            leave_type=leave_type,
            start_date=start_date,
            end_date=end_date,
            total_days=total_days,
            reason=reason,
            status=LeaveStatus.PENDING,
        )
        # TODO(Phase 6): notify assigned approver about the new Pending leave request.

    return get_my_leave_requests_queryset(employee).get(pk=leave_request.pk)


def cancel_leave_request(employee, request_id, comment="", today=None):
    """Cancel caller's Pending or pre-start Approved request and log ApprovalHistory."""
    reference_today = get_current_date() if today is None else today

    with transaction.atomic():
        # Lock order: LeaveRequest (self only) -> LeaveBalance. No Employee lock.
        leave_request = (
            LeaveRequest.objects.select_related("employee", "leave_type")
            .select_for_update(of=("self",))
            .filter(pk=request_id, employee=employee)
            .first()
        )
        if leave_request is None:
            return None

        if leave_request.status == LeaveStatus.PENDING:
            pass
        elif leave_request.status == LeaveStatus.APPROVED:
            if reference_today >= leave_request.start_date:
                raise LeaveRuleError(
                    "Approved leave requests can only be cancelled before the start date."
                )
            if leave_request.leave_type.requires_balance:
                balance = _lock_balance(
                    leave_request.employee,
                    leave_request.leave_type,
                    leave_request.start_date.year,
                )
                if balance is None:
                    raise LeaveRuleError(
                        f"Cannot restore balance: no {leave_request.leave_type.name} "
                        f"leave balance found for {leave_request.start_date.year}."
                    )
                if balance.used_days < leave_request.total_days:
                    raise LeaveRuleError(
                        "Cannot restore balance: used days would become negative."
                    )
                balance.used_days -= leave_request.total_days
                balance.save(update_fields=["used_days"])
        else:
            raise LeaveRuleError(
                f"Cannot cancel a leave request with status '{leave_request.status}'."
            )

        leave_request.status = LeaveStatus.CANCELLED
        leave_request.save(update_fields=["status", "updated_at"])
        # ApprovalHistory is append-only; never use update(), bulk_create(), or bulk_update().
        ApprovalHistory.objects.create(
            leave_request=leave_request,
            approver=employee,
            action=ApprovalAction.CANCELLED,
            comment=comment,
        )
        # TODO(Phase 6): notify assigned approver that the leave request was cancelled.

    return get_my_leave_requests_queryset(employee, include_history=True).get(
        pk=leave_request.pk
    )


def get_employee_balances(employee, year):
    """Return employee's annual leave balances with pending and available day counts."""
    balances = list(
        LeaveBalance.objects.filter(employee=employee, year=year)
        .select_related("leave_type")
        .order_by("leave_type__name")
    )
    pending_by_type = dict(
        LeaveRequest.objects.filter(
            employee=employee,
            start_date__year=year,
            status=LeaveStatus.PENDING,
        )
        .values("leave_type_id")
        .annotate(total=Coalesce(Sum("total_days"), 0))
        .values_list("leave_type_id", "total")
    )

    results = []
    for balance in balances:
        pending = pending_by_type.get(balance.leave_type_id, 0)
        results.append(
            {
                "leave_type": {
                    "id": balance.leave_type_id,
                    "name": balance.leave_type.name,
                },
                "year": balance.year,
                "total": balance.total_days,
                "used": balance.used_days,
                "pending": pending,
                "available": balance.total_days - balance.used_days - pending,
            }
        )
    return results
