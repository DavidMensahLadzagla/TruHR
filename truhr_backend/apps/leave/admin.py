from django.contrib import admin

from .models import (
    AttendanceRecord,
    Holiday,
    LeaveApproval,
    LeaveBalance,
    LeavePolicy,
    LeaveRequest,
    LeaveType,
)


@admin.register(LeaveType)
class LeaveTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "is_paid", "requires_approval", "is_active")
    list_filter = ("is_paid", "requires_approval", "is_active")


@admin.register(LeavePolicy)
class LeavePolicyAdmin(admin.ModelAdmin):
    list_display = ("name", "leave_type", "days_per_year", "accrual_frequency", "is_active")
    list_filter = ("accrual_frequency", "is_active")


class LeaveApprovalInline(admin.TabularInline):
    model = LeaveApproval
    extra = 0


@admin.register(LeaveRequest)
class LeaveRequestAdmin(admin.ModelAdmin):
    list_display = (
        "employee",
        "leave_type",
        "start_date",
        "end_date",
        "days_requested",
        "status",
    )
    list_filter = ("status", "leave_type")
    inlines = [LeaveApprovalInline]


@admin.register(LeaveBalance)
class LeaveBalanceAdmin(admin.ModelAdmin):
    list_display = ("employee", "leave_type", "year", "entitled_days", "used_days")
    list_filter = ("year", "leave_type")


@admin.register(Holiday)
class HolidayAdmin(admin.ModelAdmin):
    list_display = ("name", "date", "is_recurring", "location", "is_active")
    list_filter = ("is_recurring", "is_active")


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ("employee", "date", "status", "clock_in", "clock_out")
    list_filter = ("status", "date")
