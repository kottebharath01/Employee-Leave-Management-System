from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase

from departments.models import Department
from leaves.models import LeaveRequest, LeaveType
from notifications.models import Notification

Employee = get_user_model()


class NotificationModelTests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name="Finance")
        self.recipient = Employee.objects.create_user(
            email="notif.user@example.com",
            password="test-password-123",
            first_name="Notif",
            last_name="User",
            employee_code="EMP501",
            department=self.dept,
            join_date=date(2026, 1, 5),
        )
        self.leave_type = LeaveType.objects.create(
            name="Casual", default_days_per_year=8, requires_balance=True
        )

    def test_deleting_recipient_cascades_notifications(self):
        Notification.objects.create(
            recipient=self.recipient,
            message="Test notification",
        )
        self.assertEqual(Notification.objects.count(), 1)
        self.recipient.delete()
        self.assertEqual(Notification.objects.count(), 0)

    def test_deleting_leave_request_cascades_notifications(self):
        req = LeaveRequest.objects.create(
            employee=self.recipient,
            leave_type=self.leave_type,
            start_date=date(2026, 8, 3),
            end_date=date(2026, 8, 4),
            total_days=2,
            reason="Personal",
        )
        Notification.objects.create(
            recipient=self.recipient,
            leave_request=req,
            message="Request submitted",
        )
        req.delete()
        self.assertEqual(Notification.objects.count(), 0)
