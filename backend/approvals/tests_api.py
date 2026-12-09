from datetime import date
from unittest.mock import patch

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import Employee, EmployeeRole
from approvals.models import ApprovalAction, ApprovalHistory
from approvals.permissions import can_approver_decide_request
from approvals.services import ERR_OWN_REQUEST
from departments.models import Department
from holidays.models import Holiday
from leaves.models import LeaveBalance, LeaveRequest, LeaveStatus, LeaveType
from leaves.request_services import format_employee_name, get_preview_approver

TEST_PASSWORD = "throwaway-test-password-123"
PENDING_URL = "/api/v1/approvals/pending/"
ERR_NO_WORKING_DAYS = "Selected date range contains no working days."

# Fixed dates with verified 2026 weekdays.
JOIN_DATE = date(2024, 1, 1)  # Monday
MON_DEC_07 = date(2026, 12, 7)  # Monday
TUE_DEC_08 = date(2026, 12, 8)  # Tuesday
WED_DEC_09 = date(2026, 12, 9)  # Wednesday
THU_DEC_10 = date(2026, 12, 10)  # Thursday
FRI_DEC_11 = date(2026, 12, 11)  # Friday
MON_DEC_14 = date(2026, 12, 14)  # Monday
TUE_DEC_15 = date(2026, 12, 15)  # Tuesday


