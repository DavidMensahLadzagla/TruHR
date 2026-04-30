"""
Payroll PDF utilities using WeasyPrint.
"""
import logging
from io import BytesIO

from django.template.loader import render_to_string

logger = logging.getLogger(__name__)


def generate_payslip_pdf(payslip) -> bytes:
    """
    Render a Payslip instance to a PDF byte string using WeasyPrint.

    Args:
        payslip: A Payslip model instance with all related fields populated.

    Returns:
        bytes: The rendered PDF content.
    """
    try:
        from weasyprint import HTML, CSS  # type: ignore[import]
    except ImportError:
        logger.error(
            "WeasyPrint is not installed. Run: pip install weasyprint"
        )
        raise

    org = payslip.organization
    employee = payslip.employee
    user = employee.user

    context = {
        # Organisation
        "org_name": org.name,
        "org_logo_url": org.logo_url or "",
        "org_primary_color": org.primary_color or "#4F46E5",
        # Employee
        "employee_name": user.get_full_name() or str(user),
        "employee_id": getattr(employee, "employee_id", ""),
        "job_title": getattr(employee, "job_title", ""),
        "department": str(employee.department) if hasattr(employee, "department") and employee.department else "",
        # Period
        "period_start": payslip.period_start,
        "period_end": payslip.period_end,
        "currency": payslip.currency,
        # Earnings
        "basic_salary": payslip.basic_salary,
        "housing_allowance": payslip.housing_allowance,
        "transport_allowance": payslip.transport_allowance,
        "meal_allowance": payslip.meal_allowance,
        "utility_allowance": payslip.utility_allowance,
        "other_allowances": payslip.other_allowances or [],
        "gross_salary": payslip.gross_salary,
        # Deductions
        "employee_ssnit": payslip.employee_ssnit,
        "employee_tier2": payslip.employee_tier2,
        "employee_tier3": payslip.employee_tier3,
        "taxable_income": payslip.taxable_income,
        "paye_tax": payslip.paye_tax,
        "other_deductions": payslip.other_deductions or [],
        "total_deductions": payslip.total_deductions,
        "net_salary": payslip.net_salary,
        # Employer contributions
        "employer_ssnit": payslip.employer_ssnit,
        "employer_tier2": payslip.employer_tier2,
        "employer_tier3": payslip.employer_tier3,
        "total_employer_cost": payslip.total_employer_cost,
    }

    html_string = render_to_string("payroll/payslip_pdf.html", context)
    pdf_bytes = HTML(string=html_string).write_pdf()
    return pdf_bytes
