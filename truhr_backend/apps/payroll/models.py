from django.conf import settings
from django.db import models

from core.models import TenantModel


class PayrollConfig(TenantModel):
    """Organization-level payroll configuration."""

    FREQUENCY_CHOICES = [
        ("monthly", "Monthly"),
        ("biweekly", "Bi-Weekly"),
        ("weekly", "Weekly"),
    ]

    name = models.CharField(max_length=100, default="Default Payroll")
    currency = models.CharField(max_length=3, default="GHS")
    pay_frequency = models.CharField(
        max_length=20, choices=FREQUENCY_CHOICES, default="monthly"
    )
    pay_day = models.PositiveSmallIntegerField(
        default=28,
        help_text="Day of month for monthly payroll (1-28)",
    )

    # Tax jurisdiction
    jurisdiction = models.CharField(
        max_length=50, default="GH",
        help_text="ISO country code for tax calculations",
    )

    # Employer statutory rates (Ghana defaults)
    employer_ssnit_rate = models.DecimalField(
        max_digits=5, decimal_places=2, default=13.00,
        help_text="Employer SSNIT contribution rate (%)",
    )
    employee_ssnit_rate = models.DecimalField(
        max_digits=5, decimal_places=2, default=5.50,
        help_text="Employee SSNIT contribution rate (%)",
    )
    employer_tier2_rate = models.DecimalField(
        max_digits=5, decimal_places=2, default=0.00,
        help_text="Employer Tier 2 pension rate (%)",
    )
    employee_tier2_rate = models.DecimalField(
        max_digits=5, decimal_places=2, default=5.00,
        help_text="Employee Tier 2 pension rate (%)",
    )
    employer_tier3_rate = models.DecimalField(
        max_digits=5, decimal_places=2, default=0.00,
        help_text="Employer Tier 3 (voluntary) rate (%)",
    )
    employee_tier3_rate = models.DecimalField(
        max_digits=5, decimal_places=2, default=0.00,
        help_text="Employee Tier 3 (voluntary) rate (%)",
    )

    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Payroll Configuration"
        verbose_name_plural = "Payroll Configurations"

    def __str__(self):
        return f"{self.name} ({self.organization.name})"


class TaxBracket(TenantModel):
    """
    Configurable income tax brackets per jurisdiction.
    Ghana GRA PAYE brackets by default.
    """

    config = models.ForeignKey(
        PayrollConfig, on_delete=models.CASCADE, related_name="tax_brackets"
    )
    lower_limit = models.DecimalField(max_digits=12, decimal_places=2)
    upper_limit = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True,
        help_text="Null means no upper limit (top bracket)",
    )
    rate = models.DecimalField(
        max_digits=5, decimal_places=2,
        help_text="Tax rate as percentage (e.g., 25.00)",
    )
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "lower_limit"]
        unique_together = [("config", "order")]

    def __str__(self):
        upper = f"{self.upper_limit}" if self.upper_limit else "∞"
        return f"{self.lower_limit} – {upper} @ {self.rate}%"


class SalaryStructure(TenantModel):
    """
    Salary structure for an employee — base pay plus allowances and deductions.
    """

    employee = models.OneToOneField(
        "employees.EmployeeProfile",
        on_delete=models.CASCADE,
        related_name="salary_structure",
    )
    config = models.ForeignKey(
        PayrollConfig, on_delete=models.CASCADE, related_name="salary_structures"
    )

    # Base salary
    basic_salary = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="GHS")

    # Common allowances
    housing_allowance = models.DecimalField(
        max_digits=12, decimal_places=2, default=0
    )
    transport_allowance = models.DecimalField(
        max_digits=12, decimal_places=2, default=0
    )
    meal_allowance = models.DecimalField(
        max_digits=12, decimal_places=2, default=0
    )
    utility_allowance = models.DecimalField(
        max_digits=12, decimal_places=2, default=0
    )

    # Flexible additional allowances / deductions (JSONB)
    additional_allowances = models.JSONField(
        default=list, blank=True,
        help_text='e.g., [{"name": "Risk Allowance", "amount": 500.00}]',
    )
    additional_deductions = models.JSONField(
        default=list, blank=True,
        help_text='e.g., [{"name": "Staff Loan Repayment", "amount": 200.00}]',
    )

    # Opt-in flags
    is_ssnit_contributor = models.BooleanField(
        default=True, help_text="Subject to SSNIT Tier 1"
    )
    is_tier2_contributor = models.BooleanField(
        default=True, help_text="Subject to Tier 2 pension"
    )
    is_tier3_contributor = models.BooleanField(
        default=False, help_text="Opted in to voluntary Tier 3"
    )

    effective_date = models.DateField(help_text="Date this structure takes effect")
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Salary Structure"

    def __str__(self):
        return f"{self.employee} — {self.currency} {self.basic_salary}"

    @property
    def gross_salary(self):
        """Total gross = basic + all allowances."""
        total = (
            self.basic_salary
            + self.housing_allowance
            + self.transport_allowance
            + self.meal_allowance
            + self.utility_allowance
        )
        for item in (self.additional_allowances or []):
            total += item.get("amount", 0)
        return total

    @property
    def total_additional_deductions(self):
        total = 0
        for item in (self.additional_deductions or []):
            total += item.get("amount", 0)
        return total


