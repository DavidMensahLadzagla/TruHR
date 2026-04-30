from django.conf import settings
from django.db import models

from core.models import TenantModel


class OnboardingTemplate(TenantModel):
    """
    Reusable onboarding checklist template scoped to department/role.
    HR creates templates; when a new hire is onboarded, a workflow
    is instantiated from the template.
    """

    WORKFLOW_TYPE_CHOICES = [
        ("onboarding", "Onboarding"),
        ("offboarding", "Offboarding"),
    ]

    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    workflow_type = models.CharField(
        max_length=20, choices=WORKFLOW_TYPE_CHOICES, default="onboarding"
    )

    # Scoping — if blank, applies to all departments/positions
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="onboarding_templates",
    )
    position = models.ForeignKey(
        "departments.Position",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="onboarding_templates",
    )

    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["organization", "workflow_type", "is_active"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.get_workflow_type_display()})"


class OnboardingTemplateTask(TenantModel):
    """A task within a reusable template (e.g., 'Set up workstation')."""

    STAKEHOLDER_CHOICES = [
        ("hr", "HR"),
        ("it", "IT"),
        ("manager", "Manager"),
        ("employee", "Employee (New Hire)"),
        ("finance", "Finance"),
        ("facilities", "Facilities"),
        ("custom", "Custom"),
    ]

    PRIORITY_CHOICES = [
        ("low", "Low"),
        ("medium", "Medium"),
        ("high", "High"),
        ("critical", "Critical"),
    ]

    template = models.ForeignKey(
        OnboardingTemplate,
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    stakeholder = models.CharField(max_length=20, choices=STAKEHOLDER_CHOICES, default="hr")
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default="medium")

    # Timing
    due_days_offset = models.IntegerField(
        default=0,
        help_text=(
            "Days relative to start date (positive = after, negative = before). "
            "E.g., -3 means 3 days before the hire's start date."
        ),
    )
    order = models.PositiveSmallIntegerField(default=0, help_text="Display order within template")

    # Dependencies
    depends_on = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dependents",
        help_text="This task cannot start until the dependency is completed",
    )

    # Optional: link to a document to sign or a form to fill
    requires_document = models.BooleanField(default=False)
    document_template_url = models.URLField(blank=True, default="")

    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "due_days_offset"]

    def __str__(self):
        return f"{self.title} (Day {self.due_days_offset:+d})"


class OnboardingWorkflow(TenantModel):
    """
    An instantiated workflow for a specific employee.
    Created when a new hire starts (onboarding) or an employee departs (offboarding).
    """

    STATUS_CHOICES = [
        ("not_started", "Not Started"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    employee = models.ForeignKey(
        "employees.EmployeeProfile",
        on_delete=models.CASCADE,
        related_name="onboarding_workflows",
    )
    template = models.ForeignKey(
        OnboardingTemplate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="workflows",
    )
    workflow_type = models.CharField(
        max_length=20,
        choices=OnboardingTemplate.WORKFLOW_TYPE_CHOICES,
        default="onboarding",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="not_started")

    # Key dates
    target_start_date = models.DateField(
        help_text="Employee's first day (onboarding) or last day (offboarding)"
    )
    actual_completion_date = models.DateField(null=True, blank=True)

    # Initiated by
    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="initiated_workflows",
    )
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["employee", "workflow_type"]),
        ]

    def __str__(self):
        return f"{self.get_workflow_type_display()} - {self.employee} ({self.status})"

    @property
    def progress_percentage(self):
        total = self.tasks.count()
        if total == 0:
            return 0
        completed = self.tasks.filter(status="completed").count()
        return round((completed / total) * 100)


class OnboardingTask(TenantModel):
    """An instantiated task within a workflow, assigned to a specific user."""

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("skipped", "Skipped"),
        ("blocked", "Blocked"),
    ]

    workflow = models.ForeignKey(
        OnboardingWorkflow,
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    template_task = models.ForeignKey(
        OnboardingTemplateTask,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    stakeholder = models.CharField(
        max_length=20,
        choices=OnboardingTemplateTask.STAKEHOLDER_CHOICES,
        default="hr",
    )
    priority = models.CharField(
        max_length=10,
        choices=OnboardingTemplateTask.PRIORITY_CHOICES,
        default="medium",
    )

    # Assignment
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_onboarding_tasks",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")

    # Dates
    due_date = models.DateField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    # Dependencies
    depends_on = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dependents",
    )

    # Document / sign-off
    requires_document = models.BooleanField(default=False)
    document_url = models.URLField(blank=True, default="")
    signed_document_url = models.URLField(blank=True, default="")

    order = models.PositiveSmallIntegerField(default=0)
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["order", "due_date"]
        indexes = [
            models.Index(fields=["assigned_to", "status"]),
        ]

    def __str__(self):
        return f"{self.title} ({self.status})"


