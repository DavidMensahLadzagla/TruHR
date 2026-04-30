from django.urls import path

from . import views

urlpatterns = [
    path("sync-user/", views.UserSyncView.as_view(), name="sync-user"),
]