class PayrollRun(TenantModel):
    """
    A payroll run for a specific period.
    Processes all employees and generates payslips.
    """

    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("processing", "Processing"),
        ("completed", "Completed"),
        ("approved", "Approved"),
        ("paid", "Paid"),
        ("cancelled", "Cancelled"),
    ]

    config = models.ForeignKey(
        PayrollConfig, on_delete=models.CASCADE, related_name="payroll_runs"
    )
    name = models.CharField(max_length=100)
    period_start = models.DateField()
    period_end = models.DateField()
    pay_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")

    # Totals (calculated after processing)
    total_gross = models.DecimalField(
        max_digits=14, decimal_places=2, default=0
    )
    total_net = models.DecimalField(
        max_digits=14, decimal_places=2, default=0
    )
    total_tax = models.DecimalField(
        max_digits=14, decimal_places=2, default=0
    )
    total_employer_cost = models.DecimalField(
        max_digits=14, decimal_places=2, default=0
    )
    employee_count = models.PositiveIntegerField(default=0)

    # Audit
    processed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="processed_payrolls",
    )
    processed_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="approved_payrolls",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-period_start"]
        indexes = [
            models.Index(fields=["organization", "status"]),
            models.Index(fields=["period_start", "period_end"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.get_status_display()})"


class Payslip(TenantModel):
    """
    Individual payslip for an employee within a payroll run.
    Stores the full breakdown for auditability.
    """

    payroll_run = models.ForeignKey(
        PayrollRun, on_delete=models.CASCADE, related_name="payslips"
    )
    employee = models.ForeignKey(
        "employees.EmployeeProfile",
        on_delete=models.CASCADE,
        related_name="payslips",
    )

    # Period
    period_start = models.DateField()
    period_end = models.DateField()

    # Earnings
    basic_salary = models.DecimalField(max_digits=12, decimal_places=2)
    housing_allowance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    transport_allowance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    meal_allowance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    utility_allowance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    other_allowances = models.JSONField(default=list, blank=True)
    gross_salary = models.DecimalField(max_digits=12, decimal_places=2)

    # Employee deductions
    employee_ssnit = models.DecimalField(
        max_digits=12, decimal_places=2, default=0,
        help_text="Employee SSNIT Tier 1 contribution",
    )
    employee_tier2 = models.DecimalField(
        max_digits=12, decimal_places=2, default=0,
        help_text="Employee Tier 2 pension",
    )
    employee_tier3 = models.DecimalField(
        max_digits=12, decimal_places=2, default=0,
        help_text="Employee Tier 3 (voluntary)",
    )
    taxable_income = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    paye_tax = models.DecimalField(
        max_digits=12, decimal_places=2, default=0,
        help_text="GRA PAYE income tax",
    )
    other_deductions = models.JSONField(default=list, blank=True)
    total_deductions = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    # Net pay
    net_salary = models.DecimalField(max_digits=12, decimal_places=2)

    # Employer costs (not deducted from employee)
    employer_ssnit = models.DecimalField(
        max_digits=12, decimal_places=2, default=0,
        help_text="Employer SSNIT contribution",
    )
    employer_tier2 = models.DecimalField(
        max_digits=12, decimal_places=2, default=0,
    )
    employer_tier3 = models.DecimalField(
        max_digits=12, decimal_places=2, default=0,
    )
    total_employer_cost = models.DecimalField(
        max_digits=12, decimal_places=2, default=0,
        help_text="Gross salary + employer statutory contributions",
    )

    # Document
    document_url = models.URLField(blank=True, default="")
    currency = models.CharField(max_length=3, default="GHS")

    # Status
    is_published = models.BooleanField(
        default=False, help_text="Visible to the employee"
    )

    class Meta:
        ordering = ["-period_start"]
        unique_together = [("payroll_run", "employee")]
        indexes = [
            models.Index(fields=["employee", "period_start"]),
        ]

    def __str__(self):
        return f"Payslip: {self.employee} ({self.period_start} – {self.period_end})"


class PayrollCalendar(TenantModel):
    """
    Planned payroll schedule for the fiscal year.
    Used by Celery Beat to trigger batch processing.
    """

    config = models.ForeignKey(
        PayrollConfig, on_delete=models.CASCADE, related_name="calendar_entries"
    )
    period_start = models.DateField()
    period_end = models.DateField()
    pay_date = models.DateField()
    label = models.CharField(
        max_length=100, blank=True, default="",
        help_text='e.g., "January 2026"',
    )
    is_processed = models.BooleanField(default=False)
    payroll_run = models.OneToOneField(
        PayrollRun, on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="calendar_entry",
    )

    class Meta:
        ordering = ["period_start"]
        unique_together = [("config", "period_start")]

    def __str__(self):
        return f"{self.label or self.period_start} — {'Processed' if self.is_processed else 'Pending'}"


class BankDetail(TenantModel):
    """Employee bank account details for salary payments."""

    employee = models.OneToOneField(
        "employees.EmployeeProfile",
        on_delete=models.CASCADE,
        related_name="bank_detail",
    )
    bank_name = models.CharField(max_length=200)
    branch_name = models.CharField(max_length=200, blank=True, default="")
    account_number = models.CharField(max_length=50)
    account_name = models.CharField(max_length=200)
    swift_code = models.CharField(max_length=20, blank=True, default="")
    mobile_money_provider = models.CharField(
        max_length=50, blank=True, default="",
        help_text="e.g., MTN MoMo, Vodafone Cash, AirtelTigo Money",
    )
    mobile_money_number = models.CharField(max_length=20, blank=True, default="")
    is_primary = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Bank Detail"

    def __str__(self):
        return f"{self.account_name} — {self.bank_name} ({self.account_number[-4:]})"
