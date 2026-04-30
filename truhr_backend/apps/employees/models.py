from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.db import models

from core.models import TenantModel


class EmployeeProfile(TenantModel):
    """
    Comprehensive employee profile linked to a User.
    Contains personal, employment, and custom fields.
    """

    GENDER_CHOICES = [
        ("male", "Male"),
        ("female", "Female"),
        ("other", "Other"),
        ("prefer_not_to_say", "Prefer not to say"),
    ]

    MARITAL_STATUS_CHOICES = [
        ("single", "Single"),
        ("married", "Married"),
        ("divorced", "Divorced"),
        ("widowed", "Widowed"),
    ]

    EMPLOYMENT_STATUS_CHOICES = [
        ("active", "Active"),
        ("on_leave", "On Leave"),
        ("suspended", "Suspended"),
        ("terminated", "Terminated"),
        ("resigned", "Resigned"),
    ]

    EMPLOYMENT_TYPE_CHOICES = [
        ("full_time", "Full Time"),
        ("part_time", "Part Time"),
        ("contract", "Contract"),
        ("intern", "Intern"),
        ("temporary", "Temporary"),
    ]

    # Link to User
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="employee_profile",
    )

    # Employee identifiers
    employee_id = models.CharField(
        max_length=50,
        blank=True,
        default="",
        help_text="Organization-specific employee ID (e.g., EMP-001)",
    )

    # Personal information
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=20, choices=GENDER_CHOICES, blank=True, default="")
    marital_status = models.CharField(
        max_length=20, choices=MARITAL_STATUS_CHOICES, blank=True, default=""
    )
    nationality = models.CharField(max_length=100, blank=True, default="")
    phone_number = models.CharField(max_length=20, blank=True, default="")
    personal_email = models.EmailField(blank=True, default="")

    # Address
    address_line1 = models.CharField(max_length=255, blank=True, default="")
    address_line2 = models.CharField(max_length=255, blank=True, default="")
    city = models.CharField(max_length=100, blank=True, default="")
    state_province = models.CharField(max_length=100, blank=True, default="")
    country = models.CharField(max_length=100, blank=True, default="")
    postal_code = models.CharField(max_length=20, blank=True, default="")

    # Employment details
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees",
    )
    position = models.ForeignKey(
        "departments.Position",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees",
    )
    location = models.ForeignKey(
        "departments.Location",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees",
    )
    reports_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="direct_reports",
    )

    employment_status = models.CharField(
        max_length=20,
        choices=EMPLOYMENT_STATUS_CHOICES,
        default="active",
    )
    employment_type = models.CharField(
        max_length=20,
        choices=EMPLOYMENT_TYPE_CHOICES,
        default="full_time",
    )
    hire_date = models.DateField(null=True, blank=True)
    probation_end_date = models.DateField(null=True, blank=True)
    termination_date = models.DateField(null=True, blank=True)

    # Profile photo (Supabase Storage URL)
    avatar_url = models.URLField(blank=True, default="")

    # Custom fields (organization-defined, stored as JSONB)
    custom_fields = models.JSONField(default=dict, blank=True)

    # Full-text search vector
    search_vector = SearchVectorField(null=True, blank=True)

    class Meta:
        unique_together = [("organization", "employee_id")]
        indexes = [
            models.Index(fields=["organization", "employment_status"]),
            models.Index(fields=["organization", "department"]),
            GinIndex(fields=["search_vector"]),
        ]
        ordering = ["user__first_name", "user__last_name"]

    def __str__(self):
        return f"{self.user.full_name} ({self.employee_id or 'No ID'})"


class EmergencyContact(TenantModel):
    """Emergency contact for an employee."""

    employee = models.ForeignKey(
        EmployeeProfile,
        on_delete=models.CASCADE,
        related_name="emergency_contacts",
    )
    name = models.CharField(max_length=255)
    relationship = models.CharField(max_length=100)
    phone_number = models.CharField(max_length=20)
    email = models.EmailField(blank=True, default="")
    is_primary = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_primary", "name"]

    def __str__(self):
        return f"{self.name} ({self.relationship})"


class EmploymentHistory(TenantModel):
    """Tracks job changes over time for an employee (promotions, transfers, etc.)."""

    CHANGE_TYPE_CHOICES = [
        ("hired", "Hired"),
        ("promoted", "Promoted"),
        ("transferred", "Transferred"),
        ("demoted", "Demoted"),
        ("title_change", "Title Change"),
        ("department_change", "Department Change"),
        ("manager_change", "Manager Change"),
        ("status_change", "Status Change"),
    ]

    employee = models.ForeignKey(
        EmployeeProfile,
        on_delete=models.CASCADE,
        related_name="employment_history",
    )
    change_type = models.CharField(max_length=30, choices=CHANGE_TYPE_CHOICES)
    effective_date = models.DateField()
    description = models.TextField(blank=True, default="")

    # Snapshot of what changed
    previous_department = models.ForeignKey(
        "departments.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    new_department = models.ForeignKey(
        "departments.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    previous_position = models.ForeignKey(
        "departments.Position",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    new_position = models.ForeignKey(
        "departments.Position",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    previous_manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    new_manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        ordering = ["-effective_date", "-created_at"]

    def __str__(self):
        return f"{self.employee} - {self.change_type} ({self.effective_date})"


class Document(TenantModel):
    """Employee document stored in Supabase Storage."""

    CATEGORY_CHOICES = [
        ("contract", "Contract"),
        ("id_document", "ID Document"),
        ("certification", "Certification"),
        ("performance_review", "Performance Review"),
        ("disciplinary", "Disciplinary"),
        ("tax_form", "Tax Form"),
        ("other", "Other"),
    ]

    employee = models.ForeignKey(
        EmployeeProfile,
        on_delete=models.CASCADE,
        related_name="documents",
    )
    name = models.CharField(max_length=255)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default="other")
    description = models.TextField(blank=True, default="")

    # Supabase Storage reference
    file_url = models.URLField()
    file_name = models.CharField(max_length=255)
    file_size = models.PositiveIntegerField(help_text="File size in bytes")
    mime_type = models.CharField(max_length=100, blank=True, default="")
    storage_path = models.CharField(
        max_length=500,
        help_text="Path in Supabase Storage bucket",
    )

    # Metadata
    expiry_date = models.DateField(null=True, blank=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="uploaded_documents",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.category})"
