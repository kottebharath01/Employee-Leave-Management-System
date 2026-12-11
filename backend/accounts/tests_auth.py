from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from accounts.models import EmployeeRole
from departments.models import Department

Employee = get_user_model()
TEST_PASSWORD = "AuthTestThrowaway!2026"
LOGIN_URL = "/api/v1/auth/login/"
REFRESH_URL = "/api/v1/auth/refresh/"
ME_URL = "/api/v1/auth/me/"


class AuthenticationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.eng_dept = Department.objects.create(name="Engineering")
        self.hr_dept = Department.objects.create(name="HR")
        self.manager = Employee.objects.create_user(
            email="mgr.auth@example.com",
            password=TEST_PASSWORD,
            first_name="Vikram",
            last_name="Rao",
            employee_code="A001",
            role=EmployeeRole.MANAGER,
            department=self.eng_dept,
            join_date=date(2026, 1, 15),
        )
        self.employee = Employee.objects.create_user(
            email="ananya@example.com",
            password=TEST_PASSWORD,
            first_name="Ananya",
            last_name="Iyer",
            employee_code="A002",
            role=EmployeeRole.EMPLOYEE,
            department=self.eng_dept,
            manager=self.manager,
            join_date=date(2026, 1, 15),
        )

    def tearDown(self):
        cache.clear()
        self.client.credentials()

    def test_login_success_returns_tokens_and_user_profile(self):
        response = self.client.post(
            LOGIN_URL,
            {"email": "ananya@example.com", "password": TEST_PASSWORD},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(response.data["user"]["email"], "ananya@example.com")
        self.assertEqual(response.data["user"]["department"], "Engineering")
        self.assertEqual(
            response.data["user"]["manager"],
            {"id": self.manager.id, "name": "Vikram Rao"},
        )
        self.assertFalse(response.data["user"]["can_approve"])
        self.assertFalse(response.data["user"]["can_view_all_requests"])
        self.assertNotIn("password", response.data["user"])

    def test_login_normalizes_email_case(self):
        response = self.client.post(
            LOGIN_URL,
            {"email": "  ANANYA@Example.COM ", "password": TEST_PASSWORD},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["user"]["email"], "ananya@example.com")

    def test_login_succeeds_with_malformed_authorization_header(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer malformed.jwt.value")
        response = self.client.post(
            LOGIN_URL,
            {"email": "ananya@example.com", "password": TEST_PASSWORD},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_login_succeeds_with_expired_authorization_header(self):
        expired_token = AccessToken.for_user(self.employee)
        expired_token.set_exp(lifetime=-timedelta(minutes=5))
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {str(expired_token)}")
        response = self.client.post(
            LOGIN_URL,
            {"email": "ananya@example.com", "password": TEST_PASSWORD},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_login_wrong_password_and_unknown_email_return_identical_401(self):
        wrong_pw = self.client.post(
            LOGIN_URL,
            {"email": "ananya@example.com", "password": "WrongPassword!"},
            format="json",
        )
        unknown_email = self.client.post(
            LOGIN_URL,
            {"email": "missing@example.com", "password": TEST_PASSWORD},
            format="json",
        )
        self.assertEqual(wrong_pw.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(unknown_email.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(wrong_pw.data, unknown_email.data)
        self.assertEqual(wrong_pw.data["detail"], "Invalid email or password.")

    def test_login_inactive_employee_returns_generic_401(self):
        self.employee.is_active = False
        self.employee.save(update_fields=["is_active"])
        response = self.client.post(
            LOGIN_URL,
            {"email": "ananya@example.com", "password": TEST_PASSWORD},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["detail"], "Invalid email or password.")

    def test_login_missing_fields_returns_400(self):
        res_no_pw = self.client.post(
            LOGIN_URL, {"email": "ananya@example.com"}, format="json"
        )
        res_no_email = self.client.post(
            LOGIN_URL, {"password": TEST_PASSWORD}, format="json"
        )
        self.assertEqual(res_no_pw.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res_no_email.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_throttling_blocks_sixth_attempt(self):
        for _ in range(5):
            res = self.client.post(
                LOGIN_URL,
                {"email": "ananya@example.com", "password": "WrongPassword!"},
                format="json",
            )
            self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

        throttled = self.client.post(
            LOGIN_URL,
            {"email": "ananya@example.com", "password": TEST_PASSWORD},
            format="json",
        )
        self.assertEqual(throttled.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_me_returns_profile_and_no_password(self):
        token = RefreshToken.for_user(self.employee).access_token
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {str(token)}")
        response = self.client.get(ME_URL)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            set(response.data.keys()),
            {
                "id",
                "email",
                "first_name",
                "last_name",
                "employee_code",
                "role",
                "department",
                "manager",
                "can_approve",
                "can_view_all_requests",
            },
        )
        self.assertNotIn("password", response.data)
        self.assertEqual(
            response.data["manager"],
            {"id": self.manager.id, "name": "Vikram Rao"},
        )

    def test_me_without_token_returns_401(self):
        response = self.client.get(ME_URL)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_with_malformed_token_returns_401(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer not-a-jwt")
        response = self.client.get(ME_URL)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_with_expired_token_returns_401(self):
        expired = AccessToken.for_user(self.employee)
        expired.set_exp(lifetime=-timedelta(minutes=1))
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {str(expired)}")
        response = self.client.get(ME_URL)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_for_deactivated_user_returns_401(self):
        token = RefreshToken.for_user(self.employee).access_token
        self.employee.is_active = False
        self.employee.save(update_fields=["is_active"])
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {str(token)}")
        response = self.client.get(ME_URL)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_refresh_with_valid_and_invalid_tokens(self):
        refresh = RefreshToken.for_user(self.employee)
        res_ok = self.client.post(REFRESH_URL, {"refresh": str(refresh)}, format="json")
        self.assertEqual(res_ok.status_code, status.HTTP_200_OK)
        self.assertIn("access", res_ok.data)
        self.assertNotIn("refresh", res_ok.data)

        res_bad = self.client.post(
            REFRESH_URL, {"refresh": "invalid.token.value"}, format="json"
        )
        self.assertEqual(res_bad.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(res_bad.data["code"], "token_not_valid")

    def test_refresh_for_deactivated_user_returns_401(self):
        refresh = RefreshToken.for_user(self.employee)
        self.employee.is_active = False
        self.employee.save(update_fields=["is_active"])
        response = self.client.post(
            REFRESH_URL, {"refresh": str(refresh)}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(
            response.data["detail"], "No active account found for the given token."
        )

    def test_refresh_for_deleted_user_returns_401_not_500(self):
        refresh = RefreshToken.for_user(self.employee)
        self.employee.delete()
        response = self.client.post(
            REFRESH_URL, {"refresh": str(refresh)}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["detail"], "Invalid or expired refresh token.")

    def test_me_flags_for_all_11_roles_hierarchy(self):
        ceo = Employee.objects.create_user(
            email="r.ceo@example.com",
            password=TEST_PASSWORD,
            first_name="C",
            last_name="E",
            employee_code="R001",
            role=EmployeeRole.CEO,
            department=self.eng_dept,
            join_date=date(2026, 1, 1),
        )
        director = Employee.objects.create_user(
            email="r.dir@example.com",
            password=TEST_PASSWORD,
            first_name="D",
            last_name="R",
            employee_code="R002",
            role=EmployeeRole.DIRECTOR,
            department=self.eng_dept,
            manager=ceo,
            join_date=date(2026, 1, 1),
        )
        sr_mgr = Employee.objects.create_user(
            email="r.srmgr@example.com",
            password=TEST_PASSWORD,
            first_name="S",
            last_name="M",
            employee_code="R003",
            role=EmployeeRole.SENIOR_MANAGER,
            department=self.eng_dept,
            manager=director,
            join_date=date(2026, 1, 1),
        )
        mgr = Employee.objects.create_user(
            email="r.mgr@example.com",
            password=TEST_PASSWORD,
            first_name="M",
            last_name="G",
            employee_code="R004",
            role=EmployeeRole.MANAGER,
            department=self.eng_dept,
            manager=sr_mgr,
            join_date=date(2026, 1, 1),
        )
        lead = Employee.objects.create_user(
            email="r.lead@example.com",
            password=TEST_PASSWORD,
            first_name="T",
            last_name="L",
            employee_code="R005",
            role=EmployeeRole.TEAM_LEAD,
            department=self.eng_dept,
            manager=mgr,
            join_date=date(2026, 1, 1),
        )
        worker = Employee.objects.create_user(
            email="r.emp@example.com",
            password=TEST_PASSWORD,
            first_name="E",
            last_name="M",
            employee_code="R006",
            role=EmployeeRole.EMPLOYEE,
            department=self.eng_dept,
            manager=lead,
            join_date=date(2026, 1, 1),
        )
        hr_dir = Employee.objects.create_user(
            email="r.hrdir@example.com",
            password=TEST_PASSWORD,
            first_name="H",
            last_name="D",
            employee_code="R007",
            role=EmployeeRole.HR_DIRECTOR,
            department=self.hr_dept,
            manager=ceo,
            join_date=date(2026, 1, 1),
        )
        hr_mgr = Employee.objects.create_user(
            email="r.hrmgr@example.com",
            password=TEST_PASSWORD,
            first_name="H",
            last_name="M",
            employee_code="R008",
            role=EmployeeRole.HR_MANAGER,
            department=self.hr_dept,
            manager=hr_dir,
            join_date=date(2026, 1, 1),
        )
        hr_exec = Employee.objects.create_user(
            email="r.hrexec@example.com",
            password=TEST_PASSWORD,
            first_name="H",
            last_name="E",
            employee_code="R009",
            role=EmployeeRole.HR_EXECUTIVE,
            department=self.hr_dept,
            manager=hr_mgr,
            join_date=date(2026, 1, 1),
        )
        hr_assoc = Employee.objects.create_user(
            email="r.hrassoc@example.com",
            password=TEST_PASSWORD,
            first_name="H",
            last_name="A",
            employee_code="R010",
            role=EmployeeRole.HR_ASSOCIATE,
            department=self.hr_dept,
            manager=hr_exec,
            join_date=date(2026, 1, 1),
        )
        admin_user = Employee.objects.create_user(
            email="r.admin@example.com",
            password=TEST_PASSWORD,
            first_name="A",
            last_name="D",
            employee_code="R011",
            role=EmployeeRole.ADMIN,
            department=self.hr_dept,
            manager=ceo,
            join_date=date(2026, 1, 1),
        )

        expected = (
            (ceo, True, False, None),
            (director, True, False, {"id": ceo.id, "name": "C E"}),
            (sr_mgr, True, False, {"id": director.id, "name": "D R"}),
            (mgr, True, False, {"id": sr_mgr.id, "name": "S M"}),
            (lead, True, False, {"id": mgr.id, "name": "M G"}),
            (worker, False, False, {"id": lead.id, "name": "T L"}),
            (hr_dir, True, True, {"id": ceo.id, "name": "C E"}),
            (hr_mgr, True, True, {"id": hr_dir.id, "name": "H D"}),
            (hr_exec, True, True, {"id": hr_mgr.id, "name": "H M"}),
            (hr_assoc, False, True, {"id": hr_exec.id, "name": "H E"}),
            (admin_user, True, True, {"id": ceo.id, "name": "C E"}),
        )

        for emp, can_app, can_view, exp_mgr in expected:
            token = RefreshToken.for_user(emp).access_token
            self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {str(token)}")
            res = self.client.get(ME_URL)
            self.assertEqual(res.status_code, status.HTTP_200_OK)
            self.assertEqual(res.data["role"], emp.role)
            self.assertEqual(res.data["can_approve"], can_app, msg=emp.role)
            self.assertEqual(res.data["can_view_all_requests"], can_view, msg=emp.role)
            self.assertEqual(res.data["manager"], exp_mgr, msg=emp.role)
