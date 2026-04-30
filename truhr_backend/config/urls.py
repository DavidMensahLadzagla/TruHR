from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/organizations/", include("apps.organizations.urls")),
    path("api/v1/employees/", include("apps.employees.urls")),
    path("api/v1/departments/", include("apps.departments.urls")),
    path("api/v1/leave/", include("apps.leave.urls")),
    path("api/v1/notifications/", include("apps.notifications.urls")),
    path("api/v1/onboarding/", include("apps.onboarding.urls")),
    path("api/v1/recruitment/", include("apps.recruitment.urls")),
    path("api/v1/payroll/", include("apps.payroll.urls")),
    path("api/v1/performance/", include("apps.performance.urls")),
    path("api/v1/learning/", include("apps.learning.urls")),
    path("api/internal/", include("apps.accounts.internal_urls")),
    path("health/", lambda r: __import__("django.http", fromlist=["JsonResponse"]).JsonResponse({"status": "ok"})),
]
