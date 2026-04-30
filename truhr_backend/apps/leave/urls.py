from django.urls import path

from . import views

app_name = "leave"

urlpatterns = [
    # Leave Types
    path("types/", views.LeaveTypeListCreateView.as_view(), name="type-list"),
    path("types/<uuid:pk>/", views.LeaveTypeDetailView.as_view(), name="type-detail"),
    # Leave Policies
    path("policies/", views.LeavePolicyListCreateView.as_view(), name="policy-list"),
    path("policies/<uuid:pk>/", views.LeavePolicyDetailView.as_view(), name="policy-detail"),
    # Leave Balances
    path("balances/", views.LeaveBalanceListView.as_view(), name="balance-list"),
    # Leave Requests
    path("requests/", views.LeaveRequestListView.as_view(), name="request-list"),
    path("requests/create/", views.LeaveRequestCreateView.as_view(), name="request-create"),
    path("requests/<uuid:pk>/", views.LeaveRequestDetailView.as_view(), name="request-detail"),
    path("requests/<uuid:pk>/approve/", views.LeaveRequestApproveView.as_view(), name="request-approve"),
    path("requests/<uuid:pk>/reject/", views.LeaveRequestRejectView.as_view(), name="request-reject"),
    path("requests/<uuid:pk>/cancel/", views.LeaveRequestCancelView.as_view(), name="request-cancel"),
    # Team Calendar
    path("calendar/", views.TeamCalendarView.as_view(), name="team-calendar"),
    # Holidays
    path("holidays/", views.HolidayListCreateView.as_view(), name="holiday-list"),
    path("holidays/<uuid:pk>/", views.HolidayDetailView.as_view(), name="holiday-detail"),
    # Attendance
    path("attendance/", views.AttendanceRecordListCreateView.as_view(), name="attendance-list"),
    path("attendance/<uuid:pk>/", views.AttendanceRecordDetailView.as_view(), name="attendance-detail"),
    path("attendance/clock-in/", views.ClockInView.as_view(), name="clock-in"),
    path("attendance/clock-out/", views.ClockOutView.as_view(), name="clock-out"),
]
