from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q


class LeaveStatus(models.TextChoices):
    PENDING = "Pending", "Pending"
    APPROVED = "Approved", "Approved"
    REJECTED = "Rejected", "Rejected"
    CANCELLED = "Cancelled", "Cancelled"


class LeaveType(models.Model):
    """Leave category with annual default allocation and balance requirement."""

    name = models.CharField(max_length=50, unique=True)
    default_days_per_year = models.PositiveIntegerField()
    requires_balance = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class LeaveBalance(models.Model):
    """Annual leave entitlement and usage balance per employee and leave type."""

    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="leave_balances",
    )
    leave_type = models.ForeignKey(
        LeaveType,
        on_delete=models.PROTECT,
        related_name="leave_balances",
    )
    year = models.PositiveIntegerField()
    total_days = models.PositiveIntegerField()
    used_days = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-year", "leave_type__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["employee", "leave_type", "year"],
                name="uniq_employee_leavetype_year",
            ),
            models.CheckConstraint(
                condition=Q(used_days__lte=F("total_days")),
                name="chk_leave_balance_used_lte_total",
            ),
        ]

    def clean(self):
        super().clean()
        if self.leave_type_id and not self.leave_type.requires_balance:
            raise ValidationError(
                {
                    "leave_type": (
                        "Leave balance cannot exist for a leave type with "
                        "requires_balance=False."
                    )
                }
            )

    def __str__(self):
        return f"{self.employee} - {self.leave_type} ({self.year})"


class LeaveRequest(models.Model):
    """Employee leave application spanning a date range in a single year."""

    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="leave_requests",
    )
    leave_type = models.ForeignKey(
        LeaveType,
        on_delete=models.PROTECT,
        related_name="leave_requests",
    )
    start_date = models.DateField()
    end_date = models.DateField()
    total_days = models.PositiveIntegerField()
    reason = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=LeaveStatus.choices,
        default=LeaveStatus.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gte=F("start_date")),
                name="chk_leave_request_end_gte_start",
            ),
        ]
        indexes = [
            models.Index(fields=["status"], name="idx_leave_req_status"),
            models.Index(fields=["start_date"], name="idx_leave_req_start_date"),
        ]

    def __str__(self):
        return (
            f"{self.employee} - {self.leave_type} "
            f"({self.start_date} to {self.end_date}) [{self.status}]"
        )
