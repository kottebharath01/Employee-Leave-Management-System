from django.contrib import admin

from holidays.models import Holiday


@admin.register(Holiday)
class HolidayAdmin(admin.ModelAdmin):
    list_display = ("name", "holiday_date")
    search_fields = ("name",)
    ordering = ("holiday_date",)
