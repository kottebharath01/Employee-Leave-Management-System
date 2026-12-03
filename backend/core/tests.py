from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import path
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.test import APIClient
from rest_framework.views import APIView

from accounts.models import EmployeeRole
from core.constants import (
    ADMIN_ROLES,
    HR_VIEW_ALL_ROLES,
    OUT_OF_TEAM_APPROVER_ROLES,
)
from core.permissions import (
    IsActiveEmployee,
    IsAdminRole,
    IsApprover,
    IsHRStaff,
    IsOutOfTeamApprover,
)
from departments.models import Department

Employee = get_user_model()
TEST_PASSWORD = "CorePermTestPassword!99"


class _ActiveOnlyView(APIView):
    permission_classes = [IsAuthenticated, IsActiveEmployee]

    def get(self, request):
        return Response({"ok": True}, status=status.HTTP_200_OK)


class _HRStaffView(APIView):
    permission_classes = [IsAuthenticated, IsHRStaff]

    def get(self, request):
        return Response({"ok": True}, status=status.HTTP_200_OK)


class _ApproverView(APIView):
    permission_classes = [IsAuthenticated, IsApprover]

    def get(self, request):
        return Response({"ok": True}, status=status.HTTP_200_OK)


class _OutOfTeamApproverView(APIView):
    permission_classes = [IsAuthenticated, IsOutOfTeamApprover]

    def get(self, request):
        return Response({"ok": True}, status=status.HTTP_200_OK)


class _AdminRoleView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    def get(self, request):
        return Response({"ok": True}, status=status.HTTP_200_OK)


urlpatterns = [
    path("test-active/", _ActiveOnlyView.as_view()),
    path("test-hr/", _HRStaffView.as_view()),
    path("test-approver/", _ApproverView.as_view()),
    path("test-out-of-team/", _OutOfTeamApproverView.as_view()),
    path("test-admin/", _AdminRoleView.as_view()),
]


@override_settings(ROOT_URLCONF="core.tests")
class CorePermissionsTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.dept = Department.objects.create(name="Engineering")
        self.manager = Employee.objects.create_user(
            email="mgr@example.com",
            password=TEST_PASSWORD,
            first_name="Maya",
            last_name="Manager",
            employee_code="C001",
            role=EmployeeRole.MANAGER,
            department=self.dept,
            join_date=date(2026, 1, 10),
        )
        self.employee = Employee.objects.create_user(
            email="emp@example.com",
            password=TEST_PASSWORD,
            first_name="Evan",
            last_name="Employee",
            employee_code="C002",
            role=EmployeeRole.EMPLOYEE,
            department=self.dept,
            manager=self.manager,
            join_date=date(2026, 1, 10),
        )
        self.hr_exec = Employee.objects.create_user(
            email="hrexec@example.com",
            password=TEST_PASSWORD,
            first_name="Hana",
            last_name="Executive",
            employee_code="C003",
            role=EmployeeRole.HR_EXECUTIVE,
            department=self.dept,
            join_date=date(2026, 1, 10),
        )
        self.hr_director = Employee.objects.create_user(
            email="hrdir@example.com",
            password=TEST_PASSWORD,
            first_name="Hari",
            last_name="Director",
            employee_code="C004",
            role=EmployeeRole.HR_DIRECTOR,
            department=self.dept,
            join_date=date(2026, 1, 10),
        )
        self.admin_user = Employee.objects.create_user(
            email="adm@example.com",
            password=TEST_PASSWORD,
            first_name="Ada",
            last_name="Admin",
            employee_code="C005",
            role=EmployeeRole.ADMIN,
            department=self.dept,
            join_date=date(2026, 1, 10),
        )

    def tearDown(self):
        self.client.force_authenticate(user=None)

    def test_role_constants_use_employee_role_members(self):
        self.assertEqual(
            HR_VIEW_ALL_ROLES,
            {
                EmployeeRole.HR_ASSOCIATE,
                EmployeeRole.HR_EXECUTIVE,
                EmployeeRole.HR_MANAGER,
                EmployeeRole.HR_DIRECTOR,
                EmployeeRole.ADMIN,
            },
        )
        self.assertEqual(
            OUT_OF_TEAM_APPROVER_ROLES,
            {EmployeeRole.HR_DIRECTOR, EmployeeRole.ADMIN},
        )
        self.assertEqual(ADMIN_ROLES, {EmployeeRole.ADMIN})

    def test_is_active_employee_permission(self):
        res_anon = self.client.get("/test-active/")
        self.assertEqual(res_anon.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(user=self.employee)
        res_active = self.client.get("/test-active/")
        self.assertEqual(res_active.status_code, status.HTTP_200_OK)

        self.employee.is_active = False
        self.employee.save(update_fields=["is_active"])
        self.client.force_authenticate(user=self.employee)
        res_inactive = self.client.get("/test-active/")
        self.assertEqual(res_inactive.status_code, status.HTTP_403_FORBIDDEN)

    def test_is_hr_staff_permission(self):
        self.client.force_authenticate(user=self.hr_exec)
        self.assertEqual(self.client.get("/test-hr/").status_code, status.HTTP_200_OK)

        self.client.force_authenticate(user=self.admin_user)
        self.assertEqual(self.client.get("/test-hr/").status_code, status.HTTP_200_OK)

        self.client.force_authenticate(user=self.manager)
        self.assertEqual(
            self.client.get("/test-hr/").status_code, status.HTTP_403_FORBIDDEN
        )

    def test_is_approver_permission_and_inactive_direct_report_edge_case(self):
        self.client.force_authenticate(user=self.manager)
        self.assertEqual(
            self.client.get("/test-approver/").status_code, status.HTTP_200_OK
        )

        self.client.force_authenticate(user=self.hr_director)
        self.assertEqual(
            self.client.get("/test-approver/").status_code, status.HTTP_200_OK
        )

        self.client.force_authenticate(user=self.employee)
        self.assertEqual(
            self.client.get("/test-approver/").status_code, status.HTTP_403_FORBIDDEN
        )

        self.employee.is_active = False
        self.employee.save(update_fields=["is_active"])
        self.client.force_authenticate(user=self.manager)
        self.assertEqual(
            self.client.get("/test-approver/").status_code, status.HTTP_403_FORBIDDEN
        )

    def test_is_out_of_team_approver_permission(self):
        self.client.force_authenticate(user=self.hr_director)
        self.assertEqual(
            self.client.get("/test-out-of-team/").status_code, status.HTTP_200_OK
        )

        self.client.force_authenticate(user=self.admin_user)
        self.assertEqual(
            self.client.get("/test-out-of-team/").status_code, status.HTTP_200_OK
        )

        self.client.force_authenticate(user=self.manager)
        self.assertEqual(
            self.client.get("/test-out-of-team/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_is_admin_role_permission(self):
        self.client.force_authenticate(user=self.admin_user)
        self.assertEqual(
            self.client.get("/test-admin/").status_code, status.HTTP_200_OK
        )

        self.client.force_authenticate(user=self.hr_director)
        self.assertEqual(
            self.client.get("/test-admin/").status_code, status.HTTP_403_FORBIDDEN
        )
