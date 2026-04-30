from django.conf import settings
from django.db import models

from core.models import TimeStampedModel


class Notification(TimeStampedModel):
    """In-app notification for a user."""

    TYPE_CHOICES = [
        # Leave
        ("leave_request", "Leave Request"),
        ("leave_approved", "Leave Approved"),
        ("leave_rejected", "Leave Rejected"),
        ("leave_cancelled", "Leave Cancelled"),
        # Onboarding
        ("onboarding_task", "Onboarding Task"),
        # Documents
        ("document_expiry", "Document Expiry"),
        # Recruitment
        ("interview_reminder", "Interview Reminder"),
        ("new_application", "New Application"),
        ("offer_expired", "Offer Expired"),
        ("scorecard_pending", "Scorecard Pending"),
        # Payroll
        ("payslip_ready", "Payslip Ready"),
        ("payroll_processed", "Payroll Processed"),
        # Performance
        ("review_cycle_started", "Review Cycle Started"),
        ("review_submitted", "Review Submitted"),
        ("review_request_received", "Review Request Received"),
        ("review_completed", "Review Completed"),
        ("goal_update_due", "Goal Update Due"),
        ("pip_milestone_due", "PIP Milestone Due"),
        ("pip_milestone_overdue", "PIP Milestone Overdue"),
        ("kudos_received", "Kudos Received"),
        ("calibration_session_ready", "Calibration Session Ready"),
        # Learning
        ("course_enrollment_confirmed", "Course Enrollment Confirmed"),
        ("course_completed", "Course Completed"),
        ("certification_expiring", "Certification Expiring"),
        ("certification_expired", "Certification Expired"),
        ("learning_path_completed", "Learning Path Completed"),
        ("learning_budget_low", "Learning Budget Low"),
        # General
        ("announcement", "Announcement"),
        ("system", "System"),
    ]

    PRIORITY_CHOICES = [
        ("low", "Low"),
        ("normal", "Normal"),
        ("high", "High"),
        ("urgent", "Urgent"),
    ]

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    type = models.CharField(max_length=40, choices=TYPE_CHOICES)
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default="normal")

    title = models.CharField(max_length=255)
    message = models.TextField()
    action_url = models.CharField(max_length=500, blank=True, default="")

    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)

    # Optional reference to the object that triggered this notification
    related_object_type = models.CharField(max_length=100, blank=True, default="")
    related_object_id = models.UUIDField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "is_read"]),
            models.Index(fields=["recipient", "type"]),
        ]

    def __str__(self):
        return f"{self.title} -> {self.recipient}"
