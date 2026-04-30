from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from core.models import TenantModel


# ---------------------------------------------------------------------------
# Choices
# ---------------------------------------------------------------------------

CYCLE_TYPE_CHOICES = [
    ("annual", "Annual"),
    ("semi_annual", "Semi-Annual"),
    ("quarterly", "Quarterly"),
    ("custom", "Custom"),
]

CYCLE_STATUS_CHOICES = [
    ("draft", "Draft"),
    ("self_review", "Self Review Phase"),
    ("manager_review", "Manager Review Phase"),
    ("peer_review", "Peer Review Phase"),
    ("calibration", "Calibration Phase"),
    ("results_shared", "Results Shared"),
    ("completed", "Completed"),
    ("cancelled", "Cancelled"),
]

REVIEW_STATUS_CHOICES = [
    ("not_started", "Not Started"),
    ("self_in_progress", "Self Review In Progress"),
    ("self_submitted", "Self Review Submitted"),
    ("manager_in_progress", "Manager Review In Progress"),
    ("manager_submitted", "Manager Review Submitted"),
    ("peer_pending", "Peer Reviews Pending"),
    ("calibrated", "Calibrated"),
    ("results_shared", "Results Shared"),
    ("acknowledged", "Acknowledged by Employee"),
]

OVERALL_RATING_CHOICES = [
    (1, "Needs Improvement"),
    (2, "Developing"),
    (3, "Meets Expectations"),
    (4, "Exceeds Expectations"),
    (5, "Outstanding"),
]

SECTION_TYPE_CHOICES = [
    ("self", "Self Assessment"),
    ("manager", "Manager Assessment"),
    ("peer", "Peer Assessment"),
    ("skip_level", "Skip-Level Assessment"),
]

GOAL_TYPE_CHOICES = [
    ("individual", "Individual"),
    ("department", "Department"),
    ("organization", "Organization"),
]

GOAL_STATUS_CHOICES = [
    ("draft", "Draft"),
    ("active", "Active"),
    ("on_track", "On Track"),
    ("at_risk", "At Risk"),
    ("behind", "Behind"),
    ("completed", "Completed"),
    ("cancelled", "Cancelled"),
]

GOAL_VISIBILITY_CHOICES = [
    ("private", "Private (only employee + manager)"),
    ("team", "Team"),
    ("organization", "Organization-wide"),
]

KEY_RESULT_TYPE_CHOICES = [
    ("percentage", "Percentage (0–100%)"),
    ("numeric", "Numeric (e.g., # of customers)"),
    ("binary", "Binary (Done / Not Done)"),
    ("currency", "Currency (e.g., revenue)"),
]

FEEDBACK_TYPE_CHOICES = [
    ("recognition", "Recognition / Kudos"),
    ("developmental", "Developmental Feedback"),
    ("coaching", "Coaching Note (Manager-only visible)"),
]

PIP_STATUS_CHOICES = [
    ("draft", "Draft"),
    ("active", "Active"),
    ("extended", "Extended"),
    ("completed_successfully", "Completed Successfully"),
    ("completed_unsuccessfully", "Completed — Unsuccessful"),
    ("cancelled", "Cancelled"),
]

MILESTONE_STATUS_CHOICES = [
    ("pending", "Pending"),
    ("in_progress", "In Progress"),
    ("met", "Met"),
    ("not_met", "Not Met"),
    ("waived", "Waived"),
]


# ---------------------------------------------------------------------------
# Competency Framework
# ---------------------------------------------------------------------------


