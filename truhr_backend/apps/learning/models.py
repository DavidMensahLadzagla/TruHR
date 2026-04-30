from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.db import models
from django.utils import timezone
from django.utils.text import slugify

from core.models import TenantModel


# ---------------------------------------------------------------------------
# Choices
# ---------------------------------------------------------------------------

COURSE_TYPE_CHOICES = [
    ("video", "Video"),
    ("article", "Article / Document"),
    ("interactive", "Interactive / SCORM"),
    ("webinar", "Live Webinar"),
    ("in_person", "In-Person Training"),
]

COURSE_STATUS_CHOICES = [
    ("draft", "Draft"),
    ("published", "Published"),
    ("archived", "Archived"),
]

DIFFICULTY_CHOICES = [
    ("beginner", "Beginner"),
    ("intermediate", "Intermediate"),
    ("advanced", "Advanced"),
]

ENROLLMENT_STATUS_CHOICES = [
    ("pending_approval", "Pending Approval"),
    ("enrolled", "Enrolled"),
    ("in_progress", "In Progress"),
    ("completed", "Completed"),
    ("dropped", "Dropped"),
    ("expired", "Expired"),
]

MODULE_TYPE_CHOICES = [
    ("video", "Video"),
    ("document", "Document"),
    ("quiz", "Quiz"),
    ("assignment", "Assignment"),
    ("scorm", "SCORM"),
]

CERTIFICATION_STATUS_CHOICES = [
    ("valid", "Valid"),
    ("expiring_soon", "Expiring Soon"),
    ("expired", "Expired"),
    ("revoked", "Revoked"),
]

BUDGET_SCOPE_CHOICES = [
    ("employee", "Individual Employee"),
    ("department", "Department"),
]

BUDGET_EXPENSE_STATUS_CHOICES = [
    ("pending_approval", "Pending Approval"),
    ("approved", "Approved"),
    ("rejected", "Rejected"),
    ("paid", "Paid"),
    ("refunded", "Refunded"),
]

SKILL_LEVEL_CHOICES = [
    (1, "Beginner"),
    (2, "Elementary"),
    (3, "Intermediate"),
    (4, "Advanced"),
    (5, "Expert"),
]

SKILL_SOURCE_CHOICES = [
    ("self_reported", "Self Reported"),
    ("manager_assessed", "Manager Assessed"),
    ("course_completed", "Course Completed"),
    ("certification", "Certification"),
]


# ---------------------------------------------------------------------------
# Skills
# ---------------------------------------------------------------------------


class SkillCategory(TenantModel):
    """Grouping of related skills (e.g., Technical, Leadership, Communication)."""

    name = models.CharField(max_length=100)
    color = models.CharField(max_length=7, default="#4F46E5", help_text="Hex color")
    icon = models.CharField(max_length=50, blank=True, help_text="Icon name (lucide-react)")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = [("organization", "name")]
        ordering = ["order", "name"]

    def __str__(self):
        return self.name


class Skill(TenantModel):
    """A specific, measurable skill. Used in both Learning and Performance."""

    category = models.ForeignKey(
        SkillCategory, on_delete=models.CASCADE, related_name="skills"
    )
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    level_descriptors = models.JSONField(
        default=list,
        help_text="5-level behavioral descriptors for this skill.",
    )
    # Phase 4: will be migrated to vector(1536). Stored as JSON list of floats.
    embedding = models.JSONField(
        null=True,
        blank=True,
        help_text="Skill embedding vector (stub for Phase 4 AI). Will migrate to pgvector.",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = [("organization", "name")]
        ordering = ["category", "name"]

    def __str__(self):
        return f"{self.name} ({self.category.name})"


class EmployeeSkill(TenantModel):
    """An employee's current proficiency in a skill."""

    employee = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="employee_skills"
    )
    skill = models.ForeignKey(
        Skill, on_delete=models.CASCADE, related_name="employee_proficiencies"
    )
    current_level = models.PositiveSmallIntegerField(
        choices=SKILL_LEVEL_CHOICES,
        help_text="Current proficiency level (1–5).",
    )
    target_level = models.PositiveSmallIntegerField(
        choices=SKILL_LEVEL_CHOICES,
        null=True,
        blank=True,
        help_text="Desired proficiency level.",
    )
    source = models.CharField(
        max_length=30,
        choices=SKILL_SOURCE_CHOICES,
        default="self_reported",
    )
    # Endorsements by peers/managers
    endorsement_count = models.PositiveIntegerField(default=0)
    last_endorsed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        unique_together = [("employee", "skill")]
        ordering = ["skill__category", "skill__name"]

    def __str__(self):
        return f"{self.employee} — {self.skill.name} (L{self.current_level})"

    @property
    def skill_gap(self):
        """Returns gap between target and current level (positive = gap, 0 = met, None = no target)."""
        if self.target_level is None:
            return None
        return max(0, self.target_level - self.current_level)


