from datetime import timedelta

from django.db.models import Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from holidays.models import Holiday
from leaves.models import LeaveBalance, LeaveRequest, LeaveStatus

ERR_START_AFTER_END = "Start date cannot be after end date."


class LeaveRuleError(Exception):
    """Domain validation error for leave date, overlap, and balance rules."""


def validate_leave_dates(start_date, end_date, today=None, allow_past_start=False):
    """Validate leave start/end ordering, past-date rule, and single-year rule."""
    if start_date > end_date:
        raise LeaveRuleError(ERR_START_AFTER_END)

    if not allow_past_start:
        reference_today = timezone.localdate() if today is None else today
        if start_date < reference_today:
            raise LeaveRuleError("Start date cannot be in the past.")

    if start_date.year != end_date.year:
        raise LeaveRuleError("Leave request must be within a single calendar year.")


def count_working_days(start_date, end_date):
    """Count Mon-Fri working days in [start_date, end_date], skipping Holiday rows."""
    if start_date > end_date:
        raise LeaveRuleError(ERR_START_AFTER_END)

    holiday_dates = set(
        Holiday.objects.filter(holiday_date__range=(start_date, end_date)).values_list(
            "holiday_date", flat=True
        )
    )

    working_days = 0
    current = start_date
    while current <= end_date:
        if current.weekday() < 5 and current not in holiday_dates:
            working_days += 1
        current += timedelta(days=1)
    return working_days


def check_no_overlap(employee, start_date, end_date, exclude_request_id=None):
    """Raise LeaveRuleError if employee has an overlapping Pending/Approved leave."""
    overlapping = LeaveRequest.objects.filter(
        employee=employee,
        status__in=(LeaveStatus.PENDING, LeaveStatus.APPROVED),
        start_date__lte=end_date,
        end_date__gte=start_date,
    )
    if exclude_request_id is not None:
        overlapping = overlapping.exclude(pk=exclude_request_id)

    if overlapping.exists():
        raise LeaveRuleError(
            "You already have a pending or approved leave overlapping these dates."
        )


def get_available_balance(employee, leave_type, year, exclude_request_id=None):
    """Return available days (total - used - other pending) or None if un-tracked."""
    if not leave_type.requires_balance:
        return None

    balance = LeaveBalance.objects.filter(
        employee=employee,
        leave_type=leave_type,
        year=year,
    ).first()
    if balance is None:
        raise LeaveRuleError(f"No {leave_type.name} leave balance found for {year}.")

    pending_qs = LeaveRequest.objects.filter(
        employee=employee,
        leave_type=leave_type,
        start_date__year=year,
        status=LeaveStatus.PENDING,
    )
    if exclude_request_id is not None:
        pending_qs = pending_qs.exclude(pk=exclude_request_id)

    pending_days = pending_qs.aggregate(total=Coalesce(Sum("total_days"), 0))["total"]
    return balance.total_days - balance.used_days - pending_days


def check_sufficient_balance(
    employee, leave_type, year, requested_days, exclude_request_id=None
):
    """Ensure available balance covers requested_days unless requires_balance is False."""
    if not leave_type.requires_balance:
        return None

    available = get_available_balance(
        employee=employee,
        leave_type=leave_type,
        year=year,
        exclude_request_id=exclude_request_id,
    )
    if available < requested_days:
        raise LeaveRuleError(
            f"Insufficient {leave_type.name} leave balance: "
            f"{available} day(s) available, {requested_days} day(s) requested."
        )
    return available


def validate_leave_request(
    employee,
    leave_type,
    start_date,
    end_date,
    today=None,
    exclude_request_id=None,
    allow_past_start=False,
):
    """Run all leave rules in order and return the calculated working-day count."""
    if employee is None or not employee.is_active:
        raise LeaveRuleError("Inactive employees cannot apply for leave.")
    if leave_type is None:
        raise LeaveRuleError("Leave type is required.")

    validate_leave_dates(
        start_date,
        end_date,
        today=today,
        allow_past_start=allow_past_start,
    )

    working_days = count_working_days(start_date, end_date)
    if working_days == 0:
        raise LeaveRuleError("Selected date range contains no working days.")

    check_no_overlap(
        employee,
        start_date,
        end_date,
        exclude_request_id=exclude_request_id,
    )
    check_sufficient_balance(
        employee,
        leave_type,
        start_date.year,
        working_days,
        exclude_request_id=exclude_request_id,
    )
    return working_days
