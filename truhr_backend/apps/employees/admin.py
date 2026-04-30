from django.contrib import admin

from .models import Document, EmergencyContact, EmployeeProfile, EmploymentHistory


class EmergencyContactInline(admin.TabularInline):
    model = EmergencyContact
    extra = 0


class EmploymentHistoryInline(admin.TabularInline):
    model = EmploymentHistory
    extra = 0
    readonly_fields = ("created_at",)


@admin.register(EmployeeProfile)
class EmployeeProfileAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "employee_id",
        "department",
        "employment_status",
        "employment_type",
        "hire_date",
    )
    list_filter = ("employment_status", "employment_type", "department")
    search_fields = ("user__email", "user__first_name", "user__last_name", "employee_id")
    inlines = [EmergencyContactInline, EmploymentHistoryInline]
    readonly_fields = ("id", "created_at", "updated_at", "search_vector")


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("name", "employee", "category", "file_name", "created_at")
    list_filter = ("category",)
    search_fields = ("name", "employee__user__email")
