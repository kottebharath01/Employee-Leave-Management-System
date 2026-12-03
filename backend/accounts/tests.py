from datetime import date

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError
from django.test import RequestFactory, TestCase, override_settings
from django.utils import timezone

from accounts.forms import EmployeeCreationForm
from accounts.models import EmployeeRole
from departments.models import Department
from holidays.models import Holiday
from leaves.models import LeaveBalance, LeaveType

Employee = get_user_model()


class EmployeeModelTests(TestCase):
    def setUp(self):
        self.department = Department.objects.create(name="Engineering")

    def test_employee_uses_email_as_username_field_without_username_column(self):
        self.assertEqual(Employee.USERNAME_FIELD, "email")
        self.assertEqual(
            Employee.REQUIRED_FIELDS, ["first_name", "last_name", "employee_code"]
        )
        field_names = {f.name for f in Employee._meta.get_fields()}
        self.assertNotIn("username", field_names)

    def test_save_lowercases_email(self):
        emp = Employee.objects.create_user(
            email="Alice.Smith@Example.COM",
            password="test-password-123",
            first_name="Alice",
            last_name="Smith",
            employee_code="EMP101",
            department=self.department,
            join_date=date(2026, 2, 1),
        )
        self.assertEqual(emp.email, "alice.smith@example.com")

    def test_unique_email_constraint(self):
        Employee.objects.create_user(
            email="dup@example.com",
            password="test-password-123",
            first_name="First",
            last_name="User",
            employee_code="EMP102",
            department=self.department,
            join_date=date(2026, 2, 1),
        )
        with self.assertRaises(IntegrityError):
            Employee.objects.create_user(
                email="dup@example.com",
                password="test-password-123",
                first_name="Second",
                last_name="User",
                employee_code="EMP103",
                department=self.department,
                join_date=date(2026, 2, 1),
            )

    def test_unique_employee_code_constraint(self):
        Employee.objects.create_user(
            email="first.code@example.com",
            password="test-password-123",
            first_name="First",
            last_name="User",
            employee_code="EMP102",
            department=self.department,
            join_date=date(2026, 2, 1),
        )
        with self.assertRaises(IntegrityError):
            Employee.objects.create_user(
                email="other@example.com",
                password="test-password-123",
                first_name="Third",
                last_name="User",
                employee_code="EMP102",
                department=self.department,
                join_date=date(2026, 2, 1),
            )

    def test_manager_cannot_be_self_check_constraint(self):
        emp = Employee.objects.create_user(
            email="self@example.com",
            password="test-password-123",
            first_name="Self",
            last_name="Ref",
            employee_code="EMP104",
            department=self.department,
            join_date=date(2026, 2, 1),
        )
        emp.manager = emp
        with self.assertRaises(IntegrityError):
            emp.save()

    def test_deleting_manager_sets_report_manager_to_null(self):
        manager = Employee.objects.create_user(
            email="mgr@example.com",
            password="test-password-123",
            first_name="Mgr",
            last_name="One",
            employee_code="EMP105",
            role=EmployeeRole.MANAGER,
            department=self.department,
            join_date=date(2026, 2, 1),
        )
        report = Employee.objects.create_user(
            email="rep@example.com",
            password="test-password-123",
            first_name="Rep",
            last_name="One",
            employee_code="EMP106",
            department=self.department,
            manager=manager,
            join_date=date(2026, 2, 1),
        )
        manager.delete()
        report.refresh_from_db()
        self.assertIsNone(report.manager)

    def test_create_superuser_defaults(self):
        superuser = Employee.objects.create_superuser(
            email="super@example.com",
            password="super-secret-password-123",
            first_name="Super",
            last_name="User",
            employee_code="EMP999",
        )
        self.assertEqual(superuser.role, EmployeeRole.ADMIN)
        self.assertTrue(superuser.is_staff)
        self.assertTrue(superuser.is_superuser)
        self.assertEqual(superuser.department.name, "Operations")
        self.assertEqual(superuser.join_date, timezone.localdate())


class EmployeeAdminAndFormTests(TestCase):
    def setUp(self):
        self.department = Department.objects.create(name="HR")
        self.factory = RequestFactory()

    def test_admin_creation_form_hashes_password(self):
        raw_pw = "UniqueAdminPass!2026"
        form = EmployeeCreationForm(
            data={
                "email": "new.emp@example.com",
                "first_name": "New",
                "last_name": "Employee",
                "employee_code": "EMP200",
                "role": EmployeeRole.EMPLOYEE,
                "department": self.department.pk,
                "join_date": "2026-03-01",
                "is_active": True,
                "is_staff": False,
                "password1": raw_pw,
                "password2": raw_pw,
            }
        )
        self.assertTrue(form.is_valid(), form.errors)
        emp = form.save()
        self.assertNotEqual(emp.password, raw_pw)
        self.assertTrue(emp.check_password(raw_pw))

    def test_employee_admin_disables_delete(self):
        emp_admin = admin.site._registry[Employee]
        request = self.factory.get("/admin/accounts/employee/")
        request.user = Employee(
            email="admin@example.com",
            first_name="A",
            last_name="D",
            employee_code="ADM1",
            department=self.department,
            join_date=date(2026, 1, 1),
            is_staff=True,
            is_superuser=True,
        )
        self.assertFalse(emp_admin.has_delete_permission(request))
        self.assertNotIn("delete_selected", emp_admin.get_actions(request))


class SeedDevDataTests(TestCase):
    @override_settings(DEBUG=False, SEED_DEV_PASSWORD="dev-only-test-password")
    def test_seed_refuses_when_debug_is_false(self):
        with self.assertRaises(CommandError):
            call_command("seed_dev_data")
        self.assertEqual(Employee.objects.count(), 0)

    @override_settings(DEBUG=True, SEED_DEV_PASSWORD="")
    def test_seed_refuses_when_password_is_empty(self):
        with self.assertRaises(CommandError):
            call_command("seed_dev_data")

    @override_settings(DEBUG=True, SEED_DEV_PASSWORD="replace-with-dev-only-password")
    def test_seed_refuses_when_password_is_placeholder(self):
        with self.assertRaises(CommandError):
            call_command("seed_dev_data")

    @override_settings(DEBUG=True, SEED_DEV_PASSWORD="dev-only-test-password")
    def test_seed_is_idempotent_covers_all_roles_and_hashes_passwords(self):
        call_command("seed_dev_data")
        first_counts = (
            Department.objects.count(),
            LeaveType.objects.count(),
            Employee.objects.count(),
            LeaveBalance.objects.count(),
            Holiday.objects.count(),
        )

        call_command("seed_dev_data")
        second_counts = (
            Department.objects.count(),
            LeaveType.objects.count(),
            Employee.objects.count(),
            LeaveBalance.objects.count(),
            Holiday.objects.count(),
        )

        self.assertEqual(first_counts, (4, 4, 11, 33, 3))
        self.assertEqual(first_counts, second_counts)
        self.assertEqual(
            set(Employee.objects.values_list("role", flat=True)),
            set(EmployeeRole.values),
        )
        self.assertFalse(
            LeaveBalance.objects.filter(leave_type__requires_balance=False).exists()
        )
        for emp in Employee.objects.all():
            self.assertTrue(emp.email.endswith("@example.com"))
            self.assertTrue(emp.check_password("dev-only-test-password"))
            if emp.role == EmployeeRole.ADMIN:
                self.assertTrue(emp.is_staff)
                self.assertTrue(emp.is_superuser)
            else:
                self.assertFalse(emp.is_staff)
                self.assertFalse(emp.is_superuser)
