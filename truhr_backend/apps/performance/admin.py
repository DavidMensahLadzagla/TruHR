from django.contrib import admin

from .models import (
    CalibrationSession,
    Competency,
    CompetencyFramework,
    CompetencyRating,
    ContinuousFeedback,
    Goal,
    GoalUpdate,
    KeyResult,
    PerformanceReview,
    PIP,
    PIPMilestone,
    ReviewCycle,
    ReviewParticipant,
    ReviewSection,
)


@admin.register(CompetencyFramework)
class CompetencyFrameworkAdmin(admin.ModelAdmin):
    list_display = ["name", "organization", "is_default", "is_active"]
    list_filter = ["is_default", "is_active", "organization"]
    search_fields = ["name"]


@admin.register(Competency)
class CompetencyAdmin(admin.ModelAdmin):
    list_display = ["name", "framework", "weight", "order", "is_active"]
    list_filter = ["is_active", "framework"]
    search_fields = ["name"]


@admin.register(ReviewCycle)
class ReviewCycleAdmin(admin.ModelAdmin):
    list_display = ["name", "organization", "cycle_type", "status", "cycle_start", "cycle_end"]
    list_filter = ["status", "cycle_type", "organization"]
    search_fields = ["name"]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(ReviewParticipant)
class ReviewParticipantAdmin(admin.ModelAdmin):
    list_display = ["employee", "cycle", "is_active"]
    list_filter = ["is_active", "cycle"]


@admin.register(PerformanceReview)
class PerformanceReviewAdmin(admin.ModelAdmin):
    list_display = ["employee", "cycle", "status", "manager_overall_rating", "calibrated_rating"]
    list_filter = ["status", "cycle"]
    search_fields = ["employee__email", "employee__first_name", "employee__last_name"]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(ReviewSection)
class ReviewSectionAdmin(admin.ModelAdmin):
    list_display = ["review", "section_type", "reviewer", "is_submitted"]
    list_filter = ["section_type", "is_submitted"]


@admin.register(CompetencyRating)
class CompetencyRatingAdmin(admin.ModelAdmin):
    list_display = ["section", "competency", "rating"]
    list_filter = ["rating"]


class KeyResultInline(admin.TabularInline):
    model = KeyResult
    extra = 0
    fields = ["title", "kr_type", "target_value", "current_value", "weight", "is_active"]


@admin.register(Goal)
class GoalAdmin(admin.ModelAdmin):
    list_display = ["title", "employee", "goal_type", "status", "progress", "due_date"]
    list_filter = ["status", "goal_type", "visibility"]
    search_fields = ["title", "employee__email"]
    inlines = [KeyResultInline]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(GoalUpdate)
class GoalUpdateAdmin(admin.ModelAdmin):
    list_display = ["goal", "author", "update_date", "new_status"]
    readonly_fields = ["update_date", "created_at"]


@admin.register(ContinuousFeedback)
class ContinuousFeedbackAdmin(admin.ModelAdmin):
    list_display = ["giver", "receiver", "feedback_type", "is_public", "created_at"]
    list_filter = ["feedback_type", "is_public"]
    search_fields = ["giver__email", "receiver__email"]


class PIPMilestoneInline(admin.TabularInline):
    model = PIPMilestone
    extra = 0
    fields = ["title", "due_date", "status", "order"]


@admin.register(PIP)
class PIPAdmin(admin.ModelAdmin):
    list_display = ["employee", "manager", "status", "start_date", "end_date"]
    list_filter = ["status"]
    search_fields = ["employee__email", "employee__first_name"]
    inlines = [PIPMilestoneInline]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(CalibrationSession)
class CalibrationSessionAdmin(admin.ModelAdmin):
    list_display = ["name", "cycle", "facilitator", "scheduled_at", "is_completed"]
    list_filter = ["is_completed"]
    search_fields = ["name"]
