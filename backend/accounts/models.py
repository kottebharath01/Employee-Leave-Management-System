from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from accounts.managers import EmployeeManager


class EmployeeRole(models.TextChoices):
    EMPLOYEE = "Employee", "Employee"
    TEAM_LEAD = "Team Lead", "Team Lead"
    MANAGER = "Manager", "Manager"
    SENIOR_MANAGER = "Senior Manager", "Senior Manager"
    DIRECTOR = "Director", "Director"
    CEO = "CEO", "CEO"
    HR_ASSOCIATE = "HR Associate", "HR Associate"
    HR_EXECUTIVE = "HR Executive", "HR Executive"
    HR_MANAGER = "HR Manager", "HR Manager"
    HR_DIRECTOR = "HR Director", "HR Director"
    ADMIN = "Admin", "Admin"


class Employee(AbstractBaseUser, PermissionsMixin):
    """Custom user model authenticating with email and tracking org hierarchy."""

    email = models.EmailField(unique=True)
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    employee_code = models.CharField(max_length=30, unique=True)
    role = models.CharField(
        max_length=30,
        choices=EmployeeRole.choices,
        default=EmployeeRole.EMPLOYEE,
    )
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.PROTECT,
        related_name="employees",
    )
    manager = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="direct_reports",
    )
    join_date = models.DateField()
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    objects = EmployeeManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name", "employee_code"]

    class Meta:
        ordering = ["email"]
        constraints = [
            models.CheckConstraint(
                condition=Q(manager__isnull=True) | ~Q(manager=F("id")),
                name="chk_employee_manager_not_self",
            ),
        ]

    def clean(self):
        super().clean()
        if (
            self.manager_id is not None
            and self.pk is not None
            and self.manager_id == self.pk
        ):
            raise ValidationError(
                {"manager": "An employee cannot be their own manager."}
            )

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.employee_code})"
