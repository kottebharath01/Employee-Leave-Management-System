from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.management.commands.seed_dev_data import (
    EMPLOYEE_SPECS,
    PLACEHOLDER_SEED_PASSWORD,
)
from accounts.models import Employee

SEEDED_EMAILS = tuple(spec[1] for spec in EMPLOYEE_SPECS)


class Command(BaseCommand):
    help = "Reset passwords for the 11 seeded dev accounts when DEBUG is True."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "reset_dev_passwords refuses to run when DEBUG is False."
            )

        dev_password = getattr(settings, "SEED_DEV_PASSWORD", "").strip()
        if not dev_password or dev_password == PLACEHOLDER_SEED_PASSWORD:
            raise CommandError(
                "SEED_DEV_PASSWORD must be set in backend/.env to a non-placeholder value."
            )

        with transaction.atomic():
            employees = list(
                Employee.objects.filter(email__in=SEEDED_EMAILS)
                # Defense-in-depth: never reset superuser 2726 even if an email overlapped.
                .exclude(employee_code="2726").order_by("id")
            )
            for emp in employees:
                emp.set_password(dev_password)
                emp.save(update_fields=["password"])

        updated_emails = {emp.email for emp in employees}
        missing_emails = [
            email for email in SEEDED_EMAILS if email not in updated_emails
        ]
        if missing_emails:
            self.stderr.write(
                self.style.WARNING(
                    f"Warning: {len(missing_emails)} seeded account(s) missing: "
                    f"{', '.join(missing_emails)}"
                )
            )

        self.stdout.write(
            self.style.SUCCESS(f"Passwords reset for {len(employees)} accounts.")
        )
