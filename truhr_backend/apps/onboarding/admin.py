from django.contrib import admin

from .models import (
    EquipmentAssignment,
    ExitInterview,
    KnowledgeTransferItem,
    OnboardingTask,
    OnboardingTemplate,
    OnboardingTemplateTask,
    OnboardingWorkflow,
)


class OnboardingTemplateTaskInline(admin.TabularInline):
    model = OnboardingTemplateTask
    extra = 1
    fields = ["title", "stakeholder", "priority", "due_days_offset", "order", "is_active"]


@admin.register(OnboardingTemplate)
class OnboardingTemplateAdmin(admin.ModelAdmin):
    list_display = ["name", "workflow_type", "department", "is_active", "organization"]
    list_filter = ["workflow_type", "is_active", "organization"]
    search_fields = ["name"]
    inlines = [OnboardingTemplateTaskInline]


class OnboardingTaskInline(admin.TabularInline):
    model = OnboardingTask
    extra = 0
    fields = ["title", "stakeholder", "assigned_to", "status", "due_date", "order"]
    readonly_fields = ["completed_at", "completed_by"]


@admin.register(OnboardingWorkflow)
class OnboardingWorkflowAdmin(admin.ModelAdmin):
    list_display = [
        "employee", "workflow_type", "status", "target_start_date",
        "progress_percentage", "organization",
    ]
    list_filter = ["workflow_type", "status", "organization"]
    search_fields = ["employee__user__first_name", "employee__user__last_name"]
    inlines = [OnboardingTaskInline]


@admin.register(OnboardingTask)
class OnboardingTaskAdmin(admin.ModelAdmin):
    list_display = [
        "title", "workflow", "stakeholder", "assigned_to", "status", "due_date",
    ]
    list_filter = ["status", "stakeholder", "priority"]
    search_fields = ["title"]


@admin.register(EquipmentAssignment)
class EquipmentAssignmentAdmin(admin.ModelAdmin):
    list_display = [
        "name", "category", "employee", "status", "serial_number", "assigned_date",
    ]
    list_filter = ["status", "category", "organization"]
    search_fields = ["name", "serial_number", "asset_tag"]


@admin.register(ExitInterview)
class ExitInterviewAdmin(admin.ModelAdmin):
    list_display = [
        "employee", "conducted_by", "interview_date", "primary_reason",
        "overall_satisfaction",
    ]
    list_filter = ["primary_reason", "organization"]


@admin.register(KnowledgeTransferItem)
class KnowledgeTransferItemAdmin(admin.ModelAdmin):
    list_display = [
        "topic", "departing_employee", "receiving_employee", "status", "due_date",
    ]
    list_filter = ["status"]
    search_fields = ["topic"]
