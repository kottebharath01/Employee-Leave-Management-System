from datetime import date
from unittest.mock import patch

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import Employee, EmployeeRole
from core.permissions import format_employee_name
from departments.models import Department
from leaves.models import LeaveBalance, LeaveRequest, LeaveStatus, LeaveType
from leaves.request_services import get_preview_approver
from notifications.models import Notification

TEST_PASSWORD = "throwaway-test-password-123"
NOTIF_LIST_URL = "/api/v1/notifications/"
NOTIF_UNREAD_URL = "/api/v1/notifications/unread-count/"
NOTIF_MARK_ALL_URL = "/api/v1/notifications/mark-all-read/"
SUBMIT_URL = "/api/v1/leaves/requests/"

# Fixed dates with verified weekdays.
JOIN_DATE = date(2024, 1, 1)  # Monday
MON_DEC_07 = date(2026, 12, 7)  # Monday
TUE_DEC_08 = date(2026, 12, 8)  # Tuesday
FRI_DEC_11 = date(2026, 12, 11)  # Friday
MON_DEC_14 = date(2026, 12, 14)  # Monday
TUE_DEC_15 = date(2026, 12, 15)  # Tuesday


class NotificationsAPITests(APITestCase):
    """Integration tests for Phase 6 leave notifications and endpoints."""

    def setUp(self):
        self.client = APIClient()
        self.eng = Department.objects.create(name="Engineering")
        self.hr = Department.objects.create(name="HR")

        self.manager = self._make_user(
            "mgr6@example.com",
            "Vikram",
            "Rao",
            "EMP701",
            EmployeeRole.MANAGER,
            self.eng,
        )
        self.hr_director = self._make_user(
            "hrdir6@example.com",
            "Kavita",
            "Desai",
            "EMP702",
            EmployeeRole.HR_DIRECTOR,
            self.hr,
        )
        self.admin = self._make_user(
            "admin6@example.com",
            "System",
            "Admin",
            "EMP703",
            EmployeeRole.ADMIN,
            self.hr,
        )
        self.employee = self._make_user(
            "emp6@example.com",
            "Ananya",
            "Iyer",
            "EMP704",
            EmployeeRole.EMPLOYEE,
            self.eng,
            manager=self.manager,
        )
        self.unmanaged = self._make_user(
            "nomgr6@example.com",
            "Kabir",
            "Roy",
            "EMP705",
            EmployeeRole.EMPLOYEE,
            self.eng,
            manager=None,
        )

        self.paid = LeaveType.objects.create(
            name="Paid", default_days_per_year=20, requires_balance=True
        )
        self.unpaid = LeaveType.objects.create(
            name="Unpaid", default_days_per_year=0, requires_balance=False
        )
        self.paid_balance = self._make_balance(self.employee)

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

    def _make_balance(self, employee, total_days=20, used_days=4):
        return LeaveBalance.objects.create(
            employee=employee,
            leave_type=self.paid,
            year=2026,
            total_days=total_days,
            used_days=used_days,
        )

    def _submit(self, user, leave_type, start_str, end_str, today=MON_DEC_07):
        self.client.force_authenticate(user=user)
        with patch("leaves.request_services.get_current_date", return_value=today):
            return self.client.post(
                SUBMIT_URL,
                {
                    "leave_type": leave_type.pk,
                    "start_date": start_str,
                    "end_date": end_str,
                    "reason": "Planned break",
                },
                format="json",
            )

    def _approve(self, user, request_id, today=MON_DEC_07):
        self.client.force_authenticate(user=user)
        with patch("leaves.request_services.get_current_date", return_value=today):
            return self.client.post(
                f"/api/v1/approvals/{request_id}/approve/", {}, format="json"
            )

    def _reject(self, user, request_id, comment="Busy sprint", today=MON_DEC_07):
        self.client.force_authenticate(user=user)
        with patch("leaves.request_services.get_current_date", return_value=today):
            return self.client.post(
                f"/api/v1/approvals/{request_id}/reject/",
                {"comment": comment},
                format="json",
            )

    def _cancel(self, user, request_id, today=MON_DEC_07):
        self.client.force_authenticate(user=user)
        with patch("leaves.request_services.get_current_date", return_value=today):
            return self.client.post(
                f"/api/v1/leaves/requests/{request_id}/cancel/", {}, format="json"
            )

    def _read_url(self, pk):
        return f"/api/v1/notifications/{pk}/read/"

    def test_missing_authorization_header_returns_401_on_all_notification_endpoints(
        self,
    ):
        notif = Notification.objects.create(recipient=self.employee, message="Notice")
        self.client.force_authenticate(user=None)
        for method, url in (
            ("get", NOTIF_LIST_URL),
            ("get", NOTIF_UNREAD_URL),
            ("post", self._read_url(notif.pk)),
            ("post", NOTIF_MARK_ALL_URL),
        ):
            res = getattr(self.client, method)(url, format="json")
            self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_deactivated_user_with_valid_token_returns_401_on_all_notification_endpoints(
        self,
    ):
        notif = Notification.objects.create(recipient=self.employee, message="Notice")
        token = str(RefreshToken.for_user(self.employee).access_token)
        self.employee.is_active = False
        self.employee.save(update_fields=["is_active"])
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        for method, url in (
            ("get", NOTIF_LIST_URL),
            ("get", NOTIF_UNREAD_URL),
            ("post", self._read_url(notif.pk)),
            ("post", NOTIF_MARK_ALL_URL),
        ):
            res = getattr(self.client, method)(url, format="json")
            self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_submit_creates_single_notification_for_active_direct_manager(self):
        res = self._submit(self.employee, self.paid, "2026-12-07", "2026-12-11")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        notif = Notification.objects.get()
        self.assertEqual(notif.recipient_id, self.manager.pk)
        self.assertEqual(notif.leave_request_id, res.data["id"])
        self.assertFalse(notif.is_read)
        self.assertEqual(
            notif.message,
            "Ananya Iyer submitted a Paid leave request for 07 Dec 2026 to 11 Dec 2026.",
        )

    def test_submit_no_manager_and_inactive_manager_notifies_hr_director_then_admin(
        self,
    ):
        res_hr = self._submit(self.unmanaged, self.unpaid, "2026-12-07", "2026-12-07")
        self.assertEqual(res_hr.status_code, status.HTTP_201_CREATED)
        notif_hr = Notification.objects.get(leave_request_id=res_hr.data["id"])
        self.assertEqual(notif_hr.recipient_id, self.hr_director.pk)

        self.manager.is_active = False
        self.manager.save(update_fields=["is_active"])
        self.hr_director.is_active = False
        self.hr_director.save(update_fields=["is_active"])
        res_adm = self._submit(self.employee, self.paid, "2026-12-08", "2026-12-08")
        self.assertEqual(res_adm.status_code, status.HTTP_201_CREATED)
        notif_adm = Notification.objects.get(leave_request_id=res_adm.data["id"])
        self.assertEqual(notif_adm.recipient_id, self.admin.pk)

    def test_submit_by_hr_director_with_no_manager_does_not_notify_self_and_notifies_admin(
        self,
    ):
        res = self._submit(self.hr_director, self.unpaid, "2026-12-07", "2026-12-07")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        notif = Notification.objects.get()
        self.assertEqual(notif.recipient_id, self.admin.pk)
        self.assertNotEqual(notif.recipient_id, self.hr_director.pk)

    def test_submit_with_no_active_fallback_approver_creates_no_notification(self):
        self.hr_director.is_active = False
        self.hr_director.save(update_fields=["is_active"])
        res = self._submit(self.admin, self.unpaid, "2026-12-07", "2026-12-07")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Notification.objects.count(), 0)

    def test_submit_failed_or_rolled_back_creates_no_notification(self):
        with patch(
            "leaves.request_services.notify_leave_submitted",
            side_effect=RuntimeError("Simulated failure"),
        ):
            with self.assertRaises(RuntimeError):
                self._submit(self.employee, self.paid, "2026-12-07", "2026-12-08")

        res_bad = self._submit(self.employee, self.paid, "2026-12-01", "2026-12-01")
        self.assertEqual(res_bad.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(LeaveRequest.objects.count(), 0)
        self.assertEqual(Notification.objects.count(), 0)

    def test_approve_creates_single_notification_for_applicant_linked_to_leave_request(
        self,
    ):
        leave_req = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_DEC_07,
            end_date=FRI_DEC_11,
            total_days=5,
            reason="Trip",
        )
        res = self._approve(self.manager, leave_req.pk)
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        notif = Notification.objects.get()
        self.assertEqual(notif.recipient_id, self.employee.pk)
        self.assertEqual(notif.leave_request_id, leave_req.pk)
        self.assertEqual(
            notif.message,
            "Your Paid leave request for 07 Dec 2026 to 11 Dec 2026 was approved.",
        )

    def test_approve_failed_or_rolled_back_creates_no_notification(self):
        leave_req = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_DEC_07,
            end_date=FRI_DEC_11,
            total_days=5,
            reason="Too big",
        )
        self.paid_balance.total_days = 5  # used=4 -> insufficient balance
        self.paid_balance.save(update_fields=["total_days"])
        self.assertEqual(
            self._approve(self.manager, leave_req.pk).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(Notification.objects.count(), 0)

        self.paid_balance.total_days = 20
        self.paid_balance.save(update_fields=["total_days"])
        with patch(
            "approvals.services.notify_leave_decision",
            side_effect=RuntimeError("Simulated failure"),
        ):
            with self.assertRaises(RuntimeError):
                self._approve(self.manager, leave_req.pk)

        leave_req.refresh_from_db()
        self.assertEqual(leave_req.status, LeaveStatus.PENDING)
        self.assertEqual(Notification.objects.count(), 0)

    def test_reject_creates_single_notification_for_active_applicant_and_skips_inactive_applicant(
        self,
    ):
        active_req = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_DEC_07,
            end_date=FRI_DEC_11,
            total_days=5,
            reason="Trip",
        )
        secret_note = "Confidential release note"
        res_active = self._reject(self.manager, active_req.pk, comment=secret_note)
        self.assertEqual(res_active.status_code, status.HTTP_200_OK)

        notif = Notification.objects.get()
        self.assertEqual(notif.recipient_id, self.employee.pk)
        self.assertEqual(
            notif.message,
            "Your Paid leave request for 07 Dec 2026 to 11 Dec 2026 was rejected.",
        )
        self.assertNotIn(secret_note, notif.message)

        inactive_emp = self._make_user(
            "inactive.emp@example.com",
            "Tara",
            "Sen",
            "EMP706",
            EmployeeRole.EMPLOYEE,
            self.eng,
            manager=self.manager,
            is_active=False,
        )
        inactive_req = LeaveRequest.objects.create(
            employee=inactive_emp,
            leave_type=self.unpaid,
            start_date=MON_DEC_14,
            end_date=TUE_DEC_15,
            total_days=2,
            reason="Personal",
        )
        res_inactive = self._reject(self.manager, inactive_req.pk, comment="Closed")
        self.assertEqual(res_inactive.status_code, status.HTTP_200_OK)
        self.assertEqual(Notification.objects.filter(recipient=inactive_emp).count(), 0)

    def test_cancel_pending_and_prestart_approved_notify_assigned_approver_once(self):
        pending_req = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_DEC_07,
            end_date=TUE_DEC_08,
            total_days=2,
            reason="Cancel pending",
            status=LeaveStatus.PENDING,
        )
        approved_req = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_DEC_14,
            end_date=TUE_DEC_15,
            total_days=2,
            reason="Cancel approved",
            status=LeaveStatus.APPROVED,
        )

        self.assertEqual(
            self._cancel(self.employee, pending_req.pk).status_code, status.HTTP_200_OK
        )
        self.assertEqual(
            self._cancel(self.employee, approved_req.pk).status_code, status.HTTP_200_OK
        )

        n_pending = Notification.objects.get(leave_request=pending_req)
        n_approved = Notification.objects.get(leave_request=approved_req)
        self.assertEqual(n_pending.recipient_id, self.manager.pk)
        self.assertEqual(n_approved.recipient_id, self.manager.pk)
        self.assertEqual(
            n_pending.message,
            "Ananya Iyer cancelled their Paid leave request for 07 Dec 2026 to 08 Dec 2026.",
        )
        self.assertEqual(
            n_approved.message,
            "Ananya Iyer cancelled their Paid leave request for 14 Dec 2026 to 15 Dec 2026.",
        )

    def test_cancel_failed_or_without_active_approver_creates_no_notification(self):
        started = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_DEC_07,
            end_date=TUE_DEC_08,
            total_days=2,
            reason="Started",
            status=LeaveStatus.APPROVED,
        )
        self.assertEqual(
            self._cancel(self.employee, started.pk, today=TUE_DEC_08).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.hr_director.is_active = False
        self.hr_director.save(update_fields=["is_active"])
        orphan_admin_req = LeaveRequest.objects.create(
            employee=self.admin,
            leave_type=self.unpaid,
            start_date=MON_DEC_14,
            end_date=MON_DEC_14,
            total_days=1,
            reason="No fallback left",
            status=LeaveStatus.PENDING,
        )
        self.assertEqual(
            self._cancel(self.admin, orphan_admin_req.pk).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(Notification.objects.count(), 0)

    def test_list_notifications_owner_isolated_newest_first_and_optional_is_read_filter(
        self,
    ):
        n_unread = Notification.objects.create(
            recipient=self.employee, message="First unread", is_read=False
        )
        n_read = Notification.objects.create(
            recipient=self.employee, message="Second read", is_read=True
        )
        Notification.objects.create(
            recipient=self.manager, message="Manager notice", is_read=False
        )

        self.client.force_authenticate(user=self.employee)
        res_all = self.client.get(NOTIF_LIST_URL)
        res_unread = self.client.get(NOTIF_LIST_URL, {"is_read": "false"})
        res_read = self.client.get(NOTIF_LIST_URL, {"is_read": "true"})

        self.assertEqual(res_all.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in res_all.data["results"]], [n_read.pk, n_unread.pk]
        )
        self.assertEqual(
            [item["id"] for item in res_unread.data["results"]], [n_unread.pk]
        )
        self.assertEqual([item["id"] for item in res_read.data["results"]], [n_read.pk])

    def test_list_notifications_invalid_is_read_returns_400(self):
        self.client.force_authenticate(user=self.employee)
        res = self.client.get(NOTIF_LIST_URL, {"is_read": "maybe"})
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("is_read", res.data)

    def test_list_notifications_pagination_caps_page_size_at_50(self):
        Notification.objects.bulk_create(
            [
                Notification(recipient=self.employee, message=f"Notice {idx}")
                for idx in range(55)
            ]
        )
        self.client.force_authenticate(user=self.employee)
        res = self.client.get(NOTIF_LIST_URL, {"page_size": 100})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["count"], 55)
        self.assertEqual(len(res.data["results"]), 50)

    def test_unread_count_returns_only_caller_unread_total(self):
        Notification.objects.create(
            recipient=self.employee, message="U1", is_read=False
        )
        Notification.objects.create(
            recipient=self.employee, message="U2", is_read=False
        )
        Notification.objects.create(recipient=self.employee, message="R1", is_read=True)
        Notification.objects.create(recipient=self.manager, message="M1", is_read=False)

        self.client.force_authenticate(user=self.employee)
        res = self.client.get(NOTIF_UNREAD_URL)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data, {"unread_count": 2})

    def test_mark_single_read_is_idempotent_for_owner_and_404_for_other_user_or_missing(
        self,
    ):
        own = Notification.objects.create(recipient=self.employee, message="Mine")
        other = Notification.objects.create(recipient=self.manager, message="Theirs")

        self.client.force_authenticate(user=self.employee)
        first = self.client.post(self._read_url(own.pk), format="json")
        second = self.client.post(self._read_url(own.pk), format="json")
        other_res = self.client.post(self._read_url(other.pk), format="json")
        missing_res = self.client.post(self._read_url(999999), format="json")

        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertTrue(first.data["is_read"])
        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertTrue(second.data["is_read"])
        self.assertEqual(other_res.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(missing_res.status_code, status.HTTP_404_NOT_FOUND)
        other.refresh_from_db()
        self.assertFalse(other.is_read)

    def test_mark_all_read_updates_only_callers_unread_rows(self):
        Notification.objects.create(
            recipient=self.employee, message="U1", is_read=False
        )
        Notification.objects.create(
            recipient=self.employee, message="U2", is_read=False
        )
        Notification.objects.create(recipient=self.employee, message="R1", is_read=True)
        mgr_unread = Notification.objects.create(
            recipient=self.manager, message="M1", is_read=False
        )

        self.client.force_authenticate(user=self.employee)
        res = self.client.post(NOTIF_MARK_ALL_URL, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data, {"updated_count": 2})
        self.assertEqual(
            Notification.objects.filter(recipient=self.employee, is_read=False).count(),
            0,
        )
        mgr_unread.refresh_from_db()
        self.assertFalse(mgr_unread.is_read)

    def test_preview_approver_matches_notification_recipient(self):
        res_active = self._submit(self.employee, self.paid, "2026-12-07", "2026-12-07")
        self.assertEqual(
            get_preview_approver(self.employee),
            format_employee_name(
                Notification.objects.get(
                    leave_request_id=res_active.data["id"]
                ).recipient
            ),
        )

        self.manager.is_active = False
        self.manager.save(update_fields=["is_active"])
        res_inactive = self._submit(
            self.employee, self.paid, "2026-12-08", "2026-12-08"
        )
        self.assertEqual(
            get_preview_approver(self.employee),
            format_employee_name(
                Notification.objects.get(
                    leave_request_id=res_inactive.data["id"]
                ).recipient
            ),
        )

        self.hr_director.is_active = False
        self.hr_director.save(update_fields=["is_active"])
        res_no_mgr = self._submit(
            self.unmanaged, self.unpaid, "2026-12-09", "2026-12-09"
        )
        self.assertEqual(
            get_preview_approver(self.unmanaged),
            format_employee_name(
                Notification.objects.get(
                    leave_request_id=res_no_mgr.data["id"]
                ).recipient
            ),
        )

    def test_notification_code_adds_no_for_update_queries(self):
        def extract_for_update_tables(queries):
            tables = []
            for query in queries:
                sql = query["sql"]
                if "FOR UPDATE" not in sql:
                    continue
                for table in (
                    "accounts_employee",
                    "leaves_leaverequest",
                    "leaves_leavebalance",
                    "notifications_notification",
                ):
                    if f'"{table}"' in sql:
                        tables.append(table)
                        break
            return tables

        with CaptureQueriesContext(connection) as submit_queries:
            res_sub = self._submit(self.employee, self.paid, "2026-12-07", "2026-12-08")
        self.assertEqual(res_sub.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            extract_for_update_tables(submit_queries),
            ["accounts_employee", "leaves_leavebalance"],
        )

        with CaptureQueriesContext(connection) as approve_queries:
            res_app = self._approve(self.manager, res_sub.data["id"])
        self.assertEqual(res_app.status_code, status.HTTP_200_OK)
        self.assertEqual(
            extract_for_update_tables(approve_queries),
            ["accounts_employee", "leaves_leaverequest", "leaves_leavebalance"],
        )