# ---------------------------------------------------------------------------
# Courses
# ---------------------------------------------------------------------------


class Course(TenantModel):
    """A learning resource — video, article, webinar, or in-person training."""

    title = models.CharField(max_length=300)
    slug = models.SlugField(max_length=320, blank=True)
    description = models.TextField(blank=True)
    course_type = models.CharField(max_length=20, choices=COURSE_TYPE_CHOICES)
    status = models.CharField(max_length=20, choices=COURSE_STATUS_CHOICES, default="draft")
    difficulty = models.CharField(
        max_length=20, choices=DIFFICULTY_CHOICES, default="beginner"
    )

    # Content
    thumbnail_url = models.URLField(blank=True)
    external_url = models.URLField(
        blank=True, help_text="Link to external provider (Udemy, Coursera, etc.)"
    )
    duration_minutes = models.PositiveIntegerField(
        default=0, help_text="Total duration in minutes."
    )

    # Skills this course teaches
    skills_taught = models.ManyToManyField(
        Skill, blank=True, related_name="taught_in_courses"
    )
    tags = models.JSONField(default=list, help_text='e.g., ["python", "django"]')

    # Cost
    cost_per_seat = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        help_text="Cost in GHS per enrollment.",
    )
    requires_manager_approval = models.BooleanField(default=False)
    is_mandatory = models.BooleanField(
        default=False,
        help_text="If True, auto-enroll all employees on publish.",
    )

    # Provider info
    provider_name = models.CharField(max_length=200, blank=True)
    provider_course_id = models.CharField(max_length=200, blank=True)

    # Full-text search (same pattern as Employee/Job)
    search_vector = SearchVectorField(null=True, blank=True)

    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_courses",
    )

    class Meta:
        unique_together = [("organization", "slug")]
        ordering = ["-created_at"]
        indexes = [
            GinIndex(fields=["search_vector"]),
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["organization", "course_type"]),
        ]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    @property
    def enrollment_count(self):
        return self.enrollments.exclude(status="dropped").count()

    @property
    def completion_count(self):
        return self.enrollments.filter(status="completed").count()

    @property
    def completion_rate(self):
        total = self.enrollment_count
        if total == 0:
            return 0
        return round((self.completion_count / total) * 100, 1)


class CourseModule(TenantModel):
    """A single content module within a course."""

    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="modules"
    )
    title = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    module_type = models.CharField(max_length=20, choices=MODULE_TYPE_CHOICES)
    content_url = models.URLField(
        blank=True, help_text="URL to video, document, or SCORM package."
    )
    duration_minutes = models.PositiveIntegerField(default=0)
    order = models.PositiveIntegerField(default=0)
    is_required = models.BooleanField(
        default=True,
        help_text="If False, this module is optional and does not affect completion.",
    )

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return f"{self.course.title} — {self.title}"


# ---------------------------------------------------------------------------
# Enrollments
# ---------------------------------------------------------------------------


