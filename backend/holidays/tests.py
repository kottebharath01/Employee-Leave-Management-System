from datetime import date

from django.db import IntegrityError
from django.test import TestCase

from holidays.models import Holiday


class HolidayModelTests(TestCase):
    def test_duplicate_holiday_date_raises_integrity_error(self):
        Holiday.objects.create(name="New Year", holiday_date=date(2026, 1, 1))
        with self.assertRaises(IntegrityError):
            Holiday.objects.create(name="Duplicate", holiday_date=date(2026, 1, 1))
