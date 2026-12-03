from django.contrib.auth.base_user import BaseUserManager
from django.utils import timezone


class EmployeeManager(BaseUserManager):
    """Custom manager for Employee accounts using email as the login identifier."""

    def _create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        normalized_email = self.normalize_email(email).strip().lower()
        user = self.model(email=normalized_email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        if not password:
            raise ValueError("Superusers must have a password.")

        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if extra_fields["is_staff"] is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields["is_superuser"] is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        from accounts.models import EmployeeRole
        from departments.models import Department

        extra_fields["role"] = EmployeeRole.ADMIN
        extra_fields.setdefault("join_date", timezone.localdate())
        if "department" not in extra_fields and "department_id" not in extra_fields:
            department, _ = Department.objects.get_or_create(name="Operations")
            extra_fields["department"] = department

        return self._create_user(email, password, **extra_fields)