class ApprovalsAPITests(APITestCase):
    """Integration tests for Phase 5 approval pending queue, approve, and reject APIs."""

    def setUp(self):
        self.client = APIClient()
        self.eng = Department.objects.create(name="Engineering")
        self.sales = Department.objects.create(name="Sales")
        self.hr = Department.objects.create(name="HR")

        self.manager = self._make_user(
            "mgr@example.com", "Vikram", "Rao", "EMP601", EmployeeRole.MANAGER, self.eng
        )
        self.other_manager = self._make_user(
            "other.mgr@example.com",
            "Neha",
            "Kapoor",
            "EMP602",
            EmployeeRole.TEAM_LEAD,
            self.sales,
        )
        self.hr_director = self._make_user(
            "hrdir@example.com",
            "Meera",
            "Nair",
            "EMP603",
            EmployeeRole.HR_DIRECTOR,
            self.hr,
        )
        self.admin = self._make_user(
            "admin@example.com", "Arjun", "Sen", "EMP604", EmployeeRole.ADMIN, self.hr
        )
        self.employee = self._make_user(
            "emp1@example.com",
            "Ananya",
            "Iyer",
            "EMP605",
            EmployeeRole.EMPLOYEE,
            self.eng,
            manager=self.manager,
        )
        self.peer_report = self._make_user(
            "emp2@example.com",
            "Karan",
            "Mehta",
            "EMP606",
            EmployeeRole.EMPLOYEE,
            self.eng,
            manager=self.manager,
        )
        self.other_report = self._make_user(
            "other.emp@example.com",
            "Riya",
            "Das",
            "EMP607",
            EmployeeRole.EMPLOYEE,
            self.sales,
            manager=self.other_manager,
        )
        self.unmanaged = self._make_user(
            "nomgr@example.com",
            "Kabir",
            "Roy",
            "EMP608",
            EmployeeRole.EMPLOYEE,
            self.eng,
            manager=None,
        )

        self.paid = LeaveType.objects.create(
            name="Paid", default_days_per_year=20, requires_balance=True
        )
        self.sick = LeaveType.objects.create(
            name="Sick", default_days_per_year=10, requires_balance=True
        )
        self.unpaid = LeaveType.objects.create(
            name="Unpaid", default_days_per_year=0, requires_balance=False
        )
        self.paid_balance = LeaveBalance.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            year=2026,
            total_days=20,
            used_days=4,
        )

    def _make_user(
        self, email, first, last, code, role, dept, manager=None, is_active=True
    ):
        return Employee.objects.create_user(
            email=email,
            password=TEST_PASSWORD,
            first_name=first,
            last_name=last,
            employee_code=code,
            role=role,
            department=dept,
            manager=manager,
            join_date=JOIN_DATE,
            is_active=is_active,
        )

    def _make_request(
        self,
        applicant=None,
        leave_type=None,
        start_date=MON_DEC_07,
        end_date=FRI_DEC_11,
        total_days=5,
        status_val=LeaveStatus.PENDING,
        reason="Planned leave",
    ):
        return LeaveRequest.objects.create(
            employee=applicant or self.employee,
            leave_type=leave_type or self.paid,
            start_date=start_date,
            end_date=end_date,
            total_days=total_days,
            reason=reason,
            status=status_val,
        )

    def _approve_url(self, pk):
        return f"/api/v1/approvals/{pk}/approve/"

    def _reject_url(self, pk):
        return f"/api/v1/approvals/{pk}/reject/"

    def _post_decision(self, user, url, payload=None, today=MON_DEC_07):
        self.client.force_authenticate(user=user)
        with patch("leaves.request_services.get_current_date", return_value=today):
            return self.client.post(url, payload or {}, format="json")

    def test_dropped_requests_endpoints_return_404(self):
        leave_req = self._make_request()
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(
            self.client.get("/api/v1/approvals/requests/").status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.get(f"/api/v1/approvals/requests/{leave_req.pk}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_missing_authorization_header_returns_401_on_pending_approve_and_reject(
        self,
    ):
        leave_req = self._make_request()
        self.client.force_authenticate(user=None)
        for method, url in (
            ("get", PENDING_URL),
            ("post", self._approve_url(leave_req.pk)),
            ("post", self._reject_url(leave_req.pk)),
        ):
            res = getattr(self.client, method)(url, format="json")
            self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_deactivated_approver_with_valid_token_returns_401_on_pending_approve_and_reject(
        self,
    ):
        leave_req = self._make_request()
        token = str(RefreshToken.for_user(self.manager).access_token)
        self.manager.is_active = False
        self.manager.save(update_fields=["is_active"])
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        res_pending = self.client.get(PENDING_URL)
        res_approve = self.client.post(self._approve_url(leave_req.pk), format="json")
        res_reject = self.client.post(
            self._reject_url(leave_req.pk), {"comment": "No"}, format="json"
        )
        for res in (res_pending, res_approve, res_reject):
            self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_pending_list_plain_employee_returns_403(self):
        self.client.force_authenticate(user=self.employee)
        res = self.client.get(PENDING_URL)
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_pending_list_manager_scoping_and_oldest_first_ordering(self):
        first = self._make_request(
            self.employee, start_date=MON_DEC_07, end_date=MON_DEC_07, total_days=1
        )
        second = self._make_request(
            self.peer_report, start_date=TUE_DEC_08, end_date=TUE_DEC_08, total_days=1
        )
        self._make_request(
            self.manager, start_date=WED_DEC_09, end_date=WED_DEC_09, total_days=1
        )
        self._make_request(
            self.other_report, start_date=THU_DEC_10, end_date=THU_DEC_10, total_days=1
        )
        self._make_request(
            self.employee,
            start_date=FRI_DEC_11,
            end_date=FRI_DEC_11,
            total_days=1,
            status_val=LeaveStatus.APPROVED,
        )

        self.client.force_authenticate(user=self.manager)
        with self.assertNumQueries(3), CaptureQueriesContext(connection) as queries:
            res = self.client.get(PENDING_URL)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in res.data["results"]], [first.pk, second.pk]
        )
        self.assertFalse(any("approvals_approvalhistory" in q["sql"] for q in queries))

    def test_pending_list_hr_director_and_admin_see_unmanaged_and_inactive_manager_excluding_own(
        self,
    ):
        inactive_mgr = self._make_user(
            "inactive.mgr@example.com",
            "Dev",
            "Patel",
            "EMP609",
            EmployeeRole.MANAGER,
            self.eng,
            is_active=False,
        )
        orphan = self._make_user(
            "orphan@example.com",
            "Tara",
            "Gill",
            "EMP610",
            EmployeeRole.EMPLOYEE,
            self.eng,
            manager=inactive_mgr,
        )
        self._make_request(self.employee)  # active manager present -> excluded
        r_unmanaged = self._make_request(self.unmanaged)
        r_inactive_mgr = self._make_request(orphan)
        r_hr_own = self._make_request(self.hr_director)
        r_admin_own = self._make_request(self.admin)

        self.client.force_authenticate(user=self.hr_director)
        hr_ids = [item["id"] for item in self.client.get(PENDING_URL).data["results"]]
        self.assertEqual(hr_ids, [r_unmanaged.pk, r_inactive_mgr.pk, r_admin_own.pk])

        self.client.force_authenticate(user=self.admin)
        admin_ids = [
            item["id"] for item in self.client.get(PENDING_URL).data["results"]
        ]
        self.assertEqual(admin_ids, [r_unmanaged.pk, r_inactive_mgr.pk, r_hr_own.pk])

    def test_pending_list_and_can_approver_decide_request_agree(self):
        inactive_mgr = self._make_user(
            "inact@example.com",
            "Sam",
            "Ray",
            "EMP611",
            EmployeeRole.MANAGER,
            self.eng,
            is_active=False,
        )
        orphan = self._make_user(
            "orp@example.com",
            "Nia",
            "Verma",
            "EMP612",
            EmployeeRole.EMPLOYEE,
            self.eng,
            manager=inactive_mgr,
        )
        all_pending = [
            self._make_request(
                self.employee, start_date=MON_DEC_07, end_date=MON_DEC_07, total_days=1
            ),
            self._make_request(
                self.other_report,
                start_date=TUE_DEC_08,
                end_date=TUE_DEC_08,
                total_days=1,
            ),
            self._make_request(
                self.unmanaged, start_date=WED_DEC_09, end_date=WED_DEC_09, total_days=1
            ),
            self._make_request(
                orphan, start_date=THU_DEC_10, end_date=THU_DEC_10, total_days=1
            ),
            self._make_request(
                self.hr_director,
                start_date=FRI_DEC_11,
                end_date=FRI_DEC_11,
                total_days=1,
            ),
            self._make_request(
                self.admin, start_date=MON_DEC_14, end_date=MON_DEC_14, total_days=1
            ),
        ]

        for approver in (
            self.manager,
            self.other_manager,
            self.hr_director,
            self.admin,
        ):
            self.client.force_authenticate(user=approver)
            res = self.client.get(PENDING_URL)
            api_ids = [item["id"] for item in res.data["results"]]
            helper_ids = [
                req.pk
                for req in all_pending
                if can_approver_decide_request(approver, req)
            ]
            self.assertEqual(api_ids, helper_ids)

    def test_pending_list_pagination(self):
        for _ in range(12):
            self._make_request(
                self.employee, start_date=MON_DEC_07, end_date=MON_DEC_07, total_days=1
            )

        self.client.force_authenticate(user=self.manager)
        page1 = self.client.get(PENDING_URL, {"page_size": 5})
        page2 = self.client.get(PENDING_URL, {"page_size": 5, "page": 2})

        self.assertEqual(page1.status_code, status.HTTP_200_OK)
        self.assertEqual(page1.data["count"], 12)
        self.assertEqual(len(page1.data["results"]), 5)
        self.assertIsNotNone(page1.data["next"])
        self.assertEqual(len(page2.data["results"]), 5)
        self.assertIsNotNone(page2.data["previous"])

    def test_approve_direct_manager_updates_balance_and_creates_history(self):
        leave_req = self._make_request(
            start_date=MON_DEC_07, end_date=TUE_DEC_08, total_days=2
        )
        res = self._post_decision(
            self.manager, self._approve_url(leave_req.pk), {"comment": "  Enjoy  "}
        )

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["status"], LeaveStatus.APPROVED)
        self.paid_balance.refresh_from_db()
        self.assertEqual(self.paid_balance.used_days, 6)
        history = ApprovalHistory.objects.get(leave_request=leave_req)
        self.assertEqual(
            (history.action, history.approver_id, history.comment),
            (ApprovalAction.APPROVED, self.manager.pk, "Enjoy"),
        )

    def test_reject_direct_manager_saves_comment_without_changing_balance(self):
        leave_req = self._make_request(
            start_date=MON_DEC_07, end_date=TUE_DEC_08, total_days=2
        )
        res = self._post_decision(
            self.manager,
            self._reject_url(leave_req.pk),
            {"comment": "  Release freeze  "},
        )

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["status"], LeaveStatus.REJECTED)
        self.paid_balance.refresh_from_db()
        self.assertEqual(self.paid_balance.used_days, 4)
        history = ApprovalHistory.objects.get(leave_request=leave_req)
        self.assertEqual(
            (history.action, history.approver_id, history.comment),
            (ApprovalAction.REJECTED, self.manager.pk, "Release freeze"),
        )

    def test_reject_missing_or_blank_comment_returns_400(self):
        leave_req = self._make_request()
        for payload in ({}, {"comment": "   "}):
            res = self._post_decision(
                self.manager, self._reject_url(leave_req.pk), payload
            )
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("comment", res.data)

        leave_req.refresh_from_db()
        self.assertEqual(leave_req.status, LeaveStatus.PENDING)
        self.assertEqual(
            ApprovalHistory.objects.filter(leave_request=leave_req).count(), 0
        )

    def test_comment_length_500_succeeds_and_501_returns_400_on_approve_and_reject(
        self,
    ):
        leave_req = self._make_request()
        too_long = {"comment": "x" * 501}

        for url in (self._reject_url(leave_req.pk), self._approve_url(leave_req.pk)):
            res = self._post_decision(self.manager, url, too_long)
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("comment", res.data)

        leave_req.refresh_from_db()
        self.assertEqual(leave_req.status, LeaveStatus.PENDING)
        self.assertEqual(
            ApprovalHistory.objects.filter(leave_request=leave_req).count(), 0
        )

        res_500 = self._post_decision(
            self.manager, self._reject_url(leave_req.pk), {"comment": "x" * 500}
        )
        self.assertEqual(res_500.status_code, status.HTTP_200_OK)

    def test_own_request_returns_400_for_employee_manager_hr_director_and_admin(self):
        for actor in (self.employee, self.manager, self.hr_director, self.admin):
            own_req = self._make_request(
                applicant=actor,
                start_date=MON_DEC_07,
                end_date=MON_DEC_07,
                total_days=1,
            )
            for url, payload in (
                (self._approve_url(own_req.pk), {}),
                (self._reject_url(own_req.pk), {"comment": "No"}),
            ):
                res = self._post_decision(actor, url, payload)
                self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertEqual(res.data["detail"], ERR_OWN_REQUEST)

    def test_non_approver_and_other_team_manager_return_404_on_approve_and_reject(self):
        leave_req = self._make_request(self.employee)
        for actor in (self.peer_report, self.other_manager):
            self.assertEqual(
                self._post_decision(actor, self._approve_url(leave_req.pk)).status_code,
                status.HTTP_404_NOT_FOUND,
            )
            self.assertEqual(
                self._post_decision(
                    actor, self._reject_url(leave_req.pk), {"comment": "No"}
                ).status_code,
                status.HTTP_404_NOT_FOUND,
            )

    def test_hr_director_and_admin_return_404_when_active_direct_manager_present(self):
        leave_req = self._make_request(self.employee)
        for actor in (self.hr_director, self.admin):
            res_approve = self._post_decision(actor, self._approve_url(leave_req.pk))
            res_reject = self._post_decision(
                actor, self._reject_url(leave_req.pk), {"comment": "Override"}
            )
            self.assertEqual(res_approve.status_code, status.HTTP_404_NOT_FOUND)
            self.assertEqual(res_reject.status_code, status.HTTP_404_NOT_FOUND)

    def test_admin_approves_when_direct_manager_inactive_records_admin_in_history(self):
        self.manager.is_active = False
        self.manager.save(update_fields=["is_active"])
        req_to_approve = self._make_request(
            self.employee, start_date=MON_DEC_07, end_date=MON_DEC_07, total_days=1
        )
        req_to_reject = self._make_request(
            self.employee, start_date=TUE_DEC_08, end_date=TUE_DEC_08, total_days=1
        )

        res_app = self._post_decision(
            self.admin,
            self._approve_url(req_to_approve.pk),
            {"comment": "Mgr inactive"},
        )
        res_rej = self._post_decision(
            self.admin,
            self._reject_url(req_to_reject.pk),
            {"comment": "Mgr inactive reject"},
        )

        self.assertEqual(res_app.status_code, status.HTTP_200_OK)
        self.assertEqual(res_rej.status_code, status.HTTP_200_OK)
        self.assertEqual(
            ApprovalHistory.objects.get(leave_request=req_to_approve).approver_id,
            self.admin.pk,
        )
        self.assertEqual(
            ApprovalHistory.objects.get(leave_request=req_to_reject).approver_id,
            self.admin.pk,
        )

    def test_no_manager_employee_approved_by_hr_director_and_admin(self):
        req_hr = self._make_request(
            self.unmanaged,
            self.unpaid,
            start_date=MON_DEC_07,
            end_date=MON_DEC_07,
            total_days=1,
        )
        req_adm = self._make_request(
            self.unmanaged,
            self.unpaid,
            start_date=TUE_DEC_08,
            end_date=TUE_DEC_08,
            total_days=1,
        )

        self.assertEqual(
            self._post_decision(self.manager, self._approve_url(req_hr.pk)).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self._post_decision(
                self.hr_director, self._approve_url(req_hr.pk)
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self._post_decision(self.admin, self._approve_url(req_adm.pk)).status_code,
            status.HTTP_200_OK,
        )

    def test_approve_twice_and_reject_after_approve_return_400(self):
        leave_req = self._make_request(
            start_date=MON_DEC_07, end_date=TUE_DEC_08, total_days=2
        )
        self.assertEqual(
            self._post_decision(
                self.manager, self._approve_url(leave_req.pk)
            ).status_code,
            status.HTTP_200_OK,
        )

        res_twice = self._post_decision(self.manager, self._approve_url(leave_req.pk))
        res_reject = self._post_decision(
            self.manager, self._reject_url(leave_req.pk), {"comment": "Too late"}
        )
        self.assertEqual(res_twice.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res_reject.status_code, status.HTTP_400_BAD_REQUEST)
        self.paid_balance.refresh_from_db()
        self.assertEqual(self.paid_balance.used_days, 6)
        self.assertEqual(
            ApprovalHistory.objects.filter(leave_request=leave_req).count(), 1
        )

    def test_approve_and_reject_cancelled_request_return_400(self):
        cancelled = self._make_request(status_val=LeaveStatus.CANCELLED)
        self.assertEqual(
            self._post_decision(
                self.manager, self._approve_url(cancelled.pk)
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self._post_decision(
                self.manager, self._reject_url(cancelled.pk), {"comment": "No"}
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_approve_unpaid_leave_without_balance_row_succeeds(self):
        unpaid_req = self._make_request(
            self.employee,
            self.unpaid,
            start_date=MON_DEC_07,
            end_date=TUE_DEC_08,
            total_days=2,
        )
        res = self._post_decision(self.manager, self._approve_url(unpaid_req.pk))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["status"], LeaveStatus.APPROVED)

    def test_approve_balance_required_without_balance_row_returns_400(self):
        sick_req = self._make_request(
            self.employee,
            self.sick,
            start_date=MON_DEC_07,
            end_date=TUE_DEC_08,
            total_days=2,
        )
        res = self._post_decision(self.manager, self._approve_url(sick_req.pk))

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", res.data)
        sick_req.refresh_from_db()
        self.paid_balance.refresh_from_db()
        self.assertEqual(sick_req.status, LeaveStatus.PENDING)
        self.assertEqual(self.paid_balance.used_days, 4)
        self.assertEqual(
            ApprovalHistory.objects.filter(leave_request=sick_req).count(), 0
        )

    def test_approve_balance_changed_since_submission_returns_400_and_rolls_back(self):
        leave_req = self._make_request(
            start_date=MON_DEC_07, end_date=FRI_DEC_11, total_days=5
        )
        self.paid_balance.total_days = 7  # used=4 -> only 3 remaining
        self.paid_balance.save(update_fields=["total_days"])

        res = self._post_decision(self.manager, self._approve_url(leave_req.pk))
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        leave_req.refresh_from_db()
        self.paid_balance.refresh_from_db()
        self.assertEqual(leave_req.status, LeaveStatus.PENDING)
        self.assertEqual(self.paid_balance.used_days, 4)
        self.assertEqual(
            ApprovalHistory.objects.filter(leave_request=leave_req).count(), 0
        )

    def test_approve_overlapping_orm_approved_request_returns_400_and_rolls_back(self):
        pending_req = self._make_request(
            start_date=MON_DEC_07, end_date=FRI_DEC_11, total_days=5
        )
        self._make_request(
            start_date=WED_DEC_09,
            end_date=WED_DEC_09,
            total_days=1,
            status_val=LeaveStatus.APPROVED,
        )

        res = self._post_decision(self.manager, self._approve_url(pending_req.pk))
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        pending_req.refresh_from_db()
        self.paid_balance.refresh_from_db()
        self.assertEqual(pending_req.status, LeaveStatus.PENDING)
        self.assertEqual(self.paid_balance.used_days, 4)
        self.assertEqual(
            ApprovalHistory.objects.filter(leave_request=pending_req).count(), 0
        )

    def test_approve_holiday_added_after_submission_recomputes_total_days_and_used_days(
        self,
    ):
        leave_req = self._make_request(
            start_date=MON_DEC_07, end_date=FRI_DEC_11, total_days=5
        )
        Holiday.objects.create(name="Midweek Festival", holiday_date=WED_DEC_09)

        res = self._post_decision(self.manager, self._approve_url(leave_req.pk))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["total_days"], 4)
        leave_req.refresh_from_db()
        self.paid_balance.refresh_from_db()
        self.assertEqual(leave_req.total_days, 4)
        self.assertEqual(self.paid_balance.used_days, 8)

    def test_approve_holiday_covering_entire_range_returns_400_zero_working_days(self):
        leave_req = self._make_request(
            start_date=WED_DEC_09, end_date=WED_DEC_09, total_days=1
        )
        Holiday.objects.create(name="Full Range Holiday", holiday_date=WED_DEC_09)

        res = self._post_decision(self.manager, self._approve_url(leave_req.pk))
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res.data["detail"], ERR_NO_WORKING_DAYS)
        leave_req.refresh_from_db()
        self.paid_balance.refresh_from_db()
        self.assertEqual(leave_req.status, LeaveStatus.PENDING)
        self.assertEqual(self.paid_balance.used_days, 4)
        self.assertEqual(
            ApprovalHistory.objects.filter(leave_request=leave_req).count(), 0
        )

    def test_approve_past_start_date_succeeds(self):
        leave_req = self._make_request(
            start_date=MON_DEC_07, end_date=TUE_DEC_08, total_days=2
        )
        res = self._post_decision(
            self.manager, self._approve_url(leave_req.pk), today=TUE_DEC_15
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["status"], LeaveStatus.APPROVED)

    def test_inactive_applicant_approve_returns_400(self):
        leave_req = self._make_request(
            start_date=MON_DEC_07, end_date=TUE_DEC_08, total_days=2
        )
        self.employee.is_active = False
        self.employee.save(update_fields=["is_active"])

        res = self._post_decision(self.manager, self._approve_url(leave_req.pk))
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        leave_req.refresh_from_db()
        self.paid_balance.refresh_from_db()
        self.assertEqual(leave_req.status, LeaveStatus.PENDING)
        self.assertEqual(self.paid_balance.used_days, 4)
        self.assertEqual(
            ApprovalHistory.objects.filter(leave_request=leave_req).count(), 0
        )

    def test_inactive_applicant_shows_in_pending_and_reject_succeeds(self):
        leave_req = self._make_request(
            start_date=MON_DEC_07, end_date=TUE_DEC_08, total_days=2
        )
        self.employee.is_active = False
        self.employee.save(update_fields=["is_active"])

        self.client.force_authenticate(user=self.manager)
        pending_res = self.client.get(PENDING_URL)
        self.assertEqual([r["id"] for r in pending_res.data["results"]], [leave_req.pk])

        reject_res = self._post_decision(
            self.manager, self._reject_url(leave_req.pk), {"comment": "Deactivated"}
        )
        self.assertEqual(reject_res.status_code, status.HTTP_200_OK)
        self.assertEqual(reject_res.data["status"], LeaveStatus.REJECTED)
        self.paid_balance.refresh_from_db()
        self.assertEqual(self.paid_balance.used_days, 4)

    def test_manager_change_before_lock_returns_404_without_mutating_state(self):
        leave_req = self._make_request(
            start_date=MON_DEC_07, end_date=TUE_DEC_08, total_days=2
        )
        calls = []

        def swap_manager_after_pass_1(approver, target_req):
            allowed = can_approver_decide_request(approver, target_req)
            calls.append(allowed)
            if len(calls) == 1:
                Employee.objects.filter(pk=self.employee.pk).update(
                    manager=self.other_manager
                )
            return allowed

        with patch(
            "approvals.services.can_approver_decide_request",
            side_effect=swap_manager_after_pass_1,
        ):
            res = self._post_decision(self.manager, self._approve_url(leave_req.pk))

        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(calls, [True, False])
        leave_req.refresh_from_db()
        self.paid_balance.refresh_from_db()
        self.assertEqual(leave_req.status, LeaveStatus.PENDING)
        self.assertEqual(self.paid_balance.used_days, 4)
        self.assertEqual(
            ApprovalHistory.objects.filter(leave_request=leave_req).count(), 0
        )

    def test_approve_lock_order_queries_employee_then_leave_request_then_leave_balance(
        self,
    ):
        leave_req = self._make_request(
            start_date=MON_DEC_07, end_date=TUE_DEC_08, total_days=2
        )
        with CaptureQueriesContext(connection) as queries:
            res = self._post_decision(self.manager, self._approve_url(leave_req.pk))

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        # Note: query-order check verifies lock order on this path; it does not prove deadlock freedom.
        for_update_tables = []
        for query in queries:
            sql = query["sql"]
            if "FOR UPDATE" not in sql:
                continue
            for table in (
                "accounts_employee",
                "leaves_leaverequest",
                "leaves_leavebalance",
            ):
                if f'"{table}"' in sql:
                    for_update_tables.append(table)
                    break

        self.assertEqual(
            for_update_tables,
            ["accounts_employee", "leaves_leaverequest", "leaves_leavebalance"],
        )

    def test_preview_approver_is_eligible_under_helper(self):
        # Preview names one approver (HR Director first, then Admin); helper allows any active HR Director/Admin.
        req_active = self._make_request(
            self.employee, start_date=MON_DEC_07, end_date=MON_DEC_07, total_days=1
        )
        self.assertEqual(
            get_preview_approver(self.employee), format_employee_name(self.manager)
        )
        self.assertTrue(can_approver_decide_request(self.manager, req_active))

        self.other_manager.is_active = False
        self.other_manager.save(update_fields=["is_active"])
        req_inactive = self._make_request(
            self.other_report, start_date=TUE_DEC_08, end_date=TUE_DEC_08, total_days=1
        )
        self.assertEqual(
            get_preview_approver(self.other_report),
            format_employee_name(self.hr_director),
        )
        self.assertTrue(can_approver_decide_request(self.hr_director, req_inactive))

        self.hr_director.is_active = False
        self.hr_director.save(update_fields=["is_active"])
        req_no_mgr = self._make_request(
            self.unmanaged, start_date=WED_DEC_09, end_date=WED_DEC_09, total_days=1
        )
        self.assertEqual(
            get_preview_approver(self.unmanaged), format_employee_name(self.admin)
        )
        self.assertTrue(can_approver_decide_request(self.admin, req_no_mgr))