class CompetencyFramework(TenantModel):
    """Reusable set of competencies applied to review cycles or job families."""

    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    applicable_job_families = models.JSONField(
        default=list,
        help_text="List of job family strings this framework applies to. Empty = all.",
    )
    is_default = models.BooleanField(
        default=False,
        help_text="Default framework used when no specific framework is assigned to a cycle.",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = [("organization", "name")]
        ordering = ["-is_default", "name"]

    def __str__(self):
        return f"{self.name} ({self.organization.name})"

    def clean(self):
        if self.is_default:
            qs = CompetencyFramework.objects.filter(
                organization=self.organization, is_default=True, is_active=True
            )
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            if qs.exists():
                raise ValidationError(
                    "An organization can only have one default competency framework."
                )


class Competency(TenantModel):
    """A single competency within a framework with 5-level behavioral descriptors."""

    framework = models.ForeignKey(
        CompetencyFramework, on_delete=models.CASCADE, related_name="competencies"
    )
    name = models.CharField(max_length=200)
    description = models.TextField(
        help_text="What this competency broadly covers."
    )
    level_descriptors = models.JSONField(
        default=list,
        help_text="5-level behavioral descriptors. Index 0 = Level 1.",
    )
    weight = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=1.0,
        help_text="Relative weight of this competency in overall score calculation.",
    )
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = [("framework", "name")]
        ordering = ["order", "name"]

    def __str__(self):
        return f"{self.name} ({self.framework.name})"

    def clean(self):
        if not isinstance(self.level_descriptors, list) or len(self.level_descriptors) != 5:
            raise ValidationError("level_descriptors must be a list of exactly 5 items.")
        for i, item in enumerate(self.level_descriptors):
            if not isinstance(item, dict):
                raise ValidationError(f"level_descriptors[{i}] must be a dict.")
            if "level" not in item or "label" not in item or "description" not in item:
                raise ValidationError(
                    f"level_descriptors[{i}] must have 'level', 'label', and 'description' keys."
                )


# ---------------------------------------------------------------------------
# Review Cycle
# ---------------------------------------------------------------------------


class ReviewCycle(TenantModel):
    """Defines a performance review campaign with phases, deadlines, and toggles."""

    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    cycle_type = models.CharField(max_length=20, choices=CYCLE_TYPE_CHOICES)
    status = models.CharField(
        max_length=20, choices=CYCLE_STATUS_CHOICES, default="draft"
    )
    framework = models.ForeignKey(
        CompetencyFramework,
        on_delete=models.PROTECT,
        related_name="review_cycles",
        null=True,
        blank=True,
        help_text="If null, uses the organization's default framework.",
    )

    cycle_start = models.DateField()
    cycle_end = models.DateField()
    self_review_deadline = models.DateTimeField()
    manager_review_deadline = models.DateTimeField()
    peer_review_deadline = models.DateTimeField(null=True, blank=True)
    calibration_deadline = models.DateTimeField(null=True, blank=True)

    include_self_review = models.BooleanField(default=True)
    include_peer_review = models.BooleanField(default=True)
    include_skip_level_review = models.BooleanField(default=False)
    peer_review_count = models.PositiveIntegerField(
        default=3, help_text="Number of peers each employee must review."
    )
    include_goals = models.BooleanField(
        default=True, help_text="Whether goal achievement is rated in this cycle."
    )
    include_competencies = models.BooleanField(
        default=True, help_text="Whether competency ratings are included."
    )
    share_manager_ratings = models.BooleanField(
        default=True, help_text="Show manager ratings to employee after results phase."
    )
    share_peer_ratings = models.BooleanField(
        default=False, help_text="Show anonymous peer ratings to employee."
    )

    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_review_cycles",
    )

    class Meta:
        ordering = ["-cycle_start"]
        indexes = [
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["cycle_start", "cycle_end"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.get_status_display()})"

    @property
    def is_active(self):
        return self.status not in ("completed", "cancelled")

    def get_framework(self):
        """Returns the assigned framework or org default."""
        if self.framework:
            return self.framework
        return CompetencyFramework.objects.filter(
            organization=self.organization, is_default=True, is_active=True
        ).first()


class ReviewParticipant(TenantModel):
    """Defines which employees are included in a review cycle."""

    cycle = models.ForeignKey(
        ReviewCycle, on_delete=models.CASCADE, related_name="participants"
    )
    employee = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="review_participations"
    )
    peer_reviewers = models.ManyToManyField(
        "accounts.User", blank=True, related_name="assigned_peer_reviews"
    )
    skip_level_reviewer = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="skip_level_reviews",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = [("cycle", "employee")]

    def __str__(self):
        return f"{self.employee} in {self.cycle}"


