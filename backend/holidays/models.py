from django.db import models


class Holiday(models.Model):
    """Company holiday excluded from leave working-day counts."""

    name = models.CharField(max_length=120)
    holiday_date = models.DateField(unique=True)

    class Meta:
        ordering = ["holiday_date"]

    def __str__(self):
        return f"{self.name} ({self.holiday_date})"
