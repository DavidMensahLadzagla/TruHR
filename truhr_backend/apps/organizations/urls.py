from django.urls import path

from . import views

app_name = "organizations"

urlpatterns = [
    path("current/", views.CurrentOrganizationView.as_view(), name="current"),
    path("current/branding/", views.OrganizationBrandingView.as_view(), name="branding"),
    path("lookup/<str:code>/", views.OrganizationLookupView.as_view(), name="lookup"),
]
