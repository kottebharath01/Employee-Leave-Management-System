from datetime import date

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models.deletion import ProtectedError
from django.test import TestCase

from departments.models import Department
from leaves.models import LeaveBalance, LeaveRequest, LeaveStatus, LeaveType

Employee = get_user_model()


class LeaveModelTests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name="Engineering")
        self.employee = Employee.objects.create_user(
            email="emp.leave@example.com",
            password="test-password-123",
            first_name="Leave",
            last_name="Tester",
            employee_code="EMP301",
            department=self.dept,
            join_date=date(2026, 1, 5),
        )
        self.paid = LeaveType.objects.create(
            name="Paid", default_days_per_year=20, requires_balance=True
        )
        self.unpaid = LeaveType.objects.create(
            name="Unpaid", default_days_per_year=0, requires_balance=False
        )

    def test_duplicate_leave_type_name_raises_integrity_error(self):
        with self.assertRaises(IntegrityError):
            LeaveType.objects.create(
                name="Paid", default_days_per_year=15, requires_balance=True
            )

    def test_leave_balance_unique_constraint(self):
        LeaveBalance.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            year=2026,
            total_days=20,
            used_days=2,
        )
        with self.assertRaises(IntegrityError):
            LeaveBalance.objects.create(
                employee=self.employee,
                leave_type=self.paid,
                year=2026,
                total_days=20,
                used_days=0,
            )

    def test_leave_balance_used_gt_total_raises_integrity_error(self):
        with self.assertRaises(IntegrityError):
            LeaveBalance.objects.create(
                employee=self.employee,
                leave_type=self.paid,
                year=2026,
                total_days=10,
                used_days=11,
            )

    def test_leave_balance_negative_used_days_raises_integrity_error(self):
        with self.assertRaises(IntegrityError):
            LeaveBalance.objects.create(
                employee=self.employee,
                leave_type=self.paid,
                year=2027,
                total_days=10,
                used_days=-1,
            )

    def test_leave_balance_full_clean_requires_balance_validation(self):
        valid_bal = LeaveBalance(
            employee=self.employee,
            leave_type=self.paid,
            year=2026,
            total_days=20,
            used_days=0,
        )
        valid_bal.full_clean()

        invalid_bal = LeaveBalance(
            employee=self.employee,
            leave_type=self.unpaid,
            year=2026,
            total_days=0,
            used_days=0,
        )
        with self.assertRaises(ValidationError):
            invalid_bal.full_clean()

    def test_leave_request_end_date_before_start_date_raises_integrity_error(self):
        with self.assertRaises(IntegrityError):
            LeaveRequest.objects.create(
                employee=self.employee,
                leave_type=self.paid,
                start_date=date(2026, 6, 10),
                end_date=date(2026, 6, 8),
                total_days=2,
                reason="Invalid range",
                status=LeaveStatus.PENDING,
            )

    def test_delete_rules_protect_leave_type_and_employee_with_requests(self):
        LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=date(2026, 6, 10),
            end_date=date(2026, 6, 12),
            total_days=3,
            reason="Vacation",
        )
        with self.assertRaises(ProtectedError):
            self.paid.delete()
        with self.assertRaises(ProtectedError):
            self.employee.delete()
