from django.utils import timezone
from rest_framework import serializers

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


# ---------------------------------------------------------------------------
# Competency Framework
# ---------------------------------------------------------------------------


class CompetencySerializer(serializers.ModelSerializer):
    class Meta:
        model = Competency
        fields = [
            "id", "name", "description", "level_descriptors",
            "weight", "order", "is_active",
        ]


class CompetencyFrameworkListSerializer(serializers.ModelSerializer):
    competency_count = serializers.IntegerField(source="competencies.count", read_only=True)

    class Meta:
        model = CompetencyFramework
        fields = [
            "id", "name", "description", "is_default",
            "is_active", "competency_count", "created_at",
        ]


class CompetencyFrameworkDetailSerializer(serializers.ModelSerializer):
    competencies = CompetencySerializer(many=True, read_only=True)

    class Meta:
        model = CompetencyFramework
        fields = "__all__"


class CompetencyFrameworkWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompetencyFramework
        fields = ["name", "description", "applicable_job_families", "is_default", "is_active"]

    def validate(self, attrs):
        if attrs.get("is_default"):
            org = self.context["request"].user.organization
            existing = CompetencyFramework.objects.filter(
                organization=org, is_default=True, is_active=True
            )
            if self.instance:
                existing = existing.exclude(pk=self.instance.pk)
            if existing.exists():
                raise serializers.ValidationError(
                    "An organization can only have one default competency framework. "
                    "Unset the current default before setting a new one."
                )
        return attrs


class CompetencyWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Competency
        fields = ["framework", "name", "description", "level_descriptors", "weight", "order", "is_active"]

    def validate_level_descriptors(self, value):
        if not isinstance(value, list) or len(value) != 5:
            raise serializers.ValidationError("level_descriptors must be a list of exactly 5 items.")
        required_keys = {"level", "label", "description"}
        for i, item in enumerate(value):
            if not isinstance(item, dict) or not required_keys.issubset(item.keys()):
                raise serializers.ValidationError(
                    f"Item {i} must have 'level', 'label', and 'description' keys."
                )
        return value


# ---------------------------------------------------------------------------
# Review Cycle
# ---------------------------------------------------------------------------


class ReviewCycleListSerializer(serializers.ModelSerializer):
    participant_count = serializers.SerializerMethodField()

    class Meta:
        model = ReviewCycle
        fields = [
            "id", "name", "cycle_type", "status", "cycle_start", "cycle_end",
            "self_review_deadline", "manager_review_deadline", "is_active",
            "participant_count", "created_at",
        ]

    def get_participant_count(self, obj):
        return obj.participants.filter(is_active=True).count()


class ReviewCycleDetailSerializer(serializers.ModelSerializer):
    framework_name = serializers.CharField(source="framework.name", read_only=True)

    class Meta:
        model = ReviewCycle
        fields = "__all__"


class ReviewCycleWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReviewCycle
        fields = [
            "name", "description", "cycle_type", "framework",
            "cycle_start", "cycle_end",
            "self_review_deadline", "manager_review_deadline",
            "peer_review_deadline", "calibration_deadline",
            "include_self_review", "include_peer_review", "include_skip_level_review",
            "peer_review_count", "include_goals", "include_competencies",
            "share_manager_ratings", "share_peer_ratings",
        ]

    def validate(self, attrs):
        start = attrs.get("cycle_start")
        end = attrs.get("cycle_end")
        if start and end and end <= start:
            raise serializers.ValidationError("cycle_end must be after cycle_start.")
        return attrs


# ---------------------------------------------------------------------------
# Review Participant
# ---------------------------------------------------------------------------


class ReviewParticipantSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.get_full_name", read_only=True)
    employee_email = serializers.CharField(source="employee.email", read_only=True)

    class Meta:
        model = ReviewParticipant
        fields = [
            "id", "cycle", "employee", "employee_name", "employee_email",
            "peer_reviewers", "skip_level_reviewer", "is_active",
        ]


# ---------------------------------------------------------------------------
# Performance Review
# ---------------------------------------------------------------------------


class PerformanceReviewListSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.get_full_name", read_only=True)
    cycle_name = serializers.CharField(source="cycle.name", read_only=True)
    final_rating = serializers.IntegerField(read_only=True)

    class Meta:
        model = PerformanceReview
        fields = [
            "id", "cycle", "cycle_name", "employee", "employee_name",
            "status", "final_rating", "promotion_recommended",
            "acknowledged_at", "created_at",
        ]


class PerformanceReviewDetailSerializer(serializers.ModelSerializer):
    final_rating = serializers.IntegerField(read_only=True)
    employee_name = serializers.CharField(source="employee.get_full_name", read_only=True)
    manager_name = serializers.CharField(source="manager.get_full_name", read_only=True)
    cycle_name = serializers.CharField(source="cycle.name", read_only=True)

    class Meta:
        model = PerformanceReview
        fields = "__all__"


class PerformanceReviewWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = PerformanceReview
        fields = [
            "status", "self_overall_rating", "manager_overall_rating",
            "calibrated_rating", "calibration_notes",
            "recommended_salary_change_pct", "recommended_bonus_pct",
            "promotion_recommended", "employee_comments",
        ]


# ---------------------------------------------------------------------------
# Review Section
# ---------------------------------------------------------------------------


class CompetencyRatingSerializer(serializers.ModelSerializer):
    competency_name = serializers.CharField(source="competency.name", read_only=True)

    class Meta:
        model = CompetencyRating
        fields = ["id", "competency", "competency_name", "rating", "evidence"]