class LearningBudgetExpense(TenantModel):
    """An expense record for a course enrollment against a learning budget."""

    employee = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="learning_expenses"
    )
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="budget_expenses"
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(
        max_length=20, choices=BUDGET_EXPENSE_STATUS_CHOICES, default="pending_approval"
    )
    approved_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_learning_expenses",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    receipt_url = models.URLField(blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.employee} — {self.course.title} ({self.amount})"


class CourseEnrollment(TenantModel):
    """An employee's enrollment in a course."""

    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="enrollments"
    )
    employee = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="course_enrollments"
    )
    status = models.CharField(
        max_length=20, choices=ENROLLMENT_STATUS_CHOICES, default="enrolled"
    )
    progress_pct = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        help_text="0–100% completion progress.",
    )
    enrolled_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)

    # Approval workflow (for courses requiring manager approval)
    approved_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_enrollments",
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    # Budget linkage
    budget_expense = models.OneToOneField(
        LearningBudgetExpense,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="enrollment",
    )

    # Feedback after completion
    rating = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="Employee rating 1–5 after completion."
    )
    feedback = models.TextField(blank=True)

    class Meta:
        unique_together = [("course", "employee")]
        ordering = ["-enrolled_at"]

    def __str__(self):
        return f"{self.employee} → {self.course.title} ({self.status})"

    def recalculate_progress(self):
        """Recalculates progress from module completions. Called by ModuleCompletion signal."""
        required_modules = self.course.modules.filter(is_required=True)
        total = required_modules.count()
        if total == 0:
            return
        completed = self.module_completions.filter(
            module__is_required=True
        ).count()
        self.progress_pct = (completed / total) * 100
        if self.progress_pct >= 100:
            self.status = "completed"
            self.completed_at = timezone.now()
            self._award_skills()
        elif self.progress_pct > 0:
            self.status = "in_progress"
        self.save(update_fields=["progress_pct", "status", "completed_at", "updated_at"])

    def _award_skills(self):
        """
        Awards skills to the employee upon course completion.
        Uses get_or_create for idempotency.
        """
        for skill in self.course.skills_taught.all():
            employee_skill, created = EmployeeSkill.objects.get_or_create(
                employee=self.employee,
                skill=skill,
                defaults={
                    "organization": self.organization,
                    "current_level": 1,
                    "source": "course_completed",
                },
            )
            if not created and employee_skill.current_level < 5:
                # Increment level by 1, up to max 5
                employee_skill.current_level = min(5, employee_skill.current_level + 1)
                employee_skill.source = "course_completed"
                employee_skill.save(update_fields=["current_level", "source", "updated_at"])


class ModuleCompletion(TenantModel):
    """Tracks an employee's completion of a specific course module."""

    enrollment = models.ForeignKey(
        CourseEnrollment, on_delete=models.CASCADE, related_name="module_completions"
    )
    module = models.ForeignKey(
        CourseModule, on_delete=models.CASCADE, related_name="completions"
    )
    completed_at = models.DateTimeField(auto_now_add=True)
    time_spent_minutes = models.PositiveIntegerField(default=0)
    quiz_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Score if module is a quiz (0–100).",
    )

    class Meta:
        unique_together = [("enrollment", "module")]
        ordering = ["completed_at"]

    def __str__(self):
        return f"{self.enrollment.employee} completed {self.module.title}"


# ---------------------------------------------------------------------------
# Learning Paths
# ---------------------------------------------------------------------------


class LearningPath(TenantModel):
    """A curated sequence of courses leading to a skill or role outcome."""

    title = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    target_skills = models.ManyToManyField(
        Skill, blank=True, related_name="learning_paths"
    )
    courses = models.ManyToManyField(
        Course,
        through="LearningPathCourse",
        related_name="learning_paths",
    )
    is_active = models.BooleanField(default=True)
    thumbnail_url = models.URLField(blank=True)
    estimated_hours = models.DecimalField(
        max_digits=6, decimal_places=1, default=0
    )
    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_learning_paths",
    )

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title


