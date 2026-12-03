from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from accounts.models import Employee


class EmployeeCreationForm(UserCreationForm):
    """Admin form for creating Employee users with email login."""

    class Meta(UserCreationForm.Meta):
        model = Employee
        fields = (
            "email",
            "first_name",
            "last_name",
            "employee_code",
            "role",
            "department",
            "manager",
            "join_date",
            "is_active",
            "is_staff",
        )


class EmployeeChangeForm(UserChangeForm):
    """Admin form for editing Employee users without a username field."""

    class Meta(UserChangeForm.Meta):
        model = Employee
        fields = (
            "email",
            "first_name",
            "last_name",
            "employee_code",
            "role",
            "department",
            "manager",
            "join_date",
            "is_active",
            "is_staff",
            "is_superuser",
            "groups",
            "user_permissions",
        )
