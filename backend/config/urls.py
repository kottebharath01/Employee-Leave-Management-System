from django.contrib import admin
from django.urls import include, path

from config.views import api_v1_status, health_check

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health_check, name="health-check"),
    path("api/v1/", api_v1_status, name="api-v1-status"),
    path("api/v1/auth/", include("accounts.urls")),
    path("api/v1/leaves/", include("leaves.urls")),
    path("api/v1/approvals/", include("approvals.urls")),
    path("api/v1/notifications/", include("notifications.urls")),
]
