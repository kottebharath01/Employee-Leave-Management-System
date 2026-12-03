from datetime import date

from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.db.models.deletion import ProtectedError
from django.test import TestCase

from departments.models import Department

Employee = get_user_model()


class DepartmentModelTests(TestCase):
    def test_duplicate_department_name_raises_integrity_error(self):
        Department.objects.create(name="Engineering")
        with self.assertRaises(IntegrityError):
            Department.objects.create(name="Engineering")

    def test_delete_department_with_employees_is_protected(self):
        dept = Department.objects.create(name="Engineering")
        Employee.objects.create_user(
            email="eng@example.com",
            password="test-password-123",
            first_name="Eng",
            last_name="User",
            employee_code="EMP900",
            department=dept,
            join_date=date(2026, 1, 10),
        )
        with self.assertRaises(ProtectedError):
            dept.delete()