# ---------------------------------------------------------------------------
# Performance Review
# ---------------------------------------------------------------------------


class PerformanceReview(TenantModel):
    """One complete review record per employee per cycle."""

    cycle = models.ForeignKey(
        ReviewCycle, on_delete=models.CASCADE, related_name="reviews"
    )
    employee = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="performance_reviews"
    )
    manager = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="managed_reviews",
        help_text="Captured at cycle start in case reporting structure changes.",
    )
    status = models.CharField(
        max_length=30, choices=REVIEW_STATUS_CHOICES, default="not_started"
    )

    self_overall_rating = models.PositiveSmallIntegerField(
        null=True, blank=True, choices=OVERALL_RATING_CHOICES
    )
    manager_overall_rating = models.PositiveSmallIntegerField(
        null=True, blank=True, choices=OVERALL_RATING_CHOICES
    )
    calibrated_rating = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        choices=OVERALL_RATING_CHOICES,
        help_text="Final rating set during calibration phase, overrides manager rating.",
    )
    calibration_notes = models.TextField(blank=True)

    recommended_salary_change_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="% salary increase recommended based on performance.",
    )
    recommended_bonus_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Bonus % recommendation.",
    )
    promotion_recommended = models.BooleanField(default=False)

    acknowledged_at = models.DateTimeField(null=True, blank=True)
    employee_comments = models.TextField(
        blank=True,
        help_text="Employee's comments after seeing their review results.",
    )

    class Meta:
        unique_together = [("cycle", "employee")]
        indexes = [
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["cycle", "manager"]),
        ]

    def __str__(self):
        return f"Review: {self.employee} — {self.cycle}"

    @property
    def final_rating(self):
        """calibrated_rating takes precedence, then manager, then self."""
        return self.calibrated_rating or self.manager_overall_rating or self.self_overall_rating


class ReviewSection(TenantModel):
    """A single reviewer's written assessment within a review."""

    review = models.ForeignKey(
        PerformanceReview, on_delete=models.CASCADE, related_name="sections"
    )
    section_type = models.CharField(max_length=20, choices=SECTION_TYPE_CHOICES)
    reviewer = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="review_sections_authored",
    )
    is_submitted = models.BooleanField(default=False)
    submitted_at = models.DateTimeField(null=True, blank=True)

    strengths = models.TextField(blank=True)
    development_areas = models.TextField(blank=True)
    overall_comments = models.TextField(blank=True)
    career_aspirations = models.TextField(
        blank=True, help_text="Only populated in self-review sections."
    )

    class Meta:
        unique_together = [("review", "section_type", "reviewer")]
        indexes = [
            models.Index(fields=["review", "section_type"]),
            models.Index(fields=["reviewer", "is_submitted"]),
        ]

    def __str__(self):
        return f"{self.get_section_type_display()} — {self.review}"


class CompetencyRating(TenantModel):
    """A numeric rating (1–5) on a specific competency within a review section."""

    section = models.ForeignKey(
        ReviewSection, on_delete=models.CASCADE, related_name="competency_ratings"
    )
    competency = models.ForeignKey(
        Competency, on_delete=models.CASCADE, related_name="ratings"
    )
    rating = models.PositiveSmallIntegerField(
        help_text="1–5 numeric rating matching the competency's level descriptors."
    )
    evidence = models.TextField(
        blank=True,
        help_text="Specific examples/evidence supporting the rating.",
    )

    class Meta:
        unique_together = [("section", "competency")]

    def __str__(self):
        return f"{self.competency.name}: {self.rating}/5"

    def clean(self):
        if not (1 <= self.rating <= 5):
            raise ValidationError("Rating must be between 1 and 5.")


# ---------------------------------------------------------------------------
# Goals & OKRs
# ---------------------------------------------------------------------------


