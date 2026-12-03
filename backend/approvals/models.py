from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class ApprovalAction(models.TextChoices):
    APPROVED = "Approved", "Approved"
    REJECTED = "Rejected", "Rejected"
    CANCELLED = "Cancelled", "Cancelled"


class ApprovalHistory(models.Model):
    """Immutable audit log of leave approval, rejection, and cancellation."""

    leave_request = models.ForeignKey(
        "leaves.LeaveRequest",
        on_delete=models.PROTECT,
        related_name="approval_history",
    )
    approver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="approval_actions",
    )
    action = models.CharField(max_length=20, choices=ApprovalAction.choices)
    comment = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Approval histories"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError(
                "ApprovalHistory records are immutable and cannot be modified."
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("ApprovalHistory records cannot be deleted.")

    def __str__(self):
        return f"{self.leave_request_id} - {self.action} by {self.approver}"
