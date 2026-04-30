from django.urls import path

from . import views

app_name = "departments"

urlpatterns = [
    # Departments
    path("", views.DepartmentListCreateView.as_view(), name="department-list"),
    path("tree/", views.DepartmentTreeView.as_view(), name="department-tree"),
    path("<uuid:pk>/", views.DepartmentDetailView.as_view(), name="department-detail"),
    # Locations
    path("locations/", views.LocationListCreateView.as_view(), name="location-list"),
    path("locations/<uuid:pk>/", views.LocationDetailView.as_view(), name="location-detail"),
    # Job Titles
    path("job-titles/", views.JobTitleListCreateView.as_view(), name="jobtitle-list"),
    path("job-titles/<uuid:pk>/", views.JobTitleDetailView.as_view(), name="jobtitle-detail"),
    # Cost Centers
    path("cost-centers/", views.CostCenterListCreateView.as_view(), name="costcenter-list"),
    path("cost-centers/<uuid:pk>/", views.CostCenterDetailView.as_view(), name="costcenter-detail"),
    # Positions
    path("positions/", views.PositionListCreateView.as_view(), name="position-list"),
    path("positions/<uuid:pk>/", views.PositionDetailView.as_view(), name="position-detail"),
    # Teams
    path("teams/", views.TeamListCreateView.as_view(), name="team-list"),
    path("teams/<uuid:pk>/", views.TeamDetailView.as_view(), name="team-detail"),
    path("teams/<uuid:pk>/add-members/", views.TeamAddMembersView.as_view(), name="team-add-members"),
    path("teams/<uuid:pk>/remove-members/", views.TeamRemoveMembersView.as_view(), name="team-remove-members"),
]
