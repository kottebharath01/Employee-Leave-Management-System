from django.conf import settings
from django.db import models


class Notification(models.Model):
    """In-app notification for leave submission, decision, or cancellation."""

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    leave_request = models.ForeignKey(
        "leaves.LeaveRequest",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["recipient", "is_read"],
                name="idx_notif_recipient_read",
            ),
        ]

    def __str__(self):
        return f"Notification to {self.recipient} (read={self.is_read})"
