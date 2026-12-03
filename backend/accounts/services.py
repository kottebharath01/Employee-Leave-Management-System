from django.contrib.auth import authenticate
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import Employee
from core.permissions import can_employee_approve, can_employee_view_all


def authenticate_employee(request, email, password):
    """Authenticate an active employee by normalized email via Django's backend."""
    normalized_email = (email or "").strip().lower()
    user = authenticate(request=request, email=normalized_email, password=password)
    if user is None or not user.is_active:
        raise AuthenticationFailed("Invalid email or password.")
    return user


def ensure_active_employee_exists(user_id):
    """Return active employee for refresh token validation or raise 401."""
    employee = Employee.objects.filter(pk=user_id, is_active=True).first()
    if employee is None:
        raise AuthenticationFailed("Invalid or expired refresh token.")
    return employee


def issue_tokens_for_employee(employee):
    """Create JWT access and refresh token pair for an authenticated employee."""
    refresh = RefreshToken.for_user(employee)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
    }


def get_employee_with_relations(employee_id):
    """Load employee with department and manager in a single query."""
    return Employee.objects.select_related("department", "manager").get(pk=employee_id)


def get_employee_profile_data(employee):
    """Build serialized profile payload including approval and HR visibility flags."""
    manager_data = None
    if employee.manager is not None:
        manager_data = {
            "id": employee.manager.id,
            "name": f"{employee.manager.first_name} {employee.manager.last_name}",
        }

    return {
        "id": employee.id,
        "email": employee.email,
        "first_name": employee.first_name,
        "last_name": employee.last_name,
        "employee_code": employee.employee_code,
        "role": employee.role,
        "department": employee.department.name,
        "manager": manager_data,
        "can_approve": can_employee_approve(employee),
        "can_view_all_requests": can_employee_view_all(employee),
    }
