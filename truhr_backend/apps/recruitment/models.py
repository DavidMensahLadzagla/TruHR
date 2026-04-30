from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.db import models

from core.models import TenantModel


class Job(TenantModel):
    """A job posting — internal, external, or both."""

    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("open", "Open"),
        ("on_hold", "On Hold"),
        ("closed", "Closed"),
        ("cancelled", "Cancelled"),
    ]

    EMPLOYMENT_TYPE_CHOICES = [
        ("full_time", "Full Time"),
        ("part_time", "Part Time"),
        ("contract", "Contract"),
        ("intern", "Intern"),
        ("temporary", "Temporary"),
    ]

    VISIBILITY_CHOICES = [
        ("internal", "Internal Only"),
        ("external", "External Only"),
        ("both", "Internal & External"),
    ]

    EXPERIENCE_LEVEL_CHOICES = [
        ("entry", "Entry Level"),
        ("mid", "Mid Level"),
        ("senior", "Senior"),
        ("lead", "Lead"),
        ("executive", "Executive"),
    ]

    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=300, blank=True, default="")
    description = models.TextField()
    requirements = models.TextField(blank=True, default="")
    responsibilities = models.TextField(blank=True, default="")
    benefits = models.TextField(blank=True, default="")

    # Classification
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="job_postings",
    )
    position = models.ForeignKey(
        "departments.Position",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="job_postings",
    )
    location = models.ForeignKey(
        "departments.Location",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="job_postings",
    )
    is_remote = models.BooleanField(default=False)

    employment_type = models.CharField(
        max_length=20, choices=EMPLOYMENT_TYPE_CHOICES, default="full_time"
    )
    experience_level = models.CharField(
        max_length=20, choices=EXPERIENCE_LEVEL_CHOICES, default="mid"
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")
    visibility = models.CharField(max_length=20, choices=VISIBILITY_CHOICES, default="both")

    # Compensation
    salary_min = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    salary_max = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    salary_currency = models.CharField(max_length=3, default="GHS")
    show_salary = models.BooleanField(default=False)

    # Headcount
    openings = models.PositiveSmallIntegerField(default=1)
    filled = models.PositiveSmallIntegerField(default=0)

    # Ownership
    hiring_manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_job_postings",
    )
    recruiter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recruiting_for",
    )

    # Dates
    published_at = models.DateTimeField(null=True, blank=True)
    closing_date = models.DateField(null=True, blank=True)

    # SEO / Career Page
    meta_title = models.CharField(max_length=255, blank=True, default="")
    meta_description = models.TextField(blank=True, default="")

    # Skills tags (for matching)
    skills = models.JSONField(default=list, blank=True, help_text='e.g., ["Python", "Django"]')

    # Search vector
    search_vector = SearchVectorField(null=True, blank=True)

    class Meta:
        ordering = ["-published_at", "-created_at"]
        indexes = [
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["organization", "department"]),
            models.Index(fields=["slug"]),
            GinIndex(fields=["search_vector"]),
        ]

    def __str__(self):
        return f"{self.title} ({self.get_status_display()})"

    @property
    def remaining_openings(self):
        return max(0, self.openings - self.filled)


