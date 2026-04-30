from rest_framework import serializers

from apps.accounts.serializers import UserListSerializer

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


# --- Pipeline Stages ---


class PipelineStageSerializer(serializers.ModelSerializer):
    application_count = serializers.SerializerMethodField()

    class Meta:
        model = PipelineStage
        fields = [
            "id",
            "name",
            "order",
            "color",
            "is_terminal",
            "is_rejection",
            "is_default",
            "is_active",
            "application_count",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def get_application_count(self, obj):
        return getattr(obj, "_application_count", 0)


# --- Jobs ---


class JobSerializer(serializers.ModelSerializer):
    hiring_manager_detail = UserListSerializer(source="hiring_manager", read_only=True)
    recruiter_detail = UserListSerializer(source="recruiter", read_only=True)
    remaining_openings = serializers.IntegerField(read_only=True)
    application_count = serializers.SerializerMethodField()

    class Meta:
        model = Job
        fields = [
            "id",
            "title",
            "slug",
            "description",
            "requirements",
            "responsibilities",
            "benefits",
            "department",
            "position",
            "location",
            "is_remote",
            "employment_type",
            "experience_level",
            "status",
            "visibility",
            "salary_min",
            "salary_max",
            "salary_currency",
            "show_salary",
            "openings",
            "filled",
            "remaining_openings",
            "hiring_manager",
            "hiring_manager_detail",
            "recruiter",
            "recruiter_detail",
            "published_at",
            "closing_date",
            "meta_title",
            "meta_description",
            "skills",
            "application_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "slug", "filled", "published_at", "created_at", "updated_at"]

    def get_application_count(self, obj):
        return getattr(obj, "_application_count", obj.applications.count())


class JobListSerializer(serializers.ModelSerializer):
    """Lightweight job list serializer."""

    remaining_openings = serializers.IntegerField(read_only=True)

    class Meta:
        model = Job
        fields = [
            "id",
            "title",
            "department",
            "location",
            "is_remote",
            "employment_type",
            "experience_level",
            "status",
            "openings",
            "filled",
            "remaining_openings",
            "published_at",
            "closing_date",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class CareerPageJobSerializer(serializers.ModelSerializer):
    """Public-facing job serializer for the career page (no internal data)."""

    department_name = serializers.CharField(source="department.name", default="")
    location_name = serializers.CharField(source="location.name", default="")

    class Meta:
        model = Job
        fields = [
            "id",
            "title",
            "slug",
            "description",
            "requirements",
            "responsibilities",
            "benefits",
            "department_name",
            "location_name",
            "is_remote",
            "employment_type",
            "experience_level",
            "salary_min",
            "salary_max",
            "salary_currency",
            "show_salary",
            "skills",
            "published_at",
            "closing_date",
        ]


# --- Applications ---


class ApplicationSerializer(serializers.ModelSerializer):
    candidate_full_name = serializers.CharField(read_only=True)
    stage_detail = PipelineStageSerializer(source="stage", read_only=True)
    referrer_detail = UserListSerializer(source="referrer", read_only=True)
    job_title = serializers.CharField(source="job.title", read_only=True)

    class Meta:
        model = Application
        fields = [
            "id",
            "job",
            "job_title",
            "stage",
            "stage_detail",
            "candidate_first_name",
            "candidate_last_name",
            "candidate_full_name",
            "candidate_email",
            "candidate_phone",
            "candidate_location",
            "candidate_linkedin_url",
            "candidate_portfolio_url",
            "resume_url",
            "cover_letter",
            "parsed_resume_data",
            "ai_match_score",
            "source",
            "referrer",
            "referrer_detail",
            "is_active",
            "rejected_at",
            "rejection_reason",
            "hired_at",
            "internal_notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "parsed_resume_data",
            "ai_match_score",
            "rejected_at",
            "hired_at",
            "created_at",
            "updated_at",
        ]


class ApplicationListSerializer(serializers.ModelSerializer):
    """Lightweight for Kanban board."""

    candidate_full_name = serializers.CharField(read_only=True)
    stage_detail = PipelineStageSerializer(source="stage", read_only=True)

    class Meta:
        model = Application
        fields = [
            "id",
            "job",
            "stage",
            "stage_detail",
            "candidate_first_name",
            "candidate_last_name",
            "candidate_full_name",
            "candidate_email",
            "source",
            "ai_match_score",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class PublicApplicationSerializer(serializers.ModelSerializer):
    """For public career page submissions (minimal fields)."""

    class Meta:
        model = Application
        fields = [
            "candidate_first_name",
            "candidate_last_name",
            "candidate_email",
            "candidate_phone",
            "candidate_location",
            "candidate_linkedin_url",
            "candidate_portfolio_url",
            "resume_url",
            "resume_storage_path",
            "cover_letter",
            "source",
        ]


class MoveApplicationSerializer(serializers.Serializer):
    """For moving an application between pipeline stages."""

    stage_id = serializers.UUIDField()
    notes = serializers.CharField(required=False, default="")


# --- Stage Transitions ---


class StageTransitionSerializer(serializers.ModelSerializer):
    from_stage_name = serializers.CharField(source="from_stage.name", default="")
    to_stage_name = serializers.CharField(source="to_stage.name", default="")
    moved_by_detail = UserListSerializer(source="moved_by", read_only=True)

    class Meta:
        model = StageTransition
        fields = [
            "id",
            "from_stage",
            "from_stage_name",
            "to_stage",
            "to_stage_name",
            "moved_by",
            "moved_by_detail",
            "notes",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


# --- Interviews ---


class InterviewSerializer(serializers.ModelSerializer):
    interviewer_details = UserListSerializer(
        source="interviewers", many=True, read_only=True
    )
    organizer_detail = UserListSerializer(source="organizer", read_only=True)
    candidate_name = serializers.CharField(
        source="application.candidate_full_name", read_only=True
    )
    job_title = serializers.CharField(source="application.job.title", read_only=True)

    class Meta:
        model = Interview
        fields = [
            "id",
            "application",
            "candidate_name",
            "job_title",
            "interview_type",
            "status",
            "scheduled_at",
            "duration_minutes",
            "location",
            "meeting_link",
            "google_event_id",
            "outlook_event_id",
            "interviewers",
            "interviewer_details",
            "organizer",
            "organizer_detail",
            "notes",
            "candidate_feedback",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "google_event_id", "outlook_event_id", "created_at", "updated_at"]


# --- Scorecards ---


class ScorecardSerializer(serializers.ModelSerializer):
    reviewer_detail = UserListSerializer(source="reviewer", read_only=True)
    candidate_name = serializers.CharField(
        source="application.candidate_full_name", read_only=True
    )

    class Meta:
        model = Scorecard
        fields = [
            "id",
            "interview",
            "application",
            "candidate_name",
            "reviewer",
            "reviewer_detail",
            "recommendation",
            "overall_rating",
            "criteria_ratings",
            "strengths",
            "concerns",
            "overall_comments",
            "is_submitted",
            "submitted_at",
            "created_at",
        ]
        read_only_fields = ["id", "reviewer", "submitted_at", "created_at"]


# --- Offer Letters ---


class OfferLetterSerializer(serializers.ModelSerializer):
    candidate_name = serializers.CharField(
        source="application.candidate_full_name", read_only=True
    )
    approved_by_detail = UserListSerializer(source="approved_by", read_only=True)

    class Meta:
        model = OfferLetter
        fields = [
            "id",
            "application",
            "candidate_name",
            "status",
            "position_title",
            "department",
            "salary_amount",
            "salary_currency",
            "salary_period",
            "start_date",
            "employment_type",
            "benefits_description",
            "additional_terms",
            "document_url",
            "signed_document_url",
            "approved_by",
            "approved_by_detail",
            "approved_at",
            "sent_at",
            "expires_at",
            "responded_at",
            "decline_reason",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "approved_by",
            "approved_at",
            "sent_at",
            "responded_at",
            "created_at",
            "updated_at",
        ]


# --- Career Page ---


class CareerPageSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = CareerPageSettings
        fields = [
            "id",
            "headline",
            "subheadline",
            "hero_image_url",
            "about_text",
            "culture_text",
            "benefits_text",
            "custom_sections",
            "meta_title",
            "meta_description",
            "show_salary_ranges",
            "show_department_filter",
            "show_location_filter",
            "primary_color",
            "is_published",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


# --- Analytics ---


class RecruitmentAnalyticsSerializer(serializers.Serializer):
    """Serializer for recruitment analytics endpoint."""

    total_jobs = serializers.IntegerField()
    open_jobs = serializers.IntegerField()
    total_applications = serializers.IntegerField()
    applications_this_month = serializers.IntegerField()
    average_time_to_hire_days = serializers.DecimalField(
        max_digits=6, decimal_places=1, allow_null=True
    )
    source_breakdown = serializers.DictField()
    stage_breakdown = serializers.DictField()
    offers_sent = serializers.IntegerField()
    offers_accepted = serializers.IntegerField()
    offer_acceptance_rate = serializers.DecimalField(
        max_digits=5, decimal_places=1, allow_null=True
    )
