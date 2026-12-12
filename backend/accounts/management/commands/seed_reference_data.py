from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.management.commands.seed_dev_data import (
    DEPARTMENT_NAMES,
    LEAVE_TYPE_SPECS,
)
from departments.models import Department
from holidays.models import Holiday
from leaves.models import LeaveType

MIN_YEAR = 2000
MAX_YEAR = 2100


def resolve_target_year(raw_year):
    """Return validated calendar year (2000-2100), defaulting to current year."""
    year = timezone.localdate().year if raw_year is None else raw_year
    if not MIN_YEAR <= year <= MAX_YEAR:
        raise CommandError(f"Year must be between {MIN_YEAR} and {MAX_YEAR}.")
    return year


class Command(BaseCommand):
    help = "Seed idempotent reference data (departments, leave types, holidays)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--year",
            type=int,
            default=None,
            help="Calendar year for holidays (2000-2100, defaults to current year).",
        )

    def handle(self, *args, **options):
        year = resolve_target_year(options["year"])

        with transaction.atomic():
            dept_created = self._seed_departments()
            lt_created = self._seed_leave_types()
            hol_created = self._seed_holidays(year)

        self.stdout.write(
            self.style.SUCCESS(
                f"Reference data complete (created: departments={dept_created}, "
                f"leave_types={lt_created}, holidays={hol_created})."
            )
        )

    def _seed_departments(self):
        created_count = 0
        for name in DEPARTMENT_NAMES:
            _, created = Department.objects.get_or_create(name=name)
            created_count += int(created)
        return created_count

    def _seed_leave_types(self):
        created_count = 0
        for name, default_days, requires_balance in LEAVE_TYPE_SPECS:
            _, created = LeaveType.objects.get_or_create(
                name=name,
                defaults={
                    "default_days_per_year": default_days,
                    "requires_balance": requires_balance,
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