class ReviewSectionSerializer(serializers.ModelSerializer):
    competency_ratings = CompetencyRatingSerializer(many=True, read_only=True)
    reviewer_name = serializers.SerializerMethodField()

    class Meta:
        model = ReviewSection
        fields = [
            "id", "review", "section_type", "reviewer", "reviewer_name",
            "is_submitted", "submitted_at",
            "strengths", "development_areas", "overall_comments", "career_aspirations",
            "competency_ratings",
        ]

    def get_reviewer_name(self, obj):
        """Anonymize peer reviewers when cycle policy requires it."""
        if obj.section_type == "peer":
            cycle = obj.review.cycle
            if not cycle.share_peer_ratings:
                return "Anonymous Peer"
        if obj.reviewer:
            return obj.reviewer.get_full_name()
        return None


class ReviewSectionWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReviewSection
        fields = [
            "strengths", "development_areas", "overall_comments", "career_aspirations",
        ]


# ---------------------------------------------------------------------------
# Goals & Key Results
# ---------------------------------------------------------------------------


class KeyResultSerializer(serializers.ModelSerializer):
    progress = serializers.FloatField(read_only=True)

    class Meta:
        model = KeyResult
        fields = [
            "id", "title", "description", "kr_type",
            "target_value", "current_value", "unit",
            "weight", "is_active", "progress",
        ]


class GoalListSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.get_full_name", read_only=True)
    key_result_count = serializers.IntegerField(source="key_results.count", read_only=True)

    class Meta:
        model = Goal
        fields = [
            "id", "title", "goal_type", "status", "visibility",
            "progress", "due_date", "employee", "employee_name",
            "key_result_count", "weight", "created_at",
        ]


class GoalDetailSerializer(serializers.ModelSerializer):
    key_results = KeyResultSerializer(many=True, read_only=True)
    employee_name = serializers.CharField(source="employee.get_full_name", read_only=True)
    aligned_goals = serializers.SerializerMethodField()

    class Meta:
        model = Goal
        fields = "__all__"

    def get_aligned_goals(self, obj):
        return GoalListSerializer(obj.aligned_goals.all(), many=True).data


class GoalWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Goal
        fields = [
            "title", "description", "goal_type", "status", "visibility",
            "start_date", "due_date", "completed_date",
            "progress", "weight", "cycle", "parent_goal",
        ]


class GoalUpdateSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.get_full_name", read_only=True)

    class Meta:
        model = GoalUpdate
        fields = [
            "id", "goal", "key_result", "author", "author_name",
            "previous_value", "new_value", "previous_status", "new_status",
            "comment", "update_date",
        ]
        read_only_fields = ["author", "update_date"]

    def create(self, validated_data):
        validated_data["author"] = self.context["request"].user
        return super().create(validated_data)


# ---------------------------------------------------------------------------
# Continuous Feedback / Kudos
# ---------------------------------------------------------------------------


class ContinuousFeedbackListSerializer(serializers.ModelSerializer):
    giver_name = serializers.CharField(source="giver.get_full_name", read_only=True)
    receiver_name = serializers.CharField(source="receiver.get_full_name", read_only=True)

    class Meta:
        model = ContinuousFeedback
        fields = [
            "id", "giver", "giver_name", "receiver", "receiver_name",
            "feedback_type", "message", "related_value",
            "is_public", "created_at",
        ]


class ContinuousFeedbackWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContinuousFeedback
        fields = [
            "receiver", "feedback_type", "message", "related_value",
            "is_public", "linked_goal",
        ]

    def create(self, validated_data):
        validated_data["giver"] = self.context["request"].user
        return super().create(validated_data)


# ---------------------------------------------------------------------------
# PIP
# ---------------------------------------------------------------------------


class PIPMilestoneSerializer(serializers.ModelSerializer):
    is_overdue = serializers.BooleanField(read_only=True)

    class Meta:
        model = PIPMilestone
        fields = [
            "id", "pip", "title", "description", "due_date", "status",
            "success_criteria", "manager_notes", "completed_at",
            "order", "is_overdue",
        ]


class PIPListSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.get_full_name", read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)
    milestone_count = serializers.IntegerField(source="milestones.count", read_only=True)

    class Meta:
        model = PIP
        fields = [
            "id", "employee", "employee_name", "manager", "status",
            "title", "start_date", "end_date", "is_overdue", "milestone_count",
        ]


class PIPDetailSerializer(serializers.ModelSerializer):
    milestones = PIPMilestoneSerializer(many=True, read_only=True)
    employee_name = serializers.CharField(source="employee.get_full_name", read_only=True)
    manager_name = serializers.CharField(source="manager.get_full_name", read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)

    class Meta:
        model = PIP
        fields = "__all__"


class PIPWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = PIP
        fields = [
            "employee", "manager", "hr_contact", "linked_review",
            "title", "status", "reason", "improvement_objectives",
            "support_provided", "consequence_statement",
            "start_date", "end_date", "check_in_frequency_days",
            "outcome_notes",
        ]

    def validate(self, attrs):
        start = attrs.get("start_date")
        end = attrs.get("end_date")
        if start and end and end <= start:
            raise serializers.ValidationError("end_date must be after start_date.")
        return attrs


# ---------------------------------------------------------------------------
# Calibration Session
# ---------------------------------------------------------------------------


class CalibrationSessionSerializer(serializers.ModelSerializer):
    facilitator_name = serializers.CharField(source="facilitator.get_full_name", read_only=True)
    cycle_name = serializers.CharField(source="cycle.name", read_only=True)

    class Meta:
        model = CalibrationSession
        fields = [
            "id", "cycle", "cycle_name", "name",
            "facilitator", "facilitator_name",
            "participants", "departments",
            "scheduled_at", "completed_at", "notes", "is_completed",
        ]