class Goal(TenantModel):
    """An employee's goal for a period. Supports SMART goals and OKR format."""

    employee = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="goals"
    )
    cycle = models.ForeignKey(
        ReviewCycle,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="goals",
    )
    parent_goal = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="aligned_goals",
        help_text="Parent goal this is aligned to (for cascading OKRs).",
    )
    goal_type = models.CharField(
        max_length=20, choices=GOAL_TYPE_CHOICES, default="individual"
    )
    title = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    status = models.CharField(
        max_length=20, choices=GOAL_STATUS_CHOICES, default="draft"
    )
    visibility = models.CharField(
        max_length=20, choices=GOAL_VISIBILITY_CHOICES, default="team"
    )

    start_date = models.DateField()
    due_date = models.DateField()
    completed_date = models.DateField(null=True, blank=True)

    progress = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        help_text="Overall progress %. Auto-calculated from KeyResults if they exist.",
    )
    weight = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=1.0,
        help_text="Relative weight in final performance score.",
    )

    class Meta:
        indexes = [
            models.Index(fields=["organization", "employee", "status"]),
            models.Index(fields=["cycle", "employee"]),
            models.Index(fields=["due_date", "status"]),
        ]
        ordering = ["-start_date", "title"]

    def __str__(self):
        return self.title

    def recalculate_progress(self):
        """Recalculates progress from key results. Called by GoalUpdate signal."""
        key_results = self.key_results.filter(is_active=True)
        if not key_results.exists():
            return
        total_weight = sum(kr.weight for kr in key_results)
        if total_weight == 0:
            return
        weighted_progress = sum(
            (kr.progress * kr.weight) for kr in key_results
        )
        self.progress = weighted_progress / total_weight
        self.save(update_fields=["progress", "updated_at"])


class KeyResult(TenantModel):
    """A measurable key result within an OKR-style goal."""

    goal = models.ForeignKey(
        Goal, on_delete=models.CASCADE, related_name="key_results"
    )
    title = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    kr_type = models.CharField(
        max_length=20, choices=KEY_RESULT_TYPE_CHOICES, default="percentage"
    )
    target_value = models.DecimalField(max_digits=15, decimal_places=2)
    current_value = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    unit = models.CharField(max_length=50, blank=True, help_text="e.g., %, users, GHS")
    weight = models.DecimalField(max_digits=5, decimal_places=2, default=1.0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return self.title

    @property
    def progress(self):
        """Returns progress as a percentage (0–100)."""
        if self.kr_type == "binary":
            return 100 if self.current_value >= self.target_value else 0
        if self.target_value == 0:
            return 0
        return min(100, float(self.current_value / self.target_value) * 100)


class GoalUpdate(TenantModel):
    """Point-in-time progress update on a goal or key result (audit trail)."""

    goal = models.ForeignKey(Goal, on_delete=models.CASCADE, related_name="updates")
    key_result = models.ForeignKey(
        KeyResult,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="updates",
        help_text="Which key result this update is for (null = goal-level update).",
    )
    author = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True
    )
    previous_value = models.DecimalField(
        max_digits=15, decimal_places=2, null=True, blank=True
    )
    new_value = models.DecimalField(
        max_digits=15, decimal_places=2, null=True, blank=True
    )
    previous_status = models.CharField(max_length=20, blank=True)
    new_status = models.CharField(max_length=20, blank=True)
    comment = models.TextField(blank=True)
    update_date = models.DateField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Update on {self.goal.title} ({self.update_date})"


# ---------------------------------------------------------------------------
# Continuous Feedback / Kudos
# ---------------------------------------------------------------------------


