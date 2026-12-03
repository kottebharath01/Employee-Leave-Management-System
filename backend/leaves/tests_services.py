from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.models import EmployeeRole
from departments.models import Department
from holidays.models import Holiday
from leaves.models import LeaveBalance, LeaveRequest, LeaveStatus, LeaveType
from leaves.services import (
    ERR_START_AFTER_END,
    LeaveRuleError,
    check_no_overlap,
    check_sufficient_balance,
    count_working_days,
    get_available_balance,
    validate_leave_dates,
    validate_leave_request,
)

Employee = get_user_model()
TEST_PASSWORD = "LeaveServiceTest!2026"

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


class LeaveRuleServicesTests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name="Engineering")
        self.employee = Employee.objects.create_user(
            email="worker@example.com",
            password=TEST_PASSWORD,
            first_name="Worker",
            last_name="One",
            employee_code="L001",
            role=EmployeeRole.EMPLOYEE,
            department=self.dept,
            join_date=date(2026, 1, 5),  # Monday
        )
        self.other_employee = Employee.objects.create_user(
            email="other@example.com",
            password=TEST_PASSWORD,
            first_name="Worker",
            last_name="Two",
            employee_code="L002",
            role=EmployeeRole.EMPLOYEE,
            department=self.dept,
            join_date=date(2026, 1, 5),  # Monday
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

    def test_fixed_date_weekdays(self):
        expected_weekdays = (
            (SAT_DEC_05, 5),
            (SUN_DEC_06, 6),
            (MON_DEC_07, 0),
            (TUE_DEC_08, 1),
            (WED_DEC_09, 2),
            (THU_DEC_10, 3),
            (FRI_DEC_11, 4),
            (SAT_DEC_12, 5),
            (SUN_DEC_13, 6),
            (MON_DEC_14, 0),
            (TUE_DEC_15, 1),
            (THU_DEC_31, 3),
            (SAT_JAN_02, 5),
            (MON_JAN_04, 0),
            (FRI_JAN_08, 4),
        )
        for day, expected in expected_weekdays:
            self.assertEqual(day.weekday(), expected, msg=day.isoformat())

    def test_count_working_days_runs_single_query(self):
        with self.assertNumQueries(1):
            days = count_working_days(MON_DEC_07, FRI_DEC_11)
        self.assertEqual(days, 5)

    def test_count_working_days_weekday_only_and_weekend_span(self):
        self.assertEqual(count_working_days(MON_DEC_07, FRI_DEC_11), 5)
        self.assertEqual(count_working_days(THU_DEC_10, TUE_DEC_15), 4)

    def test_count_working_days_skips_weekday_holiday_and_ignores_weekend_holiday(self):
        Holiday.objects.create(name="Midweek Holiday", holiday_date=WED_DEC_09)
        Holiday.objects.create(name="Weekend Holiday", holiday_date=SAT_DEC_12)
        self.assertEqual(count_working_days(MON_DEC_07, FRI_DEC_11), 4)
        self.assertEqual(count_working_days(THU_DEC_10, TUE_DEC_15), 4)

    def test_count_working_days_single_day_and_zero_working_days(self):
        self.assertEqual(count_working_days(MON_DEC_07, MON_DEC_07), 1)
        self.assertEqual(count_working_days(SAT_DEC_12, SUN_DEC_13), 0)
        Holiday.objects.create(name="Only Day Holiday", holiday_date=WED_DEC_09)
        self.assertEqual(count_working_days(WED_DEC_09, WED_DEC_09), 0)

    def test_count_working_days_rejects_start_after_end(self):
        with self.assertRaisesMessage(LeaveRuleError, ERR_START_AFTER_END):
            count_working_days(FRI_DEC_11, MON_DEC_07)

    def test_validate_leave_dates_rejects_start_after_end(self):
        with self.assertRaisesMessage(LeaveRuleError, ERR_START_AFTER_END):
            validate_leave_dates(FRI_DEC_11, MON_DEC_07, today=MON_DEC_07)

    def test_validate_leave_dates_past_today_and_allow_past_start(self):
        with self.assertRaises(LeaveRuleError):
            validate_leave_dates(SAT_DEC_05, MON_DEC_07, today=MON_DEC_07)

        validate_leave_dates(MON_DEC_07, FRI_DEC_11, today=MON_DEC_07)
        validate_leave_dates(
            SAT_DEC_05, MON_DEC_07, today=MON_DEC_07, allow_past_start=True
        )

    def test_validate_leave_dates_rejects_year_crossing(self):
        with self.assertRaises(LeaveRuleError):
            validate_leave_dates(THU_DEC_31, SAT_JAN_02, today=MON_DEC_07)

    def test_check_no_overlap_blocks_pending_and_approved(self):
        LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_DEC_07,
            end_date=WED_DEC_09,
            total_days=3,
            reason="Pending trip",
            status=LeaveStatus.PENDING,
        )
        with self.assertRaises(LeaveRuleError):
            check_no_overlap(self.employee, TUE_DEC_08, THU_DEC_10)

        LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_DEC_14,
            end_date=TUE_DEC_15,
            total_days=2,
            reason="Approved break",
            status=LeaveStatus.APPROVED,
        )
        with self.assertRaises(LeaveRuleError):
            check_no_overlap(self.employee, MON_DEC_14, MON_DEC_14)

    def test_check_no_overlap_allows_rejected_and_cancelled(self):
        LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_DEC_07,
            end_date=WED_DEC_09,
            total_days=3,
            reason="Rejected",
            status=LeaveStatus.REJECTED,
        )
        LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=THU_DEC_10,
            end_date=FRI_DEC_11,
            total_days=2,
            reason="Cancelled",
            status=LeaveStatus.CANCELLED,
        )
        check_no_overlap(self.employee, MON_DEC_07, FRI_DEC_11)

    def test_check_no_overlap_touching_dates_and_single_day(self):
        LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_DEC_07,
            end_date=WED_DEC_09,
            total_days=3,
            reason="Existing",
            status=LeaveStatus.APPROVED,
        )
        # Shared boundary day (WED_DEC_09) is blocked.
        with self.assertRaises(LeaveRuleError):
            check_no_overlap(self.employee, WED_DEC_09, FRI_DEC_11)
        # Single-day request inside existing range is blocked.
        with self.assertRaises(LeaveRuleError):
            check_no_overlap(self.employee, TUE_DEC_08, TUE_DEC_08)
        # Consecutive back-to-back day (THU_DEC_10) is allowed.
        check_no_overlap(self.employee, THU_DEC_10, FRI_DEC_11)

    def test_check_no_overlap_ignores_other_employees_and_exclude_request_id(self):
        LeaveRequest.objects.create(
            employee=self.other_employee,
            leave_type=self.paid,
            start_date=MON_DEC_07,
            end_date=FRI_DEC_11,
            total_days=5,
            reason="Other employee pending",
            status=LeaveStatus.PENDING,
        )
        LeaveRequest.objects.create(
            employee=self.other_employee,
            leave_type=self.paid,
            start_date=MON_DEC_14,
            end_date=TUE_DEC_15,
            total_days=2,
            reason="Other employee approved",
            status=LeaveStatus.APPROVED,
        )
        check_no_overlap(self.employee, MON_DEC_07, TUE_DEC_15)

        own_pending = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_DEC_07,
            end_date=WED_DEC_09,
            total_days=3,
            reason="Self",
            status=LeaveStatus.PENDING,
        )
        check_no_overlap(
            self.employee,
            MON_DEC_07,
            WED_DEC_09,
            exclude_request_id=own_pending.pk,
        )

    def test_available_balance_isolation_and_pending_deduction(self):
        # Paid balance: total=20, used=4 -> 16 before pending requests.
        own_pending = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_DEC_07,
            end_date=WED_DEC_09,
            total_days=3,
            reason="Own paid 2026",
            status=LeaveStatus.PENDING,
        )
        # Must NOT reduce 2026 Paid balance: other employee, other type, other year.
        LeaveRequest.objects.create(
            employee=self.other_employee,
            leave_type=self.paid,
            start_date=MON_DEC_07,
            end_date=FRI_DEC_11,
            total_days=5,
            reason="Other employee",
            status=LeaveStatus.PENDING,
        )
        LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.sick,
            start_date=THU_DEC_10,
            end_date=FRI_DEC_11,
            total_days=2,
            reason="Different leave type",
            status=LeaveStatus.PENDING,
        )
        LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_JAN_04,
            end_date=FRI_JAN_08,
            total_days=5,
            reason="Different year",
            status=LeaveStatus.PENDING,
        )

        self.assertEqual(get_available_balance(self.employee, self.paid, 2026), 13)
        self.assertEqual(
            get_available_balance(
                self.employee,
                self.paid,
                2026,
                exclude_request_id=own_pending.pk,
            ),
            16,
        )

    def test_check_sufficient_balance_exact_short_unpaid_and_missing(self):
        # Available is 16 (20 - 4). Add pending of 11 -> 5 remaining.
        LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=MON_DEC_14,
            end_date=TUE_DEC_15,
            total_days=11,
            reason="Large pending",
            status=LeaveStatus.PENDING,
        )
        self.assertEqual(check_sufficient_balance(self.employee, self.paid, 2026, 5), 5)
        with self.assertRaises(LeaveRuleError):
            check_sufficient_balance(self.employee, self.paid, 2026, 6)

        self.assertIsNone(get_available_balance(self.employee, self.unpaid, 2026))
        self.assertIsNone(
            check_sufficient_balance(self.employee, self.unpaid, 2026, 10)
        )

        with self.assertRaises(LeaveRuleError):
            check_sufficient_balance(self.employee, self.sick, 2026, 1)

    def test_validate_leave_request_full_flow_and_edge_cases(self):
        days = validate_leave_request(
            self.employee,
            self.paid,
            MON_DEC_07,
            FRI_DEC_11,
            today=MON_DEC_07,
        )
        self.assertEqual(days, 5)

        unpaid_days = validate_leave_request(
            self.employee,
            self.unpaid,
            MON_DEC_07,
            TUE_DEC_08,
            today=MON_DEC_07,
        )
        self.assertEqual(unpaid_days, 2)

        with self.assertRaises(LeaveRuleError):
            validate_leave_request(
                self.employee,
                self.paid,
                SAT_DEC_12,
                SUN_DEC_13,
                today=MON_DEC_07,
            )

        with self.assertRaises(LeaveRuleError):
            validate_leave_request(
                self.employee,
                None,
                MON_DEC_07,
                FRI_DEC_11,
                today=MON_DEC_07,
            )

        pending = LeaveRequest.objects.create(
            employee=self.employee,
            leave_type=self.paid,
            start_date=SAT_DEC_05,
            end_date=WED_DEC_09,
            total_days=3,
            reason="Approval re-check",
            status=LeaveStatus.PENDING,
        )
        self.assertEqual(
            validate_leave_request(
                self.employee,
                self.paid,
                SAT_DEC_05,
                WED_DEC_09,
                today=MON_DEC_07,
                exclude_request_id=pending.pk,
                allow_past_start=True,
            ),
            3,
        )

        self.employee.is_active = False
        self.employee.save(update_fields=["is_active"])
        with self.assertRaises(LeaveRuleError):
            validate_leave_request(
                self.employee,
                self.paid,
                MON_DEC_07,
                FRI_DEC_11,
                today=MON_DEC_07,
            )
