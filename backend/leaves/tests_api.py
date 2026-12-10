from datetime import date
from unittest.mock import patch

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import Employee, EmployeeRole
from approvals.models import ApprovalAction, ApprovalHistory
from departments.models import Department
from holidays.models import Holiday
from leaves.models import LeaveBalance, LeaveRequest, LeaveStatus, LeaveType
from notifications.models import Notification

TEST_PASSWORD = "throwaway-test-password-123"

# Fixed reference dates (weekdays verified in Python before authoring).
JOIN_DATE = date(2024, 1, 1)  # Monday
SAT_DEC_05 = date(2026, 12, 5)  # Saturday
SUN_DEC_06 = date(2026, 12, 6)  # Sunday
MON_DEC_07 = date(2026, 12, 7)  # Monday
TUE_DEC_08 = date(2026, 12, 8)  # Tuesday
WED_DEC_09 = date(2026, 12, 9)  # Wednesday
THU_DEC_10 = date(2026, 12, 10)  # Thursday
FRI_DEC_11 = date(2026, 12, 11)  # Friday
SAT_DEC_12 = date(2026, 12, 12)  # Saturday
SUN_DEC_13 = date(2026, 12, 13)  # Sunday
MON_DEC_14 = date(2026, 12, 14)  # Monday
TUE_DEC_15 = date(2026, 12, 15)  # Tuesday
THU_DEC_31 = date(2026, 12, 31)  # Thursday
SAT_JAN_02 = date(2027, 1, 2)  # Saturday
MON_JAN_04 = date(2027, 1, 4)  # Monday
FRI_JAN_08 = date(2027, 1, 8)  # Friday


