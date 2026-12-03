from datetime import date

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import Employee, EmployeeRole
from departments.models import Department
from holidays.models import Holiday
from leaves.models import LeaveBalance, LeaveType

PLACEHOLDER_SEED_PASSWORD = "replace-with-dev-only-password"

DEPARTMENT_NAMES = ("Engineering", "HR", "Finance", "Operations")

LEAVE_TYPE_SPECS = (
    ("Paid", 20, True),
    ("Sick", 10, True),
    ("Casual", 8, True),
    ("Unpaid", 0, False),
)

EMPLOYEE_SPECS = (
    (
        "EMP001",
        "ceo@example.com",
        "Aarav",
        "Mehta",
        EmployeeRole.CEO,
        "Operations",
        None,
    ),
    (
        "EMP002",
        "director.eng@example.com",
        "Priya",
        "Nair",
        EmployeeRole.DIRECTOR,
        "Engineering",
        "EMP001",
    ),
    (
        "EMP003",
        "sr.manager.eng@example.com",
        "Rohan",
        "Kapoor",
        EmployeeRole.SENIOR_MANAGER,
        "Engineering",
        "EMP002",
    ),
    (
        "EMP004",
        "manager.fin@example.com",
        "Neha",
        "Verma",
        EmployeeRole.MANAGER,
        "Finance",
        "EMP001",
    ),
    (
        "EMP005",
        "lead.eng@example.com",
        "Vikram",
        "Rao",
        EmployeeRole.TEAM_LEAD,
        "Engineering",
        "EMP003",
    ),
    (
        "EMP006",
        "employee.eng@example.com",
        "Ananya",
        "Iyer",
        EmployeeRole.EMPLOYEE,
        "Engineering",
        "EMP005",
    ),
    (
        "EMP007",
        "hr.director@example.com",
        "Kavita",
        "Desai",
        EmployeeRole.HR_DIRECTOR,
        "HR",
        "EMP001",
    ),
    (
        "EMP008",
        "hr.manager@example.com",
        "Siddharth",
        "Joshi",
        EmployeeRole.HR_MANAGER,
        "HR",
        "EMP007",
    ),
    (
        "EMP009",
        "hr.exec@example.com",
        "Meera",
        "Patel",
        EmployeeRole.HR_EXECUTIVE,
        "HR",
        "EMP008",
    ),
    (
        "EMP010",
        "hr.assoc@example.com",
        "Karan",
        "Sharma",
        EmployeeRole.HR_ASSOCIATE,
        "HR",
        "EMP009",
    ),
    (
        "EMP011",
        "admin@example.com",
        "System",
        "Admin",
        EmployeeRole.ADMIN,
        "Operations",
        "EMP001",
    ),
)


class Command(BaseCommand):
    help = "Seed idempotent development data when DEBUG is True."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_dev_data refuses to run when DEBUG is False.")

        dev_password = getattr(settings, "SEED_DEV_PASSWORD", "").strip()
        if not dev_password or dev_password == PLACEHOLDER_SEED_PASSWORD:
            raise CommandError(
                "SEED_DEV_PASSWORD must be set in backend/.env to a non-placeholder value."
            )

        current_year = timezone.localdate().year
        default_join_date = date(current_year, 1, 15)

        with transaction.atomic():
            departments, dept_created = self._seed_departments()
            leave_types, lt_created = self._seed_leave_types()
            employees, emp_created = self._seed_employees(
                departments, default_join_date, dev_password
            )
            bal_created = self._seed_leave_balances(
                employees, leave_types, current_year
            )
            hol_created = self._seed_holidays(current_year)

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed complete (created: departments={dept_created}, "
                f"leave_types={lt_created}, employees={emp_created}, "
                f"balances={bal_created}, holidays={hol_created})."
            )
        )

    def _seed_departments(self):
        departments = {}
        created_count = 0
        for name in DEPARTMENT_NAMES:
            dept, created = Department.objects.get_or_create(name=name)
            departments[name] = dept
            created_count += int(created)
        return departments, created_count

    def _seed_leave_types(self):
        leave_types = []
        created_count = 0
        for name, default_days, requires_balance in LEAVE_TYPE_SPECS:
            lt, created = LeaveType.objects.get_or_create(
                name=name,
                defaults={
                    "default_days_per_year": default_days,
                    "requires_balance": requires_balance,
                },
            )
            leave_types.append(lt)
            created_count += int(created)
        return leave_types, created_count

    def _seed_employees(self, departments, default_join_date, dev_password):
        employees_by_code = {}
        created_count = 0

        for code, email, first_name, last_name, role, dept_name, _ in EMPLOYEE_SPECS:
            is_admin = role == EmployeeRole.ADMIN
            emp, created = Employee.objects.get_or_create(
                email=email,
                defaults={
                    "first_name": first_name,
                    "last_name": last_name,
                    "employee_code": code,
                    "role": role,
                    "department": departments[dept_name],
                    "join_date": default_join_date,
                    "is_active": True,
                    "is_staff": is_admin,
                    "is_superuser": is_admin,
                },
            )
            if created:
                emp.set_password(dev_password)
                emp.save(update_fields=["password"])
                created_count += 1
            employees_by_code[code] = emp

        for code, _, _, _, _, _, manager_code in EMPLOYEE_SPECS:
            if not manager_code:
                continue
            emp = employees_by_code[code]
            manager = employees_by_code[manager_code]
            if emp.manager_id != manager.id:
                emp.manager = manager
                emp.save(update_fields=["manager"])

        return list(employees_by_code.values()), created_count

    def _seed_leave_balances(self, employees, leave_types, year):
        created_count = 0
        balance_types = [lt for lt in leave_types if lt.requires_balance]
        for emp in employees:
            for lt in balance_types:
                _, created = LeaveBalance.objects.get_or_create(
                    employee=emp,
                    leave_type=lt,
                    year=year,
                    defaults={
                        "total_days": lt.default_days_per_year,
                        "used_days": 0,
                    },
                )
                created_count += int(created)
        return created_count

    def _seed_holidays(self, year):
        holiday_specs = (
            (date(year, 1, 26), "Republic Day"),
            (date(year, 8, 15), "Independence Day"),
            (date(year, 10, 2), "Gandhi Jayanti"),
        )
        created_count = 0
        for holiday_date, name in holiday_specs:
            _, created = Holiday.objects.get_or_create(
                holiday_date=holiday_date,
                defaults={"name": name},
            )
            created_count += int(created)
        return created_count
