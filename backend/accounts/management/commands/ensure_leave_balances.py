from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.management.commands.seed_reference_data import resolve_target_year
from accounts.models import Employee
from leaves.models import LeaveBalance, LeaveType


class Command(BaseCommand):
    help = "Ensure missing leave balance rows exist for active employees for a year."

    def add_arguments(self, parser):
        parser.add_argument(
            "--year",
            type=int,
            default=None,
            help="Target leave balance year (2000-2100, defaults to current year).",
        )

    def handle(self, *args, **options):
        year = resolve_target_year(options["year"])
        created_count = 0

        with transaction.atomic():
            active_employees = list(
                Employee.objects.filter(is_active=True).order_by("id")
            )
            tracked_types = list(
                LeaveType.objects.filter(requires_balance=True).order_by("id")
            )
            for employee in active_employees:
                for leave_type in tracked_types:
                    _, created = LeaveBalance.objects.get_or_create(
                        employee=employee,
                        leave_type=leave_type,
                        year=year,
                        defaults={
                            "total_days": leave_type.default_days_per_year,
                            "used_days": 0,
                        },
                    )
                    created_count += int(created)

        self.stdout.write(
            self.style.SUCCESS(
                f"Leave balances ensured for {year} (created: {created_count})."
            )
        )
