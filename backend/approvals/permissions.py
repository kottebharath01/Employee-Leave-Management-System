from core.constants import OUT_OF_TEAM_APPROVER_ROLES


def can_approver_decide_request(approver, leave_request):
    """Return True if approver may approve or reject leave_request per Phase 4/5 rules."""
    if not approver or not approver.is_active or leave_request is None:
        return False
    if leave_request.employee_id == approver.pk:
        return False

    manager = leave_request.employee.manager
    if manager is not None and manager.is_active:
        # Active direct manager is the exclusive approver for their direct report.
        return manager.pk == approver.pk

    return approver.role in OUT_OF_TEAM_APPROVER_ROLES
