from datetime import date

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models.deletion import ProtectedError
from django.test import RequestFactory, TestCase

from approvals.models import ApprovalAction, ApprovalHistory
from departments.models import Department
from leaves.models import LeaveRequest, LeaveType

Employee = get_user_model()


class ApprovalHistoryModelTests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name="Engineering")
        self.approver = Employee.objects.create_user(
            email="mgr.app@example.com",
            password="test-password-123",
            first_name="Manager",
            last_name="One",
            employee_code="EMP401",
            department=self.dept,
            join_date=date(2026, 1, 5),
        )
        self.employee = Employee.objects.create_user(
            email="emp.app@example.com",
            password="test-password-123",
            first_name="Worker",
            last_name="One",
            employee_code="EMP402",
            department=self.dept,
            manager=self.approver,
            join_date=date(2026, 1, 5),
        )
        self.leave_type = LeaveType.objects.create(
            name="Paid", default_days_per_year=20, requires_balance=True
        )
        self.leave_request = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.leave_type,
            start_date=date(2026, 7, 1),
            end_date=date(2026, 7, 2),
            total_days=2,
            reason="Family trip",
        )
        self.history = ApprovalHistory.objects.create(
            leave_request=self.leave_request,
            approver=self.approver,
            action=ApprovalAction.APPROVED,
            comment="Enjoy",
        )

    def test_updating_existing_approval_history_raises(self):
        self.history.comment = "Tampered"
        with self.assertRaises(ValidationError):
            self.history.save()

    def test_deleting_approval_history_raises(self):
        with self.assertRaises(ValidationError):
            self.history.delete()

    def test_leave_request_and_approver_protected_by_approval_history(self):
        with self.assertRaises(ProtectedError):
            self.leave_request.delete()
        with self.assertRaises(ProtectedError):
            self.approver.delete()

    def test_approval_history_admin_is_strictly_read_only(self):
        history_admin = admin.site._registry[ApprovalHistory]
        request = RequestFactory().get("/admin/approvals/approvalhistory/")
        request.user = self.approver
        self.assertFalse(history_admin.has_add_permission(request))
        self.assertFalse(history_admin.has_change_permission(request, self.history))
        self.assertFalse(history_admin.has_delete_permission(request, self.history))
        self.assertIsNone(history_admin.actions)