class PipelineStage(TenantModel):
    """
    Customizable Kanban pipeline stages per organization.
    Default stages: Applied, Screening, Interview, Offer, Hired, Rejected.
    """

    name = models.CharField(max_length=100)
    order = models.PositiveSmallIntegerField(default=0)
    color = models.CharField(max_length=7, default="#6366F1")
    is_terminal = models.BooleanField(
        default=False, help_text="Terminal stages end the pipeline (e.g., Hired, Rejected)"
    )
    is_rejection = models.BooleanField(
        default=False, help_text="This stage represents rejection"
    )
    is_default = models.BooleanField(
        default=False, help_text="New applications start in this stage"
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order"]
        unique_together = [("organization", "name")]

    def __str__(self):
        return self.name


class Application(TenantModel):
    """A candidate's application to a specific job."""

    SOURCE_CHOICES = [
        ("career_page", "Career Page"),
        ("linkedin", "LinkedIn"),
        ("indeed", "Indeed"),
        ("referral", "Employee Referral"),
        ("agency", "Recruitment Agency"),
        ("internal", "Internal Transfer"),
        ("direct", "Direct Application"),
        ("other", "Other"),
    ]

    job = models.ForeignKey(
        Job, on_delete=models.CASCADE, related_name="applications"
    )
    stage = models.ForeignKey(
        PipelineStage,
        on_delete=models.PROTECT,
        related_name="applications",
    )

    # Candidate info (may not be an existing user)
    candidate_first_name = models.CharField(max_length=150)
    candidate_last_name = models.CharField(max_length=150)
    candidate_email = models.EmailField()
    candidate_phone = models.CharField(max_length=20, blank=True, default="")
    candidate_location = models.CharField(max_length=255, blank=True, default="")
    candidate_linkedin_url = models.URLField(blank=True, default="")
    candidate_portfolio_url = models.URLField(blank=True, default="")

    # Resume / CV
    resume_url = models.URLField(blank=True, default="")
    resume_storage_path = models.CharField(max_length=500, blank=True, default="")
    cover_letter = models.TextField(blank=True, default="")

    # AI-parsed data
    parsed_resume_data = models.JSONField(
        default=dict,
        blank=True,
        help_text="Structured data extracted from resume by AI",
    )
    ai_match_score = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        help_text="AI-computed match score (0-100) against job requirements",
    )

    # Source tracking
    source = models.CharField(max_length=20, choices=SOURCE_CHOICES, default="career_page")
    referrer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="referrals",
        help_text="Employee who referred this candidate",
    )

    # Status tracking
    is_active = models.BooleanField(default=True)
    rejected_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True, default="")
    hired_at = models.DateTimeField(null=True, blank=True)

    # Notes
    internal_notes = models.TextField(blank=True, default="")

    # Search
    search_vector = SearchVectorField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "job", "stage"]),
            models.Index(fields=["candidate_email"]),
            GinIndex(fields=["search_vector"]),
        ]
        unique_together = [("job", "candidate_email")]

    def __str__(self):
        return f"{self.candidate_full_name} - {self.job.title}"

    @property
    def candidate_full_name(self):
        return f"{self.candidate_first_name} {self.candidate_last_name}".strip()


class StageTransition(TenantModel):
    """Audit log of an application moving between pipeline stages."""

    application = models.ForeignKey(
        Application, on_delete=models.CASCADE, related_name="transitions"
    )
    from_stage = models.ForeignKey(
        PipelineStage,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    to_stage = models.ForeignKey(
        PipelineStage,
        on_delete=models.SET_NULL,
        null=True,
        related_name="+",
    )
    moved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="+",
    )
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.application} : {self.from_stage} -> {self.to_stage}"


class Interview(TenantModel):
    """An interview scheduled for an application."""

    TYPE_CHOICES = [
        ("phone_screen", "Phone Screen"),
        ("video", "Video Call"),
        ("in_person", "In Person"),
        ("technical", "Technical Interview"),
        ("panel", "Panel Interview"),
        ("culture_fit", "Culture Fit"),
        ("final", "Final Round"),
    ]

    STATUS_CHOICES = [
        ("scheduled", "Scheduled"),
        ("confirmed", "Confirmed"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
        ("no_show", "No Show"),
        ("rescheduled", "Rescheduled"),
    ]

    application = models.ForeignKey(
        Application, on_delete=models.CASCADE, related_name="interviews"
    )
    interview_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="scheduled")

    # Scheduling
    scheduled_at = models.DateTimeField()
    duration_minutes = models.PositiveSmallIntegerField(default=60)
    location = models.CharField(
        max_length=255, blank=True, default="",
        help_text="Physical location or video link",
    )
    meeting_link = models.URLField(blank=True, default="")

    # Calendar integration
    google_event_id = models.CharField(max_length=255, blank=True, default="")
    outlook_event_id = models.CharField(max_length=255, blank=True, default="")

    # Interviewers
    interviewers = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="interviewer_sessions",
        blank=True,
    )
    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="organized_interviews",
    )

    # Follow-up
    notes = models.TextField(blank=True, default="")
    candidate_feedback = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["scheduled_at"]
        indexes = [
            models.Index(fields=["organization", "status", "scheduled_at"]),
        ]

    def __str__(self):
        return (
            f"{self.application.candidate_full_name} - "
            f"{self.get_interview_type_display()} ({self.scheduled_at})"
        )