class EquipmentAssignment(TenantModel):
    """Tracks equipment/assets assigned to an employee during onboarding."""

    STATUS_CHOICES = [
        ("pending", "Pending Assignment"),
        ("assigned", "Assigned"),
        ("returned", "Returned"),
        ("lost", "Lost/Damaged"),
    ]

    CATEGORY_CHOICES = [
        ("laptop", "Laptop"),
        ("monitor", "Monitor"),
        ("phone", "Phone"),
        ("headset", "Headset"),
        ("access_card", "Access Card/Badge"),
        ("keys", "Keys"),
        ("furniture", "Furniture"),
        ("vehicle", "Vehicle"),
        ("software_license", "Software License"),
        ("other", "Other"),
    ]

    employee = models.ForeignKey(
        "employees.EmployeeProfile",
        on_delete=models.CASCADE,
        related_name="equipment_assignments",
    )
    workflow = models.ForeignKey(
        OnboardingWorkflow,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="equipment_assignments",
    )

    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    name = models.CharField(max_length=255, help_text="e.g., MacBook Pro 16-inch")
    serial_number = models.CharField(max_length=100, blank=True, default="")
    asset_tag = models.CharField(max_length=100, blank=True, default="")
    description = models.TextField(blank=True, default="")

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")

    assigned_date = models.DateField(null=True, blank=True)
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    returned_date = models.DateField(null=True, blank=True)
    return_condition = models.TextField(blank=True, default="")

    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-assigned_date"]
        indexes = [
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["employee", "status"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.category}) -> {self.employee}"


class ExitInterview(TenantModel):
    """Records exit interview data during offboarding."""

    employee = models.ForeignKey(
        "employees.EmployeeProfile",
        on_delete=models.CASCADE,
        related_name="exit_interviews",
    )
    workflow = models.ForeignKey(
        OnboardingWorkflow,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="exit_interviews",
    )
    conducted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="conducted_exit_interviews",
    )
    interview_date = models.DateField()

    # Structured feedback
    REASON_CHOICES = [
        ("better_opportunity", "Better Opportunity"),
        ("compensation", "Compensation"),
        ("work_life_balance", "Work-Life Balance"),
        ("management", "Management Issues"),
        ("career_growth", "Lack of Career Growth"),
        ("relocation", "Relocation"),
        ("personal", "Personal Reasons"),
        ("retirement", "Retirement"),
        ("termination", "Termination"),
        ("other", "Other"),
    ]

    primary_reason = models.CharField(max_length=30, choices=REASON_CHOICES)
    secondary_reasons = models.JSONField(default=list, blank=True)

    # Rating scales (1-5)
    overall_satisfaction = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="1-5 scale"
    )
    management_rating = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="1-5 scale"
    )
    work_environment_rating = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="1-5 scale"
    )
    compensation_rating = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="1-5 scale"
    )
    growth_opportunities_rating = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="1-5 scale"
    )

    # Open-ended
    what_went_well = models.TextField(blank=True, default="")
    what_could_improve = models.TextField(blank=True, default="")
    would_recommend = models.BooleanField(null=True, blank=True)
    would_return = models.BooleanField(null=True, blank=True)
    additional_comments = models.TextField(blank=True, default="")

    is_confidential = models.BooleanField(default=True)

    class Meta:
        ordering = ["-interview_date"]

    def __str__(self):
        return f"Exit Interview - {self.employee} ({self.interview_date})"


class KnowledgeTransferItem(TenantModel):
    """Tracks knowledge transfer tasks during offboarding."""

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("not_applicable", "Not Applicable"),
    ]

    workflow = models.ForeignKey(
        OnboardingWorkflow,
        on_delete=models.CASCADE,
        related_name="knowledge_transfers",
    )
    departing_employee = models.ForeignKey(
        "employees.EmployeeProfile",
        on_delete=models.CASCADE,
        related_name="knowledge_transfers_out",
    )
    receiving_employee = models.ForeignKey(
        "employees.EmployeeProfile",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="knowledge_transfers_in",
    )

    topic = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")

    # Documentation
    documentation_url = models.URLField(blank=True, default="")
    notes = models.TextField(blank=True, default="")

    due_date = models.DateField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["due_date", "topic"]

    def __str__(self):
        return f"{self.topic} ({self.status})"
