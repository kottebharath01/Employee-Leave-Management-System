from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from accounts.forms import EmployeeChangeForm, EmployeeCreationForm
from accounts.models import Employee


@admin.register(Employee)
class EmployeeAdmin(UserAdmin):
    add_form = EmployeeCreationForm
    form = EmployeeChangeForm
    model = Employee
    ordering = ("email",)
    list_display = (
        "email",
        "employee_code",
        "first_name",
        "last_name",
        "role",
        "department",
        "manager",
        "is_active",
        "is_staff",
    )
    list_filter = ("role", "department", "is_active", "is_staff")
    search_fields = ("email", "employee_code", "first_name", "last_name")

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Personal info", {"fields": ("first_name", "last_name", "employee_code")}),
        (
            "Employment",
            {"fields": ("role", "department", "manager", "join_date")},
        ),
        (
            "Permissions",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        ("Important dates", {"fields": ("last_login",)}),
    )

    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "password1",
                    "password2",
                    "first_name",
                    "last_name",
                    "employee_code",
                    "role",
                    "department",
                    "manager",
                    "join_date",
                    "is_active",
                    "is_staff",
                ),
            },
        ),
    )

    def has_delete_permission(self, request, obj=None):
        """Employees are soft-deleted via is_active instead of hard deletion."""
        return False

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions
