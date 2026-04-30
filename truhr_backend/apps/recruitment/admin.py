from django.contrib import admin

from .models import (
    Application,
    CareerPageSettings,
    Interview,
    Job,
    OfferLetter,
    PipelineStage,
    Scorecard,
    StageTransition,
)


@admin.register(PipelineStage)
class PipelineStageAdmin(admin.ModelAdmin):
    list_display = ["name", "order", "is_default", "is_terminal", "is_rejection", "is_active", "organization"]
    list_filter = ["is_terminal", "is_rejection", "is_default", "is_active", "organization"]
    ordering = ["organization", "order"]


class ApplicationInline(admin.TabularInline):
    model = Application
    extra = 0
    fields = ["candidate_first_name", "candidate_last_name", "candidate_email", "stage", "source", "is_active"]
    readonly_fields = ["created_at"]
    show_change_link = True


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = [
        "title", "department", "status", "employment_type",
        "openings", "filled", "published_at", "organization",
    ]
    list_filter = ["status", "employment_type", "visibility", "experience_level", "organization"]
    search_fields = ["title", "description"]
    prepopulated_fields = {"slug": ("title",)}
    inlines = [ApplicationInline]


class StageTransitionInline(admin.TabularInline):
    model = StageTransition
    extra = 0
    fields = ["from_stage", "to_stage", "moved_by", "notes", "created_at"]
    readonly_fields = ["created_at"]


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = [
        "candidate_full_name", "job", "stage", "source",
        "ai_match_score", "is_active", "created_at",
    ]
    list_filter = ["stage", "source", "is_active", "organization"]
    search_fields = ["candidate_first_name", "candidate_last_name", "candidate_email"]
    inlines = [StageTransitionInline]


@admin.register(StageTransition)
class StageTransitionAdmin(admin.ModelAdmin):
    list_display = ["application", "from_stage", "to_stage", "moved_by", "created_at"]
    list_filter = ["organization"]
    readonly_fields = ["created_at"]


@admin.register(Interview)
class InterviewAdmin(admin.ModelAdmin):
    list_display = [
        "application", "interview_type", "status",
        "scheduled_at", "duration_minutes", "organizer",
    ]
    list_filter = ["status", "interview_type", "organization"]
    search_fields = ["application__candidate_first_name", "application__candidate_last_name"]
    filter_horizontal = ["interviewers"]


@admin.register(Scorecard)
class ScorecardAdmin(admin.ModelAdmin):
    list_display = [
        "reviewer", "application", "interview",
        "recommendation", "overall_rating", "is_submitted",
    ]
    list_filter = ["recommendation", "is_submitted", "organization"]


@admin.register(OfferLetter)
class OfferLetterAdmin(admin.ModelAdmin):
    list_display = [
        "application", "position_title", "status",
        "salary_amount", "salary_currency", "start_date",
        "approved_by", "sent_at",
    ]
    list_filter = ["status", "employment_type", "organization"]
    search_fields = ["application__candidate_first_name", "application__candidate_last_name", "position_title"]


@admin.register(CareerPageSettings)
class CareerPageSettingsAdmin(admin.ModelAdmin):
    list_display = ["organization", "headline", "is_published"]
    list_filter = ["is_published"]
