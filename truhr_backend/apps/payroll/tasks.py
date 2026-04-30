import logging
from datetime import date

from celery import shared_task
from django.utils import timezone

logger = logging.getLogger(__name__)


@shared_task(name="apps.payroll.tasks.auto_create_payroll_runs")
def auto_create_payroll_runs():
    """
    Check the payroll calendar for upcoming entries and
    automatically create draft payroll runs when the pay date
    is within 5 days.
    """
    from apps.payroll.models import PayrollCalendar, PayrollRun

    today = date.today()
    cutoff = today + __import__("datetime").timedelta(days=5)

    pending_entries = PayrollCalendar.objects.filter(
        is_processed=False,
        pay_date__lte=cutoff,
        payroll_run__isnull=True,
    ).select_related("config")

    created = 0
    for entry in pending_entries:
        run = PayrollRun.objects.create(
            organization=entry.organization,
            config=entry.config,
            name=entry.label or f"Payroll {entry.period_start}",
            period_start=entry.period_start,
            period_end=entry.period_end,
            pay_date=entry.pay_date,
            status="draft",
        )
        entry.payroll_run = run
        entry.save(update_fields=["payroll_run", "updated_at"])
        created += 1

    logger.info("Auto-created %d draft payroll runs from calendar", created)
    return created


@shared_task(name="apps.payroll.tasks.send_payslip_notifications")
def send_payslip_notifications():
    """
    Notify employees when their payslips are published (after a payroll run is
    marked as paid). Creates an in-app notification and sends an email with the
    payslip PDF attached via WeasyPrint.
    """
    from django.core.mail import EmailMessage

    from apps.notifications.models import Notification
    from apps.payroll.models import Payslip
    from apps.payroll.utils import generate_payslip_pdf

    # Find recently published payslips that haven't been notified yet.
    # We check for the absence of a matching Notification to avoid duplicates.
    recent_payslips = (
        Payslip.objects.filter(
            is_published=True,
            payroll_run__status="paid",
        )
        .select_related(
            "employee__user",
            "employee__department",
            "organization",
            "payroll_run",
        )
        .exclude(
            # Skip payslips already notified
            pk__in=Notification.objects.filter(
                type="payslip_ready",
            ).values_list("related_object_id", flat=True)
        )
    )

    created = 0
    for payslip in recent_payslips:
        user = payslip.employee.user
        period_label = payslip.period_start.strftime("%B %Y")
        net_pay = f"{payslip.currency} {payslip.net_salary:,.2f}"

        # ── In-app notification ──────────────────────────────────────────
        Notification.objects.get_or_create(
            recipient=user,
            type="payslip_ready",
            related_object_id=payslip.pk,
            defaults={
                "title": f"Payslip ready: {period_label}",
                "message": (
                    f"Your payslip for {period_label} is now available. "
                    f"Net pay: {net_pay}."
                ),
                "priority": "normal",
                "action_url": f"/payroll/my-payslips/{payslip.pk}",
                "related_object_type": "payroll.Payslip",
            },
        )

        # ── Email with PDF attachment ────────────────────────────────────
        if user.email:
            try:
                pdf_bytes = generate_payslip_pdf(payslip)
                filename = (
                    f"payslip_{payslip.period_start.strftime('%Y-%m')}.pdf"
                )
                email = EmailMessage(
                    subject=f"Your Payslip for {period_label} — {payslip.organization.name}",
                    body=(
                        f"Dear {user.get_full_name() or user.email},\n\n"
                        f"Your payslip for {period_label} is now available.\n"
                        f"Net Pay: {net_pay}\n\n"
                        f"Please find your payslip attached to this email.\n"
                        f"You can also view it online at: "
                        f"/payroll/my-payslips/{payslip.pk}\n\n"
                        f"Regards,\n{payslip.organization.name}"
                    ),
                    to=[user.email],
                )
                email.attach(filename, pdf_bytes, "application/pdf")
                email.send(fail_silently=False)
            except Exception:
                logger.exception(
                    "Failed to send payslip email to %s for payslip %s",
                    user.email,
                    payslip.pk,
                )

        created += 1

    logger.info("Sent %d payslip notifications", created)
    return created


@shared_task(name="apps.payroll.tasks.generate_payroll_report")
def generate_payroll_report(payroll_run_id):
    """
    Generate a summary report for a completed payroll run.
    This could be extended to produce PDF / CSV exports.
    """
    from apps.payroll.models import PayrollRun

    try:
        run = PayrollRun.objects.get(pk=payroll_run_id)
    except PayrollRun.DoesNotExist:
        logger.error("PayrollRun %s not found for report generation", payroll_run_id)
        return None

    payslips = run.payslips.select_related("employee__user").all()

    report = {
        "run_id": str(run.pk),
        "name": run.name,
        "period": f"{run.period_start} to {run.period_end}",
        "status": run.status,
        "employee_count": run.employee_count,
        "total_gross": str(run.total_gross),
        "total_net": str(run.total_net),
        "total_tax": str(run.total_tax),
        "total_employer_cost": str(run.total_employer_cost),
        "employees": [],
    }

    for ps in payslips:
        report["employees"].append({
            "name": ps.employee.user.full_name,
            "employee_id": ps.employee.employee_id,
            "gross": str(ps.gross_salary),
            "deductions": str(ps.total_deductions),
            "net": str(ps.net_salary),
            "paye": str(ps.paye_tax),
            "ssnit": str(ps.employee_ssnit),
        })

    logger.info("Generated payroll report for run %s with %d employees", run.name, len(report["employees"]))
    return report