class LearningPathCourse(models.Model):
    """Through model for LearningPath → Course with ordering and required flag."""

    learning_path = models.ForeignKey(
        LearningPath, on_delete=models.CASCADE, related_name="path_courses"
    )
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="path_memberships"
    )
    order = models.PositiveIntegerField(default=0)
    is_required = models.BooleanField(default=True)

    class Meta:
        ordering = ["order"]
        unique_together = [("learning_path", "course")]


class LearningPathEnrollment(TenantModel):
    """Tracks an employee's enrollment and progress in a learning path."""

    learning_path = models.ForeignKey(
        LearningPath, on_delete=models.CASCADE, related_name="enrollments"
    )
    employee = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="path_enrollments"
    )
    progress_pct = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    is_completed = models.BooleanField(default=False)

    class Meta:
        unique_together = [("learning_path", "employee")]
        ordering = ["-started_at"]

    def __str__(self):
        return f"{self.employee} → {self.learning_path.title}"


# ---------------------------------------------------------------------------
# Certifications
# ---------------------------------------------------------------------------


class Certification(TenantModel):
    """An industry or internal certification employees can earn."""

    name = models.CharField(max_length=300)
    issuing_body = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    validity_period_months = models.PositiveIntegerField(
        default=12,
        help_text="0 = never expires.",
    )
    renewal_notice_days = models.PositiveIntegerField(
        default=30,
        help_text="Days before expiry to send renewal notification.",
    )
    validates_skills = models.ManyToManyField(
        Skill, blank=True, related_name="validated_by_certifications"
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class EmployeeCertification(TenantModel):
    """An employee's record of a specific certification."""

    employee = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="certifications"
    )
    certification = models.ForeignKey(
        Certification, on_delete=models.CASCADE, related_name="employee_records"
    )
    status = models.CharField(
        max_length=20,
        choices=CERTIFICATION_STATUS_CHOICES,
        default="valid",
        editable=False,
    )
    issued_date = models.DateField()
    expiry_date = models.DateField(null=True, blank=True)
    credential_id = models.CharField(max_length=200, blank=True)
    credential_url = models.URLField(blank=True)
    certificate_file_url = models.URLField(blank=True)
    # Deduplication: track when expiry notification was sent
    expiry_notified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-issued_date"]

    def __str__(self):
        return f"{self.employee} — {self.certification.name}"

    def save(self, *args, **kwargs):
        """Auto-calculate status based on expiry_date."""
        if self.expiry_date:
            today = timezone.now().date()
            notice_days = self.certification.renewal_notice_days
            if today > self.expiry_date:
                self.status = "expired"
            elif (self.expiry_date - today).days <= notice_days:
                self.status = "expiring_soon"
            else:
                self.status = "valid"
        else:
            self.status = "valid"
        super().save(*args, **kwargs)


# ---------------------------------------------------------------------------
# Learning Budget
# ---------------------------------------------------------------------------


class LearningBudget(TenantModel):
    """Annual learning budget for an employee or department."""

    scope = models.CharField(max_length=20, choices=BUDGET_SCOPE_CHOICES)
    year = models.PositiveIntegerField(help_text="Budget year (e.g., 2025).")

    # Scope targets (one of these is set depending on scope)
    employee = models.ForeignKey(
        "accounts.User",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="learning_budgets",
    )
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="learning_budgets",
    )

    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        help_text="Total budget in GHS.",
    )
    currency = models.CharField(max_length=3, default="GHS")
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-year"]

    def __str__(self):
        target = self.employee or self.department
        return f"Budget {self.year} — {target} ({self.scope})"

    @property
    def spent_amount(self):
        return (
            LearningBudgetExpense.objects.filter(
                organization=self.organization,
                employee=self.employee,
                status__in=("approved", "paid"),
            ).aggregate(
                total=__import__("django.db.models", fromlist=["Sum"]).Sum("amount")
            )["total"]
            or 0
        )

    @property
    def remaining_amount(self):
        return self.total_amount - self.spent_amount

    @property
    def utilization_pct(self):
        if self.total_amount == 0:
            return 0
        return round((float(self.spent_amount) / float(self.total_amount)) * 100, 1)