class ContinuousFeedback(TenantModel):
    """Point-in-time feedback between any two users. Powers the kudos feed."""

    giver = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="feedback_given"
    )
    receiver = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="feedback_received"
    )
    feedback_type = models.CharField(max_length=20, choices=FEEDBACK_TYPE_CHOICES)
    message = models.TextField()
    related_value = models.CharField(
        max_length=100,
        blank=True,
        help_text="Company value demonstrated (e.g., 'Customer First', 'Integrity').",
    )
    is_public = models.BooleanField(
        default=True,
        help_text="If False, only the giver, receiver, and their managers can see this.",
    )
    linked_goal = models.ForeignKey(
        Goal,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="linked_feedback",
    )

    class Meta:
        indexes = [
            models.Index(fields=["organization", "receiver", "feedback_type"]),
            models.Index(fields=["organization", "feedback_type", "created_at"]),
            models.Index(fields=["giver", "receiver"]),
        ]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_feedback_type_display()}: {self.giver} → {self.receiver}"


# ---------------------------------------------------------------------------
# PIP (Performance Improvement Plan)
# ---------------------------------------------------------------------------


class PIP(TenantModel):
    """Formal improvement plan for employees not meeting performance standards."""

    employee = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="pips"
    )
    manager = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="managed_pips",
    )
    hr_contact = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="hr_pips",
    )
    linked_review = models.ForeignKey(
        PerformanceReview,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pips",
    )
    title = models.CharField(max_length=300, default="Performance Improvement Plan")
    status = models.CharField(
        max_length=30, choices=PIP_STATUS_CHOICES, default="draft"
    )
    reason = models.TextField(
        help_text="Description of the performance issue being addressed."
    )
    improvement_objectives = models.TextField(
        help_text="Specific, measurable objectives."
    )
    support_provided = models.TextField(
        blank=True, help_text="Training, coaching, resources provided."
    )
    consequence_statement = models.TextField(
        blank=True,
        help_text="Consequences if objectives are not met.",
    )

    start_date = models.DateField()
    end_date = models.DateField()
    check_in_frequency_days = models.PositiveIntegerField(
        default=14,
        help_text="How often check-ins are scheduled (in days).",
    )

    outcome_notes = models.TextField(blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="closed_pips",
    )

    class Meta:
        indexes = [
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["employee", "status"]),
            models.Index(fields=["end_date", "status"]),
        ]
        ordering = ["-start_date"]

    def __str__(self):
        return f"PIP: {self.employee} ({self.get_status_display()})"

    @property
    def is_overdue(self):
        return self.status == "active" and self.end_date < timezone.now().date()


class PIPMilestone(TenantModel):
    """Individual milestones within a PIP for granular progress tracking."""

    pip = models.ForeignKey(PIP, on_delete=models.CASCADE, related_name="milestones")
    title = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    due_date = models.DateField()
    status = models.CharField(
        max_length=20, choices=MILESTONE_STATUS_CHOICES, default="pending"
    )
    success_criteria = models.TextField(
        help_text="How we will know this milestone is met."
    )
    manager_notes = models.TextField(blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "due_date"]

    def __str__(self):
        return f"{self.title} ({self.get_status_display()})"

    @property
    def is_overdue(self):
        return (
            self.status in ("pending", "in_progress")
            and self.due_date < timezone.now().date()
        )


# ---------------------------------------------------------------------------
# Calibration Session
# ---------------------------------------------------------------------------


class CalibrationSession(TenantModel):
    """A calibration meeting where managers align ratings to reduce bias."""

    cycle = models.ForeignKey(
        ReviewCycle, on_delete=models.CASCADE, related_name="calibration_sessions"
    )
    name = models.CharField(
        max_length=200, help_text="e.g., 'Engineering Q4 2025 Calibration'"
    )
    facilitator = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="facilitated_calibrations",
    )
    participants = models.ManyToManyField(
        "accounts.User", blank=True, related_name="calibration_sessions"
    )
    departments = models.ManyToManyField(
        "departments.Department", blank=True, related_name="calibration_sessions"
    )
    scheduled_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True, help_text="Meeting notes and decisions.")
    is_completed = models.BooleanField(default=False)

    class Meta:
        ordering = ["-scheduled_at"]

    def __str__(self):
        return f"{self.name} — {self.cycle}"
