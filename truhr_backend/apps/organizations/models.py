import uuid

from django.db import models

from core.models import TimeStampedModel


class Organization(TimeStampedModel):
    """Top-level tenant. Every business entity in TruHR is scoped to an Organization."""

    name = models.CharField(max_length=255)
    slug = models.SlugField(unique=True, max_length=100)
    code = models.CharField(
        max_length=20,
        unique=True,
        db_index=True,
        help_text="Unique code for employees to join this organization.",
    )
    domain = models.CharField(max_length=255, blank=True, default="")

    # Branding
    logo_url = models.URLField(blank=True, default="")
    primary_color = models.CharField(max_length=7, default="#4F46E5")
    secondary_color = models.CharField(max_length=7, default="#10B981")

    # Settings
    timezone = models.CharField(max_length=50, default="UTC")
    date_format = models.CharField(max_length=20, default="YYYY-MM-DD")
    fiscal_year_start_month = models.PositiveSmallIntegerField(default=1)
    default_currency = models.CharField(max_length=3, default="GHS")
    country = models.CharField(max_length=100, default="Ghana")

    # Feature flags and flexible config
    settings = models.JSONField(default=dict, blank=True)

    # Subscription
    is_active = models.BooleanField(default=True)
    subscription_plan = models.CharField(
        max_length=20,
        default="free",
        choices=[
            ("free", "Free"),
            ("starter", "Starter"),
            ("pro", "Pro"),
            ("enterprise", "Enterprise"),
        ],
    )
    max_employees = models.PositiveIntegerField(default=10)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name