class LeaveRequestAPITests(APITestCase):
    """Integration tests for Phase 4 leave apply, list, detail, cancel, and preview APIs."""

    def setUp(self):
        self.client = APIClient()
        self.department = Department.objects.create(name="Engineering")
        self.hr_department = Department.objects.create(name="HR")

        self.manager = Employee.objects.create_user(
            email="lead.api@example.com",
            password=TEST_PASSWORD,
            first_name="Vikram",
            last_name="Rao",
            employee_code="EMP501",
            role=EmployeeRole.TEAM_LEAD,
            department=self.department,
            join_date=JOIN_DATE,
        )
        self.employee = Employee.objects.create_user(
            email="employee.api@example.com",
            password=TEST_PASSWORD,
            first_name="Ananya",
            last_name="Iyer",
            employee_code="EMP502",
            role=EmployeeRole.EMPLOYEE,
            department=self.department,
            manager=self.manager,
            join_date=JOIN_DATE,
        )
        self.other_employee = Employee.objects.create_user(
            email="peer.api@example.com",
            password=TEST_PASSWORD,
            first_name="Karan",
            last_name="Mehta",
            employee_code="EMP503",
            role=EmployeeRole.EMPLOYEE,
            department=self.department,
            manager=self.manager,
            join_date=JOIN_DATE,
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
        self.paid_balance_2027 = LeaveBalance.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            year=2027,
            total_days=20,
            used_days=1,
        )

        self.requests_url = "/api/v1/leaves/requests/"
        self.preview_url = "/api/v1/leaves/requests/preview/"
        self.balances_url = "/api/v1/leaves/balances/"
        self.types_url = "/api/v1/leaves/types/"

    def _detail_url(self, pk):
        return f"/api/v1/leaves/requests/{pk}/"

    def _cancel_url(self, pk):
        return f"/api/v1/leaves/requests/{pk}/cancel/"

    def test_create_leave_request_valid_computes_days_and_updates_pending_balance(self):
        self.client.force_authenticate(user=self.employee)
        with patch("leaves.request_services.get_current_date", return_value=MON_DEC_07):
            create_res = self.client.post(
                self.requests_url,
                {
                    "leave_type": self.paid.pk,
                    "start_date": "2026-12-07",
                    "end_date": "2026-12-11",
                    "reason": "Year-end vacation",
                },
                format="json",
            )
            balances_res = self.client.get(self.balances_url)

        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            set(create_res.data.keys()),
            {
                "id",
                "employee",
                "leave_type",
                "start_date",
                "end_date",
                "total_days",
                "reason",
                "status",
                "created_at",
                "updated_at",
            },
        )
        self.assertEqual(
            set(create_res.data["employee"].keys()), {"id", "name", "employee_code"}
        )
        self.assertEqual(
            set(create_res.data["leave_type"].keys()),
            {"id", "name", "requires_balance"},
        )
        self.assertEqual(create_res.data["employee"]["id"], self.employee.pk)
        self.assertEqual(create_res.data["total_days"], 5)
        self.assertEqual(create_res.data["status"], LeaveStatus.PENDING)

        self.assertEqual(balances_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(balances_res.data), 1)
        self.assertEqual(balances_res.data[0]["pending"], 5)
        self.assertEqual(balances_res.data[0]["available"], 11)

    def test_create_leave_request_ignores_client_employee_status_and_total_days(self):
        self.client.force_authenticate(user=self.employee)
        with patch("leaves.request_services.get_current_date", return_value=MON_DEC_07):
            res = self.client.post(
                self.requests_url,
                {
                    "leave_type": self.paid.pk,
                    "start_date": "2026-12-07",
                    "end_date": "2026-12-11",
                    "reason": "Override attempt",
                    "employee": self.other_employee.pk,
                    "status": LeaveStatus.APPROVED,
                    "total_days": 1,
                },
                format="json",
            )

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        created = LeaveRequest.objects.get(pk=res.data["id"])
        self.assertEqual(created.employee_id, self.employee.pk)
        self.assertEqual(created.status, LeaveStatus.PENDING)
        self.assertEqual(created.total_days, 5)

    def test_create_leave_request_reason_required_and_1000_char_cap(self):
        self.client.force_authenticate(user=self.employee)
        base_payload = {
            "leave_type": self.paid.pk,
            "start_date": "2026-12-07",
            "end_date": "2026-12-07",
        }
        with patch("leaves.request_services.get_current_date", return_value=MON_DEC_07):
            missing = self.client.post(self.requests_url, base_payload, format="json")
            blank = self.client.post(
                self.requests_url, {**base_payload, "reason": "   "}, format="json"
            )
            too_long = self.client.post(
                self.requests_url,
                {**base_payload, "reason": "x" * 1001},
                format="json",
            )
            at_cap = self.client.post(
                self.requests_url,
                {**base_payload, "reason": "x" * 1000},
                format="json",
            )

        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("reason", missing.data)
        self.assertEqual(blank.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("reason", blank.data)
        self.assertEqual(too_long.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("reason", too_long.data)
        self.assertEqual(at_cap.status_code, status.HTTP_201_CREATED)

    def test_create_leave_request_rejects_bad_and_rule_invalid_dates(self):
        Holiday.objects.create(name="Midweek Break", holiday_date=WED_DEC_09)
        self.client.force_authenticate(user=self.employee)
        with patch("leaves.request_services.get_current_date", return_value=MON_DEC_07):
            bad_format = self.client.post(
                self.requests_url,
                {
                    "leave_type": self.paid.pk,
                    "start_date": "not-a-date",
                    "end_date": "2026-12-09",
                    "reason": "Bad format",
                },
                format="json",
            )
            unknown_type = self.client.post(
                self.requests_url,
                {
                    "leave_type": 99999,
                    "start_date": "2026-12-07",
                    "end_date": "2026-12-08",
                    "reason": "Unknown type",
                },
                format="json",
            )
            start_after_end = self.client.post(
                self.requests_url,
                {
                    "leave_type": self.paid.pk,
                    "start_date": "2026-12-10",
                    "end_date": "2026-12-08",
                    "reason": "Reversed dates",
                },
                format="json",
            )
            past_start = self.client.post(
                self.requests_url,
                {
                    "leave_type": self.paid.pk,
                    "start_date": "2026-12-05",
                    "end_date": "2026-12-07",
                    "reason": "Past start",
                },
                format="json",
            )
            year_cross = self.client.post(
                self.requests_url,
                {
                    "leave_type": self.paid.pk,
                    "start_date": "2026-12-31",
                    "end_date": "2027-01-02",
                    "reason": "Cross year",
                },
                format="json",
            )
            weekend_only = self.client.post(
                self.requests_url,
                {
                    "leave_type": self.paid.pk,
                    "start_date": "2026-12-12",
                    "end_date": "2026-12-13",
                    "reason": "Weekend",
                },
                format="json",
            )
            holiday_only = self.client.post(
                self.requests_url,
                {
                    "leave_type": self.paid.pk,
                    "start_date": "2026-12-09",
                    "end_date": "2026-12-09",
                    "reason": "Holiday",
                },
                format="json",
            )

        self.assertEqual(bad_format.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("start_date", bad_format.data)
        self.assertEqual(unknown_type.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("leave_type", unknown_type.data)
        for res in (
            start_after_end,
            past_start,
            year_cross,
            weekend_only,
            holiday_only,
        ):
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("detail", res.data)

    def test_create_leave_request_overlap_and_create_then_revalidate(self):
        self.client.force_authenticate(user=self.employee)
        with patch("leaves.request_services.get_current_date", return_value=MON_DEC_07):
            first = self.client.post(
                self.requests_url,
                {
                    "leave_type": self.paid.pk,
                    "start_date": "2026-12-07",
                    "end_date": "2026-12-09",
                    "reason": "First request",
                },
                format="json",
            )
            overlap = self.client.post(
                self.requests_url,
                {
                    "leave_type": self.unpaid.pk,
                    "start_date": "2026-12-09",
                    "end_date": "2026-12-10",
                    "reason": "Touching overlap",
                },
                format="json",
            )
            # Exhaust remaining Paid balance (16 - 3 = 13 available) using two requests.
            second = self.client.post(
                self.requests_url,
                {
                    "leave_type": self.paid.pk,
                    "start_date": "2026-12-10",
                    "end_date": "2026-12-11",
                    "reason": "Back to back",
                },
                format="json",
            )
            # Reserve 11 pending days so 0 days remain.
            LeaveRequest.objects.create(
                employee=self.employee,
                leave_type=self.paid,
                start_date=TUE_DEC_15,
                end_date=THU_DEC_31,
                total_days=11,
                reason="Pending reserve",
                status=LeaveStatus.PENDING,
            )
            exhausted = self.client.post(
                self.requests_url,
                {
                    "leave_type": self.paid.pk,
                    "start_date": "2026-12-14",
                    "end_date": "2026-12-14",
                    "reason": "Insufficient after earlier creates",
                },
                format="json",
            )

        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(overlap.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", overlap.data)
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        self.assertEqual(exhausted.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Insufficient", exhausted.data["detail"])

    def test_create_leave_request_insufficient_balance_and_unpaid_without_balance_row(
        self,
    ):
        self.paid_balance.used_days = 19
        self.paid_balance.save(update_fields=["used_days"])

        self.client.force_authenticate(user=self.employee)
        with patch("leaves.request_services.get_current_date", return_value=MON_DEC_07):
            short_paid = self.client.post(
                self.requests_url,
                {
                    "leave_type": self.paid.pk,
                    "start_date": "2026-12-07",
                    "end_date": "2026-12-08",
                    "reason": "Needs 2 days",
                },
                format="json",
            )
            unpaid_ok = self.client.post(
                self.requests_url,
                {
                    "leave_type": self.unpaid.pk,
                    "start_date": "2026-12-07",
                    "end_date": "2026-12-08",
                    "reason": "Unpaid trip",
                },
                format="json",
            )

        self.assertEqual(short_paid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", short_paid.data)
        self.assertEqual(unpaid_ok.status_code, status.HTTP_201_CREATED)
        self.assertEqual(unpaid_ok.data["total_days"], 2)

    def test_list_requests_owner_isolation_ordering_status_filter_and_pagination(self):
        LeaveRequest.objects.create(
            employee=self.other_employee,
            leave_type=self.paid,
            start_date=MON_DEC_07,
            end_date=MON_DEC_07,
            total_days=1,
            reason="Other user",
            status=LeaveStatus.PENDING,
        )
        r1 = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_DEC_07,
            end_date=MON_DEC_07,
            total_days=1,
            reason="First",
            status=LeaveStatus.PENDING,
        )
        r2 = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=TUE_DEC_08,
            end_date=TUE_DEC_08,
            total_days=1,
            reason="Second",
            status=LeaveStatus.APPROVED,
        )
        r3 = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=WED_DEC_09,
            end_date=WED_DEC_09,
            total_days=1,
            reason="Third",
            status=LeaveStatus.PENDING,
        )

        self.client.force_authenticate(user=self.employee)
        list_res = self.client.get(self.requests_url, {"page": 1, "page_size": 2})
        filtered_res = self.client.get(
            self.requests_url, {"status": LeaveStatus.APPROVED}
        )
        bad_filter_res = self.client.get(self.requests_url, {"status": "Bogus"})

        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertEqual(
            set(list_res.data.keys()), {"count", "next", "previous", "results"}
        )
        self.assertEqual(list_res.data["count"], 3)
        self.assertIsNotNone(list_res.data["next"])
        self.assertEqual(
            [item["id"] for item in list_res.data["results"]], [r3.pk, r2.pk]
        )
        self.assertNotIn(r1.pk, [item["id"] for item in list_res.data["results"]])

        self.assertEqual(filtered_res.status_code, status.HTTP_200_OK)
        self.assertEqual(filtered_res.data["count"], 1)
        self.assertEqual(filtered_res.data["results"][0]["id"], r2.pk)

        self.assertEqual(bad_filter_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("status", bad_filter_res.data)

    def test_detail_request_owner_and_other_employee_returns_404(self):
        own_req = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_DEC_07,
            end_date=TUE_DEC_08,
            total_days=2,
            reason="Mine",
            status=LeaveStatus.PENDING,
        )
        other_req = LeaveRequest.objects.create(
            employee=self.other_employee,
            leave_type=self.paid,
            start_date=MON_DEC_07,
            end_date=TUE_DEC_08,
            total_days=2,
            reason="Theirs",
            status=LeaveStatus.PENDING,
        )

        self.client.force_authenticate(user=self.employee)
        own_res = self.client.get(self._detail_url(own_req.pk))
        other_res = self.client.get(self._detail_url(other_req.pk))
        missing_res = self.client.get(self._detail_url(99999))

        self.assertEqual(own_res.status_code, status.HTTP_200_OK)
        self.assertEqual(own_res.data["id"], own_req.pk)
        self.assertIn("approval_history", own_res.data)
        self.assertEqual(other_res.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(missing_res.status_code, status.HTTP_404_NOT_FOUND)

    def test_cancel_pending_and_comment_500_char_cap(self):
        pending_req = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_DEC_07,
            end_date=TUE_DEC_08,
            total_days=2,
            reason="Change of plan",
            status=LeaveStatus.PENDING,
        )

        self.client.force_authenticate(user=self.employee)
        with patch("leaves.request_services.get_current_date", return_value=MON_DEC_07):
            too_long = self.client.post(
                self._cancel_url(pending_req.pk),
                {"comment": "c" * 501},
                format="json",
            )
            ok_res = self.client.post(
                self._cancel_url(pending_req.pk),
                {"comment": "c" * 500},
                format="json",
            )

        self.assertEqual(too_long.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("comment", too_long.data)

        self.assertEqual(ok_res.status_code, status.HTTP_200_OK)
        self.assertEqual(
            set(ok_res.data.keys()),
            {
                "id",
                "employee",
                "leave_type",
                "start_date",
                "end_date",
                "total_days",
                "reason",
                "status",
                "created_at",
                "updated_at",
                "approval_history",
            },
        )
        self.assertEqual(ok_res.data["status"], LeaveStatus.CANCELLED)
        self.assertEqual(len(ok_res.data["approval_history"]), 1)
        history_item = ok_res.data["approval_history"][0]
        self.assertEqual(history_item["action"], ApprovalAction.CANCELLED)
        self.assertEqual(history_item["approver"]["id"], self.employee.pk)
        self.assertEqual(len(history_item["comment"]), 500)

    def test_cancel_approved_before_start_restores_balance_and_creates_history(self):
        self.paid_balance.used_days = 7
        self.paid_balance.save(update_fields=["used_days"])

        approved_paid = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=TUE_DEC_08,
            end_date=THU_DEC_10,
            total_days=3,
            reason="Trip",
            status=LeaveStatus.APPROVED,
        )
        approved_unpaid = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.unpaid,
            start_date=FRI_DEC_11,
            end_date=FRI_DEC_11,
            total_days=1,
            reason="Unpaid day",
            status=LeaveStatus.APPROVED,
        )

        self.client.force_authenticate(user=self.employee)
        with patch("leaves.request_services.get_current_date", return_value=MON_DEC_07):
            res_paid = self.client.post(
                self._cancel_url(approved_paid.pk),
                {"comment": "Plans moved"},
                format="json",
            )
            res_unpaid = self.client.post(
                self._cancel_url(approved_unpaid.pk),
                {},
                format="json",
            )

        self.assertEqual(res_paid.status_code, status.HTTP_200_OK)
        self.assertEqual(res_paid.data["status"], LeaveStatus.CANCELLED)
        self.paid_balance.refresh_from_db()
        self.assertEqual(self.paid_balance.used_days, 4)
        self.assertEqual(
            ApprovalHistory.objects.filter(
                leave_request=approved_paid, action=ApprovalAction.CANCELLED
            ).count(),
            1,
        )

        self.assertEqual(res_unpaid.status_code, status.HTTP_200_OK)
        self.assertEqual(res_unpaid.data["status"], LeaveStatus.CANCELLED)

    def test_cancel_approved_on_or_after_start_and_other_statuses_return_400(self):
        approved_req = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_DEC_07,
            end_date=TUE_DEC_08,
            total_days=2,
            reason="Started",
            status=LeaveStatus.APPROVED,
        )
        rejected_req = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=THU_DEC_10,
            end_date=FRI_DEC_11,
            total_days=2,
            reason="Denied",
            status=LeaveStatus.REJECTED,
        )
        cancelled_req = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_DEC_14,
            end_date=TUE_DEC_15,
            total_days=2,
            reason="Already cancelled",
            status=LeaveStatus.CANCELLED,
        )

        self.client.force_authenticate(user=self.employee)
        with patch("leaves.request_services.get_current_date", return_value=MON_DEC_07):
            on_start = self.client.post(
                self._cancel_url(approved_req.pk), format="json"
            )
        with patch("leaves.request_services.get_current_date", return_value=TUE_DEC_08):
            after_start = self.client.post(
                self._cancel_url(approved_req.pk), format="json"
            )
            rejected_res = self.client.post(
                self._cancel_url(rejected_req.pk), format="json"
            )
            cancelled_res = self.client.post(
                self._cancel_url(cancelled_req.pk), format="json"
            )

        for res in (on_start, after_start, rejected_res, cancelled_res):
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("detail", res.data)

    def test_cancel_approved_missing_balance_or_negative_used_days_rolls_back(self):
        # Missing balance row for Sick leave (employee has no Sick LeaveBalance row).
        sick_approved = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.sick,
            start_date=TUE_DEC_08,
            end_date=TUE_DEC_08,
            total_days=1,
            reason="Medical",
            status=LeaveStatus.APPROVED,
        )
        # Paid balance has used_days=4, while approved request has total_days=5.
        paid_over_used = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=WED_DEC_09,
            end_date=FRI_DEC_11,
            total_days=5,
            reason="Would underflow used_days",
            status=LeaveStatus.APPROVED,
        )

        self.client.force_authenticate(user=self.employee)
        with patch("leaves.request_services.get_current_date", return_value=MON_DEC_07):
            missing_bal_res = self.client.post(
                self._cancel_url(sick_approved.pk), format="json"
            )
            underflow_res = self.client.post(
                self._cancel_url(paid_over_used.pk), format="json"
            )

        self.assertEqual(missing_bal_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", missing_bal_res.data)
        sick_approved.refresh_from_db()
        self.assertEqual(sick_approved.status, LeaveStatus.APPROVED)
        self.assertEqual(
            ApprovalHistory.objects.filter(leave_request=sick_approved).count(), 0
        )

        self.assertEqual(underflow_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", underflow_res.data)
        paid_over_used.refresh_from_db()
        self.paid_balance.refresh_from_db()
        self.assertEqual(paid_over_used.status, LeaveStatus.APPROVED)
        self.assertEqual(self.paid_balance.used_days, 4)
        self.assertEqual(
            ApprovalHistory.objects.filter(leave_request=paid_over_used).count(), 0
        )

    def test_preview_valid_invalid_unpaid_and_approver_fallbacks(self):
        self.client.force_authenticate(user=self.employee)
        with patch("leaves.request_services.get_current_date", return_value=MON_DEC_07):
            valid_res = self.client.post(
                self.preview_url,
                {
                    "leave_type": self.paid.pk,
                    "start_date": "2026-12-07",
                    "end_date": "2026-12-11",
                },
                format="json",
            )
            invalid_res = self.client.post(
                self.preview_url,
                {
                    "leave_type": self.paid.pk,
                    "start_date": "2026-12-12",
                    "end_date": "2026-12-13",
                },
                format="json",
            )
            unpaid_res = self.client.post(
                self.preview_url,
                {
                    "leave_type": self.unpaid.pk,
                    "start_date": "2026-12-07",
                    "end_date": "2026-12-08",
                },
                format="json",
            )

        self.assertEqual(valid_res.status_code, status.HTTP_200_OK)
        self.assertEqual(
            set(valid_res.data.keys()),
            {
                "working_days",
                "balance_now",
                "balance_after",
                "approver",
                "valid",
                "message",
            },
        )
        self.assertEqual(valid_res.data["working_days"], 5)
        self.assertEqual(valid_res.data["balance_now"], 16)
        self.assertEqual(valid_res.data["balance_after"], 11)
        self.assertEqual(valid_res.data["approver"], "Vikram Rao")
        self.assertTrue(valid_res.data["valid"])
        self.assertIsNone(valid_res.data["message"])

        self.assertEqual(invalid_res.status_code, status.HTTP_200_OK)
        self.assertEqual(invalid_res.data["working_days"], 0)
        self.assertEqual(invalid_res.data["balance_now"], 16)
        self.assertIsNone(invalid_res.data["balance_after"])
        self.assertFalse(invalid_res.data["valid"])
        self.assertIsNotNone(invalid_res.data["message"])

        self.assertEqual(unpaid_res.status_code, status.HTTP_200_OK)
        self.assertTrue(unpaid_res.data["valid"])
        self.assertIsNone(unpaid_res.data["balance_now"])
        self.assertIsNone(unpaid_res.data["balance_after"])
        self.assertEqual(LeaveRequest.objects.count(), 0)

        # Fallback: deactivated manager -> HR Director preferred over Admin -> Admin -> None.
        self.manager.is_active = False
        self.manager.save(update_fields=["is_active"])
        with patch("leaves.request_services.get_current_date", return_value=MON_DEC_07):
            no_fallback = self.client.post(
                self.preview_url,
                {
                    "leave_type": self.paid.pk,
                    "start_date": "2026-12-07",
                    "end_date": "2026-12-08",
                },
                format="json",
            )
            admin = Employee.objects.create_user(
                email="admin.api@example.com",
                password=TEST_PASSWORD,
                first_name="System",
                last_name="Admin",
                employee_code="EMP504",
                role=EmployeeRole.ADMIN,
                department=self.hr_department,
                join_date=JOIN_DATE,
            )
            admin_fallback = self.client.post(
                self.preview_url,
                {
                    "leave_type": self.paid.pk,
                    "start_date": "2026-12-07",
                    "end_date": "2026-12-08",
                },
                format="json",
            )
            hr_director = Employee.objects.create_user(
                email="hrdir.api@example.com",
                password=TEST_PASSWORD,
                first_name="Kavita",
                last_name="Desai",
                employee_code="EMP505",
                role=EmployeeRole.HR_DIRECTOR,
                department=self.hr_department,
                join_date=JOIN_DATE,
            )
            hr_fallback = self.client.post(
                self.preview_url,
                {
                    "leave_type": self.paid.pk,
                    "start_date": "2026-12-07",
                    "end_date": "2026-12-08",
                },
                format="json",
            )

        self.assertIsNone(no_fallback.data["approver"])
        self.assertEqual(admin_fallback.data["approver"], "System Admin")
        self.assertEqual(hr_fallback.data["approver"], "Kavita Desai")
        self.assertEqual(admin.role, EmployeeRole.ADMIN)
        self.assertEqual(hr_director.role, EmployeeRole.HR_DIRECTOR)

    def test_balances_and_types_endpoints(self):
        LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_DEC_07,
            end_date=WED_DEC_09,
            total_days=3,
            reason="2026 pending",
            status=LeaveStatus.PENDING,
        )
        LeaveBalance.objects.create(
            employee=self.other_employee,
            leave_type=self.paid,
            year=2026,
            total_days=20,
            used_days=0,
        )

        self.client.force_authenticate(user=self.employee)
        with patch("leaves.request_services.get_current_date", return_value=MON_DEC_07):
            bal_default = self.client.get(self.balances_url)
            bal_2027 = self.client.get(self.balances_url, {"year": 2027})
            bal_bad = self.client.get(self.balances_url, {"year": "abc"})
            types_res = self.client.get(self.types_url)

        self.assertEqual(bal_default.status_code, status.HTTP_200_OK)
        self.assertEqual(len(bal_default.data), 1)
        self.assertEqual(
            set(bal_default.data[0].keys()),
            {"leave_type", "year", "total", "used", "pending", "available"},
        )
        self.assertEqual(bal_default.data[0]["year"], 2026)
        self.assertEqual(bal_default.data[0]["total"], 20)
        self.assertEqual(bal_default.data[0]["used"], 4)
        self.assertEqual(bal_default.data[0]["pending"], 3)
        self.assertEqual(bal_default.data[0]["available"], 13)

        self.assertEqual(bal_2027.status_code, status.HTTP_200_OK)
        self.assertEqual(bal_2027.data[0]["year"], 2027)
        self.assertEqual(bal_2027.data[0]["available"], 19)
        self.assertEqual(bal_bad.status_code, status.HTTP_400_BAD_REQUEST)

        self.assertEqual(types_res.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["name"] for item in types_res.data], ["Paid", "Sick", "Unpaid"]
        )

    def test_patched_get_current_date_reaches_create_cancel_and_balances(self):
        approved_jan_04 = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_JAN_04,
            end_date=FRI_JAN_08,
            total_days=5,
            reason="January leave",
            status=LeaveStatus.APPROVED,
        )

        self.client.force_authenticate(user=self.employee)
        with patch("leaves.request_services.get_current_date", return_value=MON_JAN_04):
            create_res = self.client.post(
                self.requests_url,
                {
                    "leave_type": self.paid.pk,
                    "start_date": "2026-12-07",
                    "end_date": "2026-12-08",
                    "reason": "Past when today=2027-01-04",
                },
                format="json",
            )
            cancel_res = self.client.post(
                self._cancel_url(approved_jan_04.pk), format="json"
            )
            balances_res = self.client.get(self.balances_url)

        self.assertEqual(create_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("past", create_res.data["detail"].lower())
        self.assertEqual(cancel_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("before the start date", cancel_res.data["detail"])
        self.assertEqual(balances_res.status_code, status.HTTP_200_OK)
        self.assertEqual(balances_res.data[0]["year"], 2027)

    def test_for_update_locks_used_on_create_and_approved_cancel(self):
        # Note: Django TestCase wraps tests in a single transaction, so true
        # multi-connection concurrency cannot be executed here; we verify SQL
        # FOR UPDATE locking on Employee, LeaveRequest, and LeaveBalance rows.
        self.paid_balance.used_days = 5
        self.paid_balance.save(update_fields=["used_days"])
        approved_req = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_DEC_14,
            end_date=TUE_DEC_15,
            total_days=2,
            reason="To cancel with balance restore",
            status=LeaveStatus.APPROVED,
        )

        self.client.force_authenticate(user=self.employee)
        with patch("leaves.request_services.get_current_date", return_value=MON_DEC_07):
            with CaptureQueriesContext(connection) as create_queries:
                create_res = self.client.post(
                    self.requests_url,
                    {
                        "leave_type": self.paid.pk,
                        "start_date": "2026-12-07",
                        "end_date": "2026-12-08",
                        "reason": "Lock test",
                    },
                    format="json",
                )
            with CaptureQueriesContext(connection) as cancel_queries:
                cancel_res = self.client.post(
                    self._cancel_url(approved_req.pk), format="json"
                )

        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(cancel_res.status_code, status.HTTP_200_OK)

        create_sql = [q["sql"] for q in create_queries]
        cancel_sql = [q["sql"] for q in cancel_queries]

        self.assertTrue(
            any(
                "FOR UPDATE" in sql and "accounts_employee" in sql for sql in create_sql
            ),
            msg="Expected Employee row lock on create.",
        )
        self.assertTrue(
            any(
                "FOR UPDATE" in sql and "leaves_leavebalance" in sql
                for sql in create_sql
            ),
            msg="Expected LeaveBalance row lock on create.",
        )
        self.assertTrue(
            any('FOR UPDATE OF "leaves_leaverequest"' in sql for sql in cancel_sql),
            msg="Expected LeaveRequest(self) row lock on cancel.",
        )
        self.assertTrue(
            any(
                "FOR UPDATE" in sql and "leaves_leavebalance" in sql
                for sql in cancel_sql
            ),
            msg="Expected LeaveBalance row lock on Approved cancel.",
        )

    def test_unauthenticated_and_deactivated_user_return_401(self):
        endpoints = (
            ("get", self.requests_url, None),
            (
                "post",
                self.requests_url,
                {
                    "leave_type": self.paid.pk,
                    "start_date": "2026-12-07",
                    "end_date": "2026-12-08",
                    "reason": "Unauth",
                },
            ),
            ("get", self._detail_url(1), None),
            ("post", self._cancel_url(1), {}),
            (
                "post",
                self.preview_url,
                {
                    "leave_type": self.paid.pk,
                    "start_date": "2026-12-07",
                    "end_date": "2026-12-08",
                },
            ),
            ("get", self.balances_url, None),
            ("get", self.types_url, None),
        )
        for method, url, payload in endpoints:
            res = getattr(self.client, method)(url, payload, format="json")
            self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

        refresh = RefreshToken.for_user(self.employee)
        self.employee.is_active = False
        self.employee.save(update_fields=["is_active"])
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}")

        for method, url, payload in endpoints:
            res = getattr(self.client, method)(url, payload, format="json")
            self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_cancel_other_employee_request_404_keeps_status_unchanged(self):
        other_balance = LeaveBalance.objects.create(
            employee=self.other_employee,
            leave_type=self.paid,
            year=2026,
            total_days=20,
            used_days=5,
        )
        other_pending = LeaveRequest.objects.create(
            employee=self.other_employee,
            leave_type=self.paid,
            start_date=MON_DEC_07,
            end_date=TUE_DEC_08,
            total_days=2,
            reason="Peer pending request",
            status=LeaveStatus.PENDING,
        )
        # Future start date (Wed-Thu) relative to Mon 2026-12-07 proves 404 is owner isolation.
        other_approved = LeaveRequest.objects.create(
            employee=self.other_employee,
            leave_type=self.paid,
            start_date=WED_DEC_09,
            end_date=THU_DEC_10,
            total_days=2,
            reason="Peer future approved request",
            status=LeaveStatus.APPROVED,
        )
        other_used_before = other_balance.used_days
        caller_used_before = self.paid_balance.used_days
        history_before = ApprovalHistory.objects.count()
        notifications_before = Notification.objects.count()

        self.client.force_authenticate(user=self.employee)
        with patch("leaves.request_services.get_current_date", return_value=MON_DEC_07):
            pending_res = self.client.post(
                self._cancel_url(other_pending.pk), format="json"
            )
            approved_res = self.client.post(
                self._cancel_url(other_approved.pk), format="json"
            )

        self.assertEqual(pending_res.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(approved_res.status_code, status.HTTP_404_NOT_FOUND)

        other_pending.refresh_from_db()
        other_approved.refresh_from_db()
        other_balance.refresh_from_db()
        self.paid_balance.refresh_from_db()
        self.assertEqual(other_pending.status, LeaveStatus.PENDING)
        self.assertEqual(other_approved.status, LeaveStatus.APPROVED)
        self.assertEqual(other_balance.used_days, other_used_before)
        self.assertEqual(self.paid_balance.used_days, caller_used_before)
        self.assertEqual(ApprovalHistory.objects.count(), history_before)
        self.assertEqual(Notification.objects.count(), notifications_before)

    def test_preview_unknown_leave_type_400_and_before_after_count_unchanged(self):
        before_count = LeaveRequest.objects.count()
        self.client.force_authenticate(user=self.employee)
        with patch("leaves.request_services.get_current_date", return_value=MON_DEC_07):
            unknown_preview = self.client.post(
                self.preview_url,
                {
                    "leave_type": 99999,
                    "start_date": "2026-12-07",
                    "end_date": "2026-12-08",
                },
                format="json",
            )
            valid_preview = self.client.post(
                self.preview_url,
                {
                    "leave_type": self.paid.pk,
                    "start_date": "2026-12-07",
                    "end_date": "2026-12-08",
                },
                format="json",
            )

        self.assertEqual(unknown_preview.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("leave_type", unknown_preview.data)
        self.assertEqual(valid_preview.status_code, status.HTTP_200_OK)
        self.assertEqual(LeaveRequest.objects.count(), before_count)

    def test_list_page_size_capped_at_50(self):
        # bulk_create skips service overlap/balance checks for pagination rows.
        LeaveRequest.objects.bulk_create(
            [
                LeaveRequest(
                    employee=self.employee,
                    leave_type=self.paid,
                    start_date=MON_DEC_07,
                    end_date=MON_DEC_07,
                    total_days=1,
                    reason=f"Bulk request {idx}",
                    status=LeaveStatus.PENDING,
                )
                for idx in range(55)
            ]
        )
        self.client.force_authenticate(user=self.employee)
        res = self.client.get(self.requests_url, {"page_size": 100})

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["count"], 55)
        self.assertEqual(len(res.data["results"]), 50)

    def test_list_does_not_prefetch_approval_history(self):
        first_req = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_DEC_07,
            end_date=MON_DEC_07,
            total_days=1,
            reason="First with history",
            status=LeaveStatus.CANCELLED,
        )
        second_req = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=TUE_DEC_08,
            end_date=TUE_DEC_08,
            total_days=1,
            reason="Second with history",
            status=LeaveStatus.CANCELLED,
        )
        ApprovalHistory.objects.create(
            leave_request=first_req,
            approver=self.employee,
            action=ApprovalAction.CANCELLED,
            comment="Cancelled 1",
        )
        ApprovalHistory.objects.create(
            leave_request=second_req,
            approver=self.employee,
            action=ApprovalAction.CANCELLED,
            comment="Cancelled 2",
        )

        self.client.force_authenticate(user=self.employee)
        with (
            self.assertNumQueries(2),
            CaptureQueriesContext(connection) as queries,
        ):
            res = self.client.get(self.requests_url)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["count"], 2)
        self.assertNotIn("approval_history", res.data["results"][0])
        self.assertFalse(
            any("approvals_approvalhistory" in q["sql"] for q in queries),
            msg="List endpoint must not query ApprovalHistory.",
        )
