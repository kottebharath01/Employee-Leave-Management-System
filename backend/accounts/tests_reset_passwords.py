from datetime import date
from io import StringIO

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from accounts.management.commands.reset_dev_passwords import SEEDED_EMAILS
from accounts.management.commands.seed_dev_data import PLACEHOLDER_SEED_PASSWORD
from accounts.models import Employee, EmployeeRole
from departments.models import Department

OLD_TEST_PASSWORD = "throwaway-old-dev-password-111"
NEW_TEST_PASSWORD = "throwaway-new-dev-password-222"
OTHER_USER_PASSWORD = "throwaway-other-user-password-333"
SUPERUSER_PASSWORD = "throwaway-superuser-password-444"
TEST_JOIN_DATE = date(2025, 1, 15)


class ResetDevPasswordsTests(TestCase):
    """Tests for the secret-safe reset_dev_passwords management command."""

    def _assert_no_secrets_in_streams(self, out_text, err_text, *raw_secrets):
        for stream_name, text in (("stdout", out_text), ("stderr", err_text)):
            self.assertNotIn(
                "pbkdf2_", text, msg=f"Hash prefix leaked in {stream_name}"
            )
            self.assertNotIn("$", text, msg=f"Hash delimiter leaked in {stream_name}")
            for secret in raw_secrets:
                if secret:
                    self.assertNotIn(
                        secret, text, msg=f"Password leaked in {stream_name}"
                    )

    @override_settings(DEBUG=True, SEED_DEV_PASSWORD=OLD_TEST_PASSWORD)
    def _seed_all_11(self):
        call_command("seed_dev_data", stdout=StringIO(), stderr=StringIO())

    def test_refuses_when_debug_is_false(self):
        self._seed_all_11()
        ceo = Employee.objects.get(email="ceo@example.com")
        with override_settings(DEBUG=False, SEED_DEV_PASSWORD=NEW_TEST_PASSWORD):
            with self.assertRaises(CommandError):
                call_command("reset_dev_passwords")
        ceo.refresh_from_db()
        self.assertTrue(ceo.check_password(OLD_TEST_PASSWORD))
        self.assertFalse(ceo.check_password(NEW_TEST_PASSWORD))

    def test_refuses_when_password_is_empty_whitespace_or_placeholder(self):
        self._seed_all_11()
        ceo = Employee.objects.get(email="ceo@example.com")
        for bad_value in ("", "   ", PLACEHOLDER_SEED_PASSWORD):
            with override_settings(DEBUG=True, SEED_DEV_PASSWORD=bad_value):
                with self.assertRaises(CommandError):
                    call_command("reset_dev_passwords")
        ceo.refresh_from_db()
        self.assertTrue(ceo.check_password(OLD_TEST_PASSWORD))

    def test_resets_all_11_seeded_accounts_including_inactive_and_fails_old_password(
        self,
    ):
        self._seed_all_11()
        inactive_emp = Employee.objects.get(email="employee.eng@example.com")
        inactive_emp.is_active = False
        inactive_emp.save(update_fields=["is_active"])

        out, err = StringIO(), StringIO()
        with override_settings(DEBUG=True, SEED_DEV_PASSWORD=NEW_TEST_PASSWORD):
            call_command("reset_dev_passwords", stdout=out, stderr=err)

        seeded = Employee.objects.filter(email__in=SEEDED_EMAILS)
        self.assertEqual(seeded.count(), 11)
        for emp in seeded:
            self.assertTrue(emp.check_password(NEW_TEST_PASSWORD), msg=emp.email)
            self.assertFalse(emp.check_password(OLD_TEST_PASSWORD), msg=emp.email)

        self.assertIn("Passwords reset for 11 accounts.", out.getvalue())
        self.assertEqual(err.getvalue(), "")
        self._assert_no_secrets_in_streams(
            out.getvalue(), err.getvalue(), OLD_TEST_PASSWORD, NEW_TEST_PASSWORD
        )

    def test_only_password_column_changes_for_seeded_accounts(self):
        self._seed_all_11()
        before = {
            emp.pk: (
                emp.password,
                emp.last_login,
                emp.is_active,
                emp.role,
                emp.manager_id,
                emp.department_id,
            )
            for emp in Employee.objects.filter(email__in=SEEDED_EMAILS)
        }

        out, err = StringIO(), StringIO()
        with override_settings(DEBUG=True, SEED_DEV_PASSWORD=NEW_TEST_PASSWORD):
            call_command("reset_dev_passwords", stdout=out, stderr=err)

        for emp in Employee.objects.filter(email__in=SEEDED_EMAILS):
            old_hash, last_login, is_active, role, manager_id, dept_id = before[emp.pk]
            self.assertNotEqual(emp.password, old_hash)
            self.assertEqual(emp.last_login, last_login)
            self.assertEqual(emp.is_active, is_active)
            self.assertEqual(emp.role, role)
            self.assertEqual(emp.manager_id, manager_id)
            self.assertEqual(emp.department_id, dept_id)

    def test_leaves_other_user_and_superuser_2726_unchanged(self):
        self._seed_all_11()
        ops_dept = Department.objects.get(name="Operations")
        other_user = Employee.objects.create_user(
            email="nonseeded.user@custom.org",
            password=OTHER_USER_PASSWORD,
            first_name="Custom",
            last_name="User",
            employee_code="EMP900",
            role=EmployeeRole.EMPLOYEE,
            department=ops_dept,
            join_date=TEST_JOIN_DATE,
        )
        superuser_2726 = Employee.objects.create_superuser(
            email="owner.admin@custom.org",
            password=SUPERUSER_PASSWORD,
            first_name="Owner",
            last_name="Root",
            employee_code="2726",
        )

        out, err = StringIO(), StringIO()
        with override_settings(DEBUG=True, SEED_DEV_PASSWORD=NEW_TEST_PASSWORD):
            call_command("reset_dev_passwords", stdout=out, stderr=err)

        other_user.refresh_from_db()
        superuser_2726.refresh_from_db()
        self.assertTrue(other_user.check_password(OTHER_USER_PASSWORD))
        self.assertFalse(other_user.check_password(NEW_TEST_PASSWORD))
        self.assertTrue(superuser_2726.check_password(SUPERUSER_PASSWORD))
        self.assertFalse(superuser_2726.check_password(NEW_TEST_PASSWORD))
        self.assertIn("Passwords reset for 11 accounts.", out.getvalue())

    def test_idempotent_when_run_twice(self):
        self._seed_all_11()
        with override_settings(DEBUG=True, SEED_DEV_PASSWORD=NEW_TEST_PASSWORD):
            first_out, first_err = StringIO(), StringIO()
            call_command("reset_dev_passwords", stdout=first_out, stderr=first_err)
            second_out, second_err = StringIO(), StringIO()
            call_command("reset_dev_passwords", stdout=second_out, stderr=second_err)

        self.assertEqual(Employee.objects.filter(email__in=SEEDED_EMAILS).count(), 11)
        for emp in Employee.objects.filter(email__in=SEEDED_EMAILS):
            self.assertTrue(emp.check_password(NEW_TEST_PASSWORD))
        self.assertIn("Passwords reset for 11 accounts.", first_out.getvalue())
        self.assertIn("Passwords reset for 11 accounts.", second_out.getvalue())
        self.assertEqual(first_err.getvalue(), "")
        self.assertEqual(second_err.getvalue(), "")

    def test_missing_seeded_accounts_warns_on_stderr_and_leaks_no_secret(self):
        dept = Department.objects.create(name="Operations")
        ceo = Employee.objects.create_user(
            email="ceo@example.com",
            password=OLD_TEST_PASSWORD,
            first_name="Aarav",
            last_name="Mehta",
            employee_code="EMP001",
            role=EmployeeRole.CEO,
            department=dept,
            join_date=TEST_JOIN_DATE,
        )
        seeded_admin = Employee.objects.create_superuser(
            email="admin@example.com",
            password=OLD_TEST_PASSWORD,
            first_name="System",
            last_name="Admin",
            employee_code="EMP011",
        )

        out, err = StringIO(), StringIO()
        with override_settings(DEBUG=True, SEED_DEV_PASSWORD=NEW_TEST_PASSWORD):
            call_command("reset_dev_passwords", stdout=out, stderr=err)

        ceo.refresh_from_db()
        seeded_admin.refresh_from_db()
        self.assertTrue(ceo.check_password(NEW_TEST_PASSWORD))
        self.assertFalse(ceo.check_password(OLD_TEST_PASSWORD))
        self.assertTrue(seeded_admin.check_password(NEW_TEST_PASSWORD))
        self.assertFalse(seeded_admin.check_password(OLD_TEST_PASSWORD))

        out_text = out.getvalue()
        err_text = err.getvalue()
        self.assertIn("Passwords reset for 2 accounts.", out_text)
        self.assertNotIn("missing", out_text)
        self.assertIn("9 seeded account(s) missing", err_text)
        self.assertIn("employee.eng@example.com", err_text)
        self._assert_no_secrets_in_streams(
            out_text, err_text, OLD_TEST_PASSWORD, NEW_TEST_PASSWORD
        )

    def test_no_seeded_accounts_warns_11_missing_without_error_or_secrets(self):
        self.assertEqual(Employee.objects.count(), 0)
        out, err = StringIO(), StringIO()
        with override_settings(DEBUG=True, SEED_DEV_PASSWORD=NEW_TEST_PASSWORD):
            call_command("reset_dev_passwords", stdout=out, stderr=err)

        out_text = out.getvalue()
        err_text = err.getvalue()
        self.assertIn("Passwords reset for 0 accounts.", out_text)
        self.assertIn("11 seeded account(s) missing", err_text)
        for email in SEEDED_EMAILS:
            self.assertIn(email, err_text)
        self._assert_no_secrets_in_streams(out_text, err_text, NEW_TEST_PASSWORD)