class Scorecard(TenantModel):
    """
    An interviewer's evaluation of a candidate after an interview.
    Multiple scorecards per interview (one per interviewer).
    """

    RECOMMENDATION_CHOICES = [
        ("strong_hire", "Strong Hire"),
        ("hire", "Hire"),
        ("no_decision", "No Decision"),
        ("no_hire", "No Hire"),
        ("strong_no_hire", "Strong No Hire"),
    ]

    interview = models.ForeignKey(
        Interview, on_delete=models.CASCADE, related_name="scorecards"
    )
    application = models.ForeignKey(
        Application, on_delete=models.CASCADE, related_name="scorecards"
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="scorecards",
    )

    # Overall
    recommendation = models.CharField(
        max_length=20, choices=RECOMMENDATION_CHOICES, default="no_decision"
    )
    overall_rating = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="1-5 scale"
    )

    # Criteria ratings (JSONB for flexibility per org/role)
    criteria_ratings = models.JSONField(
        default=list,
        blank=True,
        help_text='e.g., [{"name": "Technical Skills", "rating": 4, "notes": "..."}]',
    )

    # Qualitative
    strengths = models.TextField(blank=True, default="")
    concerns = models.TextField(blank=True, default="")
    overall_comments = models.TextField(blank=True, default="")

    is_submitted = models.BooleanField(default=False)
    submitted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = [("interview", "reviewer")]
        ordering = ["-created_at"]

    def __str__(self):
        return (
            f"{self.reviewer.full_name} -> "
            f"{self.application.candidate_full_name} "
            f"({self.get_recommendation_display()})"
        )


class OfferLetter(TenantModel):
    """Generated offer letter for a candidate."""

    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("pending_approval", "Pending Approval"),
        ("approved", "Approved"),
        ("sent", "Sent to Candidate"),
        ("accepted", "Accepted"),
        ("declined", "Declined"),
        ("expired", "Expired"),
        ("withdrawn", "Withdrawn"),
    ]

    application = models.ForeignKey(
        Application, on_delete=models.CASCADE, related_name="offer_letters"
    )

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")

    # Offer details
    position_title = models.CharField(max_length=255)
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    salary_amount = models.DecimalField(max_digits=12, decimal_places=2)
    salary_currency = models.CharField(max_length=3, default="GHS")
    salary_period = models.CharField(
        max_length=20,
        default="annual",
        choices=[
            ("hourly", "Hourly"),
            ("monthly", "Monthly"),
            ("annual", "Annual"),
        ],
    )
    start_date = models.DateField()
    employment_type = models.CharField(max_length=20, default="full_time")

    # Benefits / additional
    benefits_description = models.TextField(blank=True, default="")
    additional_terms = models.TextField(blank=True, default="")

    # Document
    document_url = models.URLField(blank=True, default="")
    signed_document_url = models.URLField(blank=True, default="")

    # Approval
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_offers",
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    # Candidate response
    sent_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    responded_at = models.DateTimeField(null=True, blank=True)
    decline_reason = models.TextField(blank=True, default="")

    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return (
            f"Offer: {self.application.candidate_full_name} - "
            f"{self.position_title} ({self.get_status_display()})"
        )


class CareerPageSettings(TenantModel):
    """Branded career page configuration per organization."""

    # Branding
    headline = models.CharField(max_length=255, default="Join Our Team")
    subheadline = models.TextField(blank=True, default="")
    hero_image_url = models.URLField(blank=True, default="")
    about_text = models.TextField(blank=True, default="")
    culture_text = models.TextField(blank=True, default="")
    benefits_text = models.TextField(blank=True, default="")

    # Custom sections (flexible JSONB)
    custom_sections = models.JSONField(
        default=list,
        blank=True,
        help_text='e.g., [{"title": "Our Values", "content": "...", "image_url": "..."}]',
    )

    # SEO
    meta_title = models.CharField(max_length=255, blank=True, default="")
    meta_description = models.TextField(blank=True, default="")

    # Settings
    show_salary_ranges = models.BooleanField(default=False)
    show_department_filter = models.BooleanField(default=True)
    show_location_filter = models.BooleanField(default=True)
    primary_color = models.CharField(max_length=7, default="#4F46E5")
    is_published = models.BooleanField(default=False)

    class Meta:
        verbose_name_plural = "Career page settings"

    def __str__(self):
        return f"Career Page - {self.organization.name}"
