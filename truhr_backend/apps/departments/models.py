from django.db import models
from mptt.models import MPTTModel, TreeForeignKey

from core.models import TenantModel


class Department(TenantModel, MPTTModel):
    """Hierarchical department structure using MPTT for efficient tree queries."""

    name = models.CharField(max_length=255)
    code = models.CharField(max_length=20, blank=True, default="")
    description = models.TextField(blank=True, default="")
    parent = TreeForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="children",
    )
    head = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="headed_departments",
    )
    is_active = models.BooleanField(default=True)

    class MPTTMeta:
        order_insertion_by = ["name"]

    class Meta:
        unique_together = [("organization", "code")]
        indexes = [models.Index(fields=["organization", "is_active"])]
        ordering = ["name"]

    def __str__(self):
        return self.name


class Location(TenantModel):
    """Office or site location."""

    name = models.CharField(max_length=255)
    address_line1 = models.CharField(max_length=255)
    address_line2 = models.CharField(max_length=255, blank=True, default="")
    city = models.CharField(max_length=100)
    state_province = models.CharField(max_length=100, blank=True, default="")
    country = models.CharField(max_length=100, default="Ghana")
    postal_code = models.CharField(max_length=20, blank=True, default="")
    timezone = models.CharField(max_length=50, default="UTC")
    is_headquarters = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.city})"


class JobTitle(TenantModel):
    """Standardized job titles within an organization."""

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    level = models.CharField(
        max_length=50,
        blank=True,
        default="",
        help_text="e.g., Junior, Mid, Senior, Lead, Principal",
    )
    job_family = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="e.g., Engineering, Sales, Marketing",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = [("organization", "title")]
        ordering = ["title"]

    def __str__(self):
        return self.title


class CostCenter(TenantModel):
    """Financial tracking unit for budgeting and cost allocation."""

    code = models.CharField(max_length=20)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = [("organization", "code")]
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} - {self.name}"


class Position(TenantModel):
    """A specific budgeted position within a department."""

    title = models.ForeignKey(JobTitle, on_delete=models.PROTECT, related_name="positions")
    department = models.ForeignKey(
        Department, on_delete=models.CASCADE, related_name="positions"
    )
    location = models.ForeignKey(
        Location,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="positions",
    )
    cost_center = models.ForeignKey(
        CostCenter,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="positions",
    )
    is_filled = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    headcount = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ["title__title"]

    def __str__(self):
        return f"{self.title} - {self.department}"


class Team(TenantModel):
    """Cross-functional or within-department team."""

    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="teams",
    )
    lead = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="led_teams",
    )
    members = models.ManyToManyField(
        "accounts.User",
        related_name="member_of_teams",
        blank=True,
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name
