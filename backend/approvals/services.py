"""Transactional approval and rejection workflows and pending queue queries."""

from django.db import transaction
from django.db.models import Q

from accounts.models import Employee
from approvals.models import ApprovalAction, ApprovalHistory
from approvals.permissions import can_approver_decide_request
from core.constants import OUT_OF_TEAM_APPROVER_ROLES
from leaves import request_services
from leaves.models import LeaveBalance, LeaveRequest, LeaveStatus
from leaves.services import LeaveRuleError, validate_leave_request
from notifications.services import notify_leave_decision

ERR_OWN_REQUEST = "You cannot approve or reject your own leave request."


def list_pending_approvals(approver):
    """Return oldest-first Pending leave requests the active approver may decide."""
    if not approver or not approver.is_active:
        return LeaveRequest.objects.none()

    scope_filter = Q(employee__manager=approver)
    if approver.role in OUT_OF_TEAM_APPROVER_ROLES:
        # HR Director and Admin cover requests lacking an active direct manager.
        scope_filter |= Q(employee__manager__isnull=True) | Q(
            employee__manager__is_active=False
        )

    return (
        LeaveRequest.objects.filter(status=LeaveStatus.PENDING)
        .filter(scope_filter)
        .exclude(employee=approver)
        .select_related("employee__manager", "leave_type")
        .order_by("created_at", "id")
    )


def _check_decision_eligibility(approver, leave_request):
    """Enforce self-decision error (400) before approver eligibility check (404)."""
    if leave_request.employee_id == approver.pk:
        raise LeaveRuleError(ERR_OWN_REQUEST)
    return can_approver_decide_request(approver, leave_request)


def _preflight_leave_request(approver, request_id):
    """Pass 1 unlocked read for 404/400 routing only; never used for writes."""
    initial_req = (
        LeaveRequest.objects.select_related("employee__manager")
        .filter(pk=request_id)
        .first()
    )
    if initial_req is None:
        return None
    if not _check_decision_eligibility(approver, initial_req):
        return None
    return initial_req.employee_id


def _lock_decision_rows(applicant_id, request_id, lock_balance=False):
    """Acquire Pass 2 row locks in order: Employee -> LeaveRequest -> LeaveBalance."""
    # Lock order: Employee -> LeaveRequest -> LeaveBalance.
    # Use of=("self",) so nullable manager JOIN is read without locking manager row.
    applicant = (
        Employee.objects.select_related("manager")
        .select_for_update(of=("self",))
        .get(pk=applicant_id)
    )
    leave_request = (
        LeaveRequest.objects.select_related("leave_type")
        .select_for_update(of=("self",))
        .get(pk=request_id)
    )
    leave_request.employee = applicant

    balance = None
    if lock_balance and leave_request.leave_type.requires_balance:
        balance = (
            LeaveBalance.objects.select_for_update()
            .filter(
                employee=applicant,
                leave_type=leave_request.leave_type,
                year=leave_request.start_date.year,
            )
            .first()
        )
    return applicant, leave_request, balance


def _require_pending_status(leave_request, action_verb):
    """Raise LeaveRuleError unless the locked leave_request is Pending."""
    if leave_request.status != LeaveStatus.PENDING:
        raise LeaveRuleError(
            f"Cannot {action_verb} a leave request with status '{leave_request.status}'."
        )


def _record_decision_history(leave_request, approver, action, comment):
    """Append an immutable ApprovalHistory row using objects.create() only."""
    # ApprovalHistory is append-only; never use update(), bulk_create(), or bulk_update().
    ApprovalHistory.objects.create(
        leave_request=leave_request,
        approver=approver,
        action=action,
        comment=comment,
    )


def _detail_request(request_id):
    """Reload leave request with relations and history for detail response."""
    return (
        LeaveRequest.objects.select_related("employee", "leave_type")
        .prefetch_related("approval_history__approver")
        .get(pk=request_id)
    )


def approve_leave_request(approver, request_id, comment="", today=None):
    """Approve a Pending leave request under locks, update used_days, and log history."""
    applicant_id = _preflight_leave_request(approver, request_id)
    if applicant_id is None:
        return None

    reference_today = request_services.get_current_date() if today is None else today

    with transaction.atomic():
        applicant, leave_request, balance = _lock_decision_rows(
            applicant_id, request_id, lock_balance=True
        )
        if not _check_decision_eligibility(approver, leave_request):
            return None
        _require_pending_status(leave_request, "approve")

        # Validate rules and balances only after all 3 row locks are held.
        total_days = validate_leave_request(
            employee=applicant,
            leave_type=leave_request.leave_type,
            start_date=leave_request.start_date,
            end_date=leave_request.end_date,
            today=reference_today,
            exclude_request_id=leave_request.pk,
            allow_past_start=True,
        )
        if leave_request.leave_type.requires_balance:
            balance.used_days += total_days
            balance.save(update_fields=["used_days"])

        leave_request.total_days = total_days
        leave_request.status = LeaveStatus.APPROVED
        leave_request.save(update_fields=["total_days", "status", "updated_at"])
        _record_decision_history(
            leave_request, approver, ApprovalAction.APPROVED, comment
        )
        notify_leave_decision(leave_request, approver, approved=True)

    return _detail_request(leave_request.pk)


def reject_leave_request(approver, request_id, comment):
    """Reject a Pending leave request under locks without changing leave balance."""
    applicant_id = _preflight_leave_request(approver, request_id)
    if applicant_id is None:
        return None

    with transaction.atomic():
        _, leave_request, _ = _lock_decision_rows(
            applicant_id, request_id, lock_balance=False
        )
        if not _check_decision_eligibility(approver, leave_request):
            return None
        _require_pending_status(leave_request, "reject")

        leave_request.status = LeaveStatus.REJECTED
        leave_request.save(update_fields=["status", "updated_at"])
        _record_decision_history(
            leave_request, approver, ApprovalAction.REJECTED, comment
        )
        notify_leave_decision(leave_request, approver, approved=False)

    return _detail_request(leave_request.pk)
