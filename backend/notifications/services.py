"""In-app notification creation helpers and owner-scoped query/update services."""

from core.permissions import format_employee_name, resolve_designated_approver
from notifications.models import Notification

MSG_LEAVE_SUBMITTED = (
    "{applicant} submitted a {leave_type} leave request for {start_date} to {end_date}."
)
MSG_LEAVE_APPROVED = (
    "Your {leave_type} leave request for {start_date} to {end_date} was approved."
)
MSG_LEAVE_REJECTED = (
    "Your {leave_type} leave request for {start_date} to {end_date} was rejected."
)
MSG_LEAVE_CANCELLED = "{applicant} cancelled their {leave_type} leave request for {start_date} to {end_date}."

VALID_IS_READ_VALUES = {"true": True, "false": False}


def _format_notification_date(value):
    """Format a date consistently as 'DD Mon YYYY' (e.g. '07 Dec 2026')."""
    return value.strftime("%d %b %Y")


def _format_leave_message(template, leave_request):
    """Populate a message constant using preloaded leave_request relations."""
    return template.format(
        applicant=format_employee_name(leave_request.employee),
        leave_type=leave_request.leave_type.name,
        start_date=_format_notification_date(leave_request.start_date),
        end_date=_format_notification_date(leave_request.end_date),
    )


def create_leave_notification(recipient, leave_request, template, actor=None):
    """Create a notification inside transaction.atomic, skipping self or inactive."""
    if recipient is None or not recipient.is_active:
        return None
    if actor is not None and recipient.pk == actor.pk:
        return None

    # Insert only; avoid select_for_update calls in notification code.
    return Notification.objects.create(
        recipient=recipient,
        leave_request=leave_request,
        message=_format_leave_message(template, leave_request),
    )


def notify_leave_submitted(leave_request):
    """Notify the designated active approver about a newly submitted leave request."""
    recipient = resolve_designated_approver(leave_request.employee)
    return create_leave_notification(
        recipient=recipient,
        leave_request=leave_request,
        template=MSG_LEAVE_SUBMITTED,
        actor=leave_request.employee,
    )


def notify_leave_cancelled(leave_request):
    """Notify the designated active approver that a leave request was cancelled."""
    recipient = resolve_designated_approver(leave_request.employee)
    return create_leave_notification(
        recipient=recipient,
        leave_request=leave_request,
        template=MSG_LEAVE_CANCELLED,
        actor=leave_request.employee,
    )


def notify_leave_decision(leave_request, approver, approved):
    """Notify the applicant that their leave request was approved or rejected."""
    template = MSG_LEAVE_APPROVED if approved else MSG_LEAVE_REJECTED
    return create_leave_notification(
        recipient=leave_request.employee,
        leave_request=leave_request,
        template=template,
        actor=approver,
    )


def list_my_notifications(employee, is_read=None):
    """Return caller's notifications newest first with optional is_read filter."""
    queryset = (
        Notification.objects.filter(recipient=employee)
        .select_related("leave_request")
        .order_by("-created_at", "-id")
    )
    if is_read is not None:
        queryset = queryset.filter(is_read=is_read)
    return queryset


def get_unread_count(employee):
    """Return total unread notification count for employee."""
    return Notification.objects.filter(recipient=employee, is_read=False).count()


def mark_notification_read(employee, notification_id):
    """Mark one owned notification read idempotently; return None if unowned/missing."""
    notification = Notification.objects.filter(
        pk=notification_id, recipient=employee
    ).first()
    if notification is None:
        return None
    if not notification.is_read:
        notification.is_read = True
        notification.save(update_fields=["is_read"])
    return notification


def mark_all_notifications_read(employee):
    """Mark all unread notifications for employee read and return updated count."""
    return Notification.objects.filter(recipient=employee, is_read=False).update(
        is_read=True
    )
