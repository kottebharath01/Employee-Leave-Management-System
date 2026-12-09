from core.permissions import is_approver_for_applicant


def can_approver_decide_request(approver, leave_request):
    """Return True if approver may approve or reject leave_request per Phase 4/5 rules."""
    if leave_request is None:
        return False
    return is_approver_for_applicant(approver, leave_request.employee)
