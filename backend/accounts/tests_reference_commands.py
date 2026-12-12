from datetime import date
from io import StringIO

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.models import Employee, EmployeeRole
from departments.models import Department
from holidays.models import Holiday
from leaves.models import LeaveBalance, LeaveType

TEST_PASSWORD = "throwaway-ref-command-password"
TEST_JOIN_DATE = date(2026, 1, 15)


class ReferenceAndBalanceCommandTests(TestCase):
    """Tests for seed_reference_data and ensure_leave_balances management commands."""

    def _create_employee(self, department, code, email, is_active=True):
        return Employee.objects.create_user(
            email=email,
            password=TEST_PASSWORD,
            first_name="Test",
            last_name=code,
            employee_code=code,
            role=EmployeeRole.EMPLOYEE,
            department=department,
            join_date=TEST_JOIN_DATE,
            is_active=is_active,
        )

    @override_settings(DEBUG=False, SEED_DEV_PASSWORD="")
    def test_seed_reference_data_creates_reference_rows_without_employees(self):
        out = StringIO()
        call_command("seed_reference_data", stdout=out)

        self.assertEqual(Department.objects.count(), 4)
        self.assertEqual(LeaveType.objects.count(), 4)
        self.assertEqual(Holiday.objects.count(), 3)
        self.assertEqual(Employee.objects.count(), 0)
        self.assertIn(
            "Reference data complete (created: departments=4, leave_types=4, holidays=3).",
            out.getvalue(),
        )

    @override_settings(DEBUG=False, SEED_DEV_PASSWORD="")
    def test_seed_reference_data_is_idempotent(self):
        call_command("seed_reference_data", stdout=StringIO())

        out = StringIO()
        call_command("seed_reference_data", stdout=out)

        self.assertEqual(Department.objects.count(), 4)
        self.assertEqual(LeaveType.objects.count(), 4)
        self.assertEqual(Holiday.objects.count(), 3)
        self.assertIn(
            "Reference data complete (created: departments=0, leave_types=0, holidays=0).",
            out.getvalue(),
        )

    @override_settings(DEBUG=False, SEED_DEV_PASSWORD="")
    def test_seed_reference_data_accepts_explicit_year_for_holidays(self):
        out = StringIO()
        call_command("seed_reference_data", year=2027, stdout=out)

        holiday_dates = set(Holiday.objects.values_list("holiday_date", flat=True))
        self.assertEqual(
            holiday_dates,
            {date(2027, 1, 26), date(2027, 8, 15), date(2027, 10, 2)},
        )
        self.assertIn("holidays=3", out.getvalue())

    @override_settings(DEBUG=False)
    def test_invalid_year_raises_command_error_for_both_commands(self):
        for bad_year in (1999, 2101):
            with self.assertRaises(CommandError):
                call_command("seed_reference_data", year=bad_year)
            with self.assertRaises(CommandError):
                call_command("ensure_leave_balances", year=bad_year)

    @override_settings(DEBUG=False)
    def test_ensure_leave_balances_targets_only_active_employees_and_tracked_types(
        self,
    ):
        call_command("seed_reference_data", stdout=StringIO())
        eng_dept = Department.objects.get(name="Engineering")
        active_emp = self._create_employee(
            eng_dept, "EMP901", "active.ref@example.com", is_active=True
        )
        inactive_emp = self._create_employee(
            eng_dept, "EMP902", "inactive.ref@example.com", is_active=False
        )

        out = StringIO()
        call_command("ensure_leave_balances", stdout=out)

        current_year = timezone.localdate().year
        self.assertEqual(LeaveBalance.objects.filter(employee=inactive_emp).count(), 0)
        self.assertEqual(
            LeaveBalance.objects.filter(leave_type__requires_balance=False).count(), 0
        )
        active_balances = LeaveBalance.objects.filter(
            employee=active_emp, year=current_year
        )
        self.assertEqual(active_balances.count(), 3)
        self.assertIn(
            f"Leave balances ensured for {current_year} (created: 3).", out.getvalue()
        )

    @override_settings(DEBUG=False)
    def test_ensure_leave_balances_is_idempotent_and_preserves_existing_rows(self):
        call_command("seed_reference_data", stdout=StringIO())
        eng_dept = Department.objects.get(name="Engineering")
        emp = self._create_employee(eng_dept, "EMP903", "preserve.ref@example.com")
        paid_type = LeaveType.objects.get(name="Paid")
        LeaveBalance.objects.create(
            employee=emp,
            leave_type=paid_type,
            year=2026,
            total_days=25,
            used_days=4,
        )

        first_out = StringIO()
        call_command("ensure_leave_balances", year=2026, stdout=first_out)
        self.assertIn(
            "Leave balances ensured for 2026 (created: 2).", first_out.getvalue()
        )

        second_out = StringIO()
        call_command("ensure_leave_balances", year=2026, stdout=second_out)
        self.assertIn(
            "Leave balances ensured for 2026 (created: 0).", second_out.getvalue()
        )

        paid_balance = LeaveBalance.objects.get(
            employee=emp, leave_type=paid_type, year=2026
        )
        self.assertEqual(paid_balance.total_days, 25)
        self.assertEqual(paid_balance.used_days, 4)

    @override_settings(DEBUG=False)
    def test_ensure_leave_balances_explicit_year_leaves_2026_untouched(self):
        call_command("seed_reference_data", stdout=StringIO())
        eng_dept = Department.objects.get(name="Engineering")
        emp = self._create_employee(eng_dept, "EMP904", "year2027.ref@example.com")
        call_command("ensure_leave_balances", year=2026, stdout=StringIO())

        paid_2026 = LeaveBalance.objects.get(
            employee=emp, leave_type__name="Paid", year=2026
        )
        paid_2026.used_days = 5
        paid_2026.save(update_fields=["used_days"])

        out = StringIO()
        call_command("ensure_leave_balances", year=2027, stdout=out)

        self.assertIn("Leave balances ensured for 2027 (created: 3).", out.getvalue())
        self.assertEqual(
            LeaveBalance.objects.filter(employee=emp, year=2027).count(), 3
        )
        paid_2026.refresh_from_db()
        self.assertEqual(paid_2026.used_days, 5)
        self.assertEqual(paid_2026.total_days, 20)
