from django.urls import path

from . import views

app_name = "employees"

urlpatterns = [
    # Employee profiles
    path("", views.EmployeeListCreateView.as_view(), name="employee-list"),
    path("search/", views.EmployeeSearchView.as_view(), name="employee-search"),
    path("org-chart/", views.OrgChartView.as_view(), name="org-chart"),
    path("<uuid:pk>/", views.EmployeeDetailView.as_view(), name="employee-detail"),
    # Emergency contacts
    path(
        "<uuid:employee_pk>/emergency-contacts/",
        views.EmergencyContactListCreateView.as_view(),
        name="emergency-contact-list",
    ),
    path(
        "<uuid:employee_pk>/emergency-contacts/<uuid:pk>/",
        views.EmergencyContactDetailView.as_view(),
        name="emergency-contact-detail",
    ),
    # Employment history
    path(
        "<uuid:employee_pk>/history/",
        views.EmploymentHistoryListCreateView.as_view(),
        name="employment-history-list",
    ),
    path(
        "<uuid:employee_pk>/history/<uuid:pk>/",
        views.EmploymentHistoryDetailView.as_view(),
        name="employment-history-detail",
    ),
    # Documents
    path(
        "<uuid:employee_pk>/documents/",
        views.DocumentListCreateView.as_view(),
        name="document-list",
    ),
    path(
        "<uuid:employee_pk>/documents/<uuid:pk>/",
        views.DocumentDetailView.as_view(),
        name="document-detail",
    ),
]
