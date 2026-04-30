from django.conf import settings
from django.db import models

from core.models import TenantModel


class LeaveType(TenantModel):
    """Types of leave available in an organization (e.g., Annual, Sick, Parental)."""

    name = models.CharField(max_length=100)
    code = models.CharField(max_length=20)
    description = models.TextField(blank=True, default="")
    color = models.CharField(max_length=7, default="#4F46E5", help_text="Hex color for calendar")
    is_paid = models.BooleanField(default=True)
    requires_approval = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = [("organization", "code")]
        ordering = ["name"]

    def __str__(self):
        return self.name


class LeavePolicy(TenantModel):
    """
    Defines accrual and usage rules for a leave type.
    Can be scoped to specific employment types or departments.
    """

    ACCRUAL_FREQUENCY_CHOICES = [
        ("annual", "Annual (all at once)"),
        ("monthly", "Monthly"),
        ("bi_weekly", "Bi-Weekly"),
        ("none", "No Accrual (fixed allocation)"),
    ]

    CARRY_OVER_CHOICES = [
        ("none", "No Carry Over"),
        ("limited", "Limited Carry Over"),
        ("unlimited", "Unlimited Carry Over"),
    ]

    leave_type = models.ForeignKey(
        LeaveType, on_delete=models.CASCADE, related_name="policies"
    )
    name = models.CharField(max_length=255)

    # Allocation
    days_per_year = models.DecimalField(max_digits=5, decimal_places=1)
    accrual_frequency = models.CharField(
        max_length=20, choices=ACCRUAL_FREQUENCY_CHOICES, default="annual"
    )

    # Usage rules
    max_consecutive_days = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="Maximum days in a single request"
    )
    min_days_per_request = models.DecimalField(
        max_digits=3, decimal_places=1, default=0.5, help_text="Minimum (supports half-day)"
    )
    advance_notice_days = models.PositiveSmallIntegerField(
        default=0, help_text="Days in advance a request must be submitted"
    )

    # Carry over
    carry_over_policy = models.CharField(
        max_length=20, choices=CARRY_OVER_CHOICES, default="none"
    )
    max_carry_over_days = models.DecimalField(
        max_digits=5, decimal_places=1, null=True, blank=True
    )

    # Eligibility
    applicable_employment_types = models.JSONField(
        default=list,
        blank=True,
        help_text='e.g., ["full_time", "part_time"]',
    )
    applicable_departments = models.ManyToManyField(
        "departments.Department",
        blank=True,
        related_name="leave_policies",
    )
    waiting_period_days = models.PositiveSmallIntegerField(
        default=0, help_text="Days after hire before leave is available"
    )

    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["leave_type__name", "name"]
        verbose_name_plural = "Leave policies"

    def __str__(self):
        return f"{self.name} ({self.leave_type})"


class LeaveBalance(TenantModel):
    """Tracks leave balance for each employee per leave type per year."""

    employee = models.ForeignKey(
        "employees.EmployeeProfile",
        on_delete=models.CASCADE,
        related_name="leave_balances",
    )
    leave_type = models.ForeignKey(
        LeaveType, on_delete=models.CASCADE, related_name="balances"
    )
    policy = models.ForeignKey(
        LeavePolicy,
        on_delete=models.CASCADE,
        related_name="balances",
    )
    year = models.PositiveSmallIntegerField()

    # Balance tracking
    entitled_days = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    accrued_days = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    used_days = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    pending_days = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    carried_over_days = models.DecimalField(max_digits=5, decimal_places=1, default=0)

    class Meta:
        unique_together = [("employee", "leave_type", "year")]
        ordering = ["-year", "leave_type__name"]

    def __str__(self):
        return f"{self.employee} - {self.leave_type} ({self.year})"

    @property
    def available_days(self):
        return self.accrued_days + self.carried_over_days - self.used_days - self.pending_days


class LeaveRequest(TenantModel):
    """A request for leave submitted by an employee."""

    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("pending", "Pending Approval"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("cancelled", "Cancelled"),
    ]

    employee = models.ForeignKey(
        "employees.EmployeeProfile",
        on_delete=models.CASCADE,
        related_name="leave_requests",
    )
    leave_type = models.ForeignKey(
        LeaveType, on_delete=models.CASCADE, related_name="requests"
    )

    start_date = models.DateField()
    end_date = models.DateField()
    days_requested = models.DecimalField(max_digits=5, decimal_places=1)
    is_half_day = models.BooleanField(default=False)
    half_day_period = models.CharField(
        max_length=10,
        blank=True,
        default="",
        choices=[("morning", "Morning"), ("afternoon", "Afternoon")],
    )

    reason = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")

    # Approval chain
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_leave_requests",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True, default="")

    # Attachment (e.g., medical certificate)
    attachment_url = models.URLField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["employee", "status"]),
            models.Index(fields=["start_date", "end_date"]),
        ]

    def __str__(self):
        return f"{self.employee} - {self.leave_type} ({self.start_date} to {self.end_date})"


class LeaveApproval(TenantModel):
    """Tracks each step in a multi-level approval chain."""

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
    ]

    leave_request = models.ForeignKey(
        LeaveRequest, on_delete=models.CASCADE, related_name="approvals"
    )
    approver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="leave_approvals",
    )
    level = models.PositiveSmallIntegerField(
        default=1, help_text="Approval level (1 = first approver, 2 = second, etc.)"
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    comments = models.TextField(blank=True, default="")
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["level"]
        unique_together = [("leave_request", "level")]

    def __str__(self):
        return f"Level {self.level} - {self.approver} ({self.status})"


class Holiday(TenantModel):
    """Organization or location-specific holidays."""

    name = models.CharField(max_length=255)
    date = models.DateField()
    is_recurring = models.BooleanField(
        default=False, help_text="Recurs every year on the same date"
    )
    location = models.ForeignKey(
        "departments.Location",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="holidays",
        help_text="Null = applies to all locations",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["date"]

    def __str__(self):
        return f"{self.name} ({self.date})"


class AttendanceRecord(TenantModel):
    """Daily attendance record for an employee."""

    STATUS_CHOICES = [
        ("present", "Present"),
        ("absent", "Absent"),
        ("half_day", "Half Day"),
        ("on_leave", "On Leave"),
        ("holiday", "Holiday"),
        ("weekend", "Weekend"),
    ]

    employee = models.ForeignKey(
        "employees.EmployeeProfile",
        on_delete=models.CASCADE,
        related_name="attendance_records",
    )
    date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="present")

    clock_in = models.DateTimeField(null=True, blank=True)
    clock_out = models.DateTimeField(null=True, blank=True)
    break_duration_minutes = models.PositiveSmallIntegerField(default=0)

    # Overtime
    overtime_hours = models.DecimalField(max_digits=4, decimal_places=2, default=0)
    overtime_approved = models.BooleanField(default=False)
    overtime_approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    notes = models.TextField(blank=True, default="")

    class Meta:
        unique_together = [("employee", "date")]
        ordering = ["-date"]
        indexes = [
            models.Index(fields=["organization", "date"]),
        ]

    def __str__(self):
        return f"{self.employee} - {self.date} ({self.status})"

    @property
    def total_hours(self):
        if self.clock_in and self.clock_out:
            delta = self.clock_out - self.clock_in
            hours = delta.total_seconds() / 3600
            return round(hours - (self.break_duration_minutes / 60), 2)
        return 0
