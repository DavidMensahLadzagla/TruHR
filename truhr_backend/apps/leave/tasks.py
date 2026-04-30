"""Celery tasks for leave management."""

import logging
from datetime import date
from decimal import Decimal

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task
def accrue_leave_balances():
    """
    Monthly task: accrue leave balances for all active employees
    with monthly accrual policies.
    """
    from apps.employees.models import EmployeeProfile
    from apps.leave.models import LeaveBalance, LeavePolicy

    current_year = date.today().year
    monthly_policies = LeavePolicy.objects.filter(
        accrual_frequency="monthly", is_active=True
    ).select_related("leave_type")

    count = 0
    for policy in monthly_policies:
        monthly_amount = policy.days_per_year / Decimal("12")

        employees = EmployeeProfile.objects.filter(
            organization=policy.organization,
            employment_status="active",
        )

        # Filter by applicable employment types if set
        if policy.applicable_employment_types:
            employees = employees.filter(
                employment_type__in=policy.applicable_employment_types
            )

        for employee in employees:
            # Check waiting period
            if employee.hire_date:
                days_employed = (date.today() - employee.hire_date).days
                if days_employed < policy.waiting_period_days:
                    continue

            balance, created = LeaveBalance.objects.get_or_create(
                employee=employee,
                leave_type=policy.leave_type,
                year=current_year,
                organization=policy.organization,
                defaults={
                    "policy": policy,
                    "entitled_days": policy.days_per_year,
                },
            )
            balance.accrued_days += monthly_amount
            # Cap at entitled days
            if balance.accrued_days > balance.entitled_days:
                balance.accrued_days = balance.entitled_days
            balance.save(update_fields=["accrued_days", "updated_at"])
            count += 1

    logger.info("Accrued leave for %d employee-policy combinations", count)
    return count


@shared_task
def initialize_annual_leave_balances():
    """
    Yearly task: create leave balance records for the new year.
    Handles carry-over from previous year.
    """
    from apps.employees.models import EmployeeProfile
    from apps.leave.models import LeaveBalance, LeavePolicy

    current_year = date.today().year
    previous_year = current_year - 1

    active_policies = LeavePolicy.objects.filter(is_active=True).select_related(
        "leave_type"
    )

    count = 0
    for policy in active_policies:
        employees = EmployeeProfile.objects.filter(
            organization=policy.organization,
            employment_status="active",
        )

        if policy.applicable_employment_types:
            employees = employees.filter(
                employment_type__in=policy.applicable_employment_types
            )

        for employee in employees:
            # Calculate carry-over
            carried_over = Decimal("0")
            if policy.carry_over_policy != "none":
                try:
                    prev_balance = LeaveBalance.objects.get(
                        employee=employee,
                        leave_type=policy.leave_type,
                        year=previous_year,
                    )
                    remaining = prev_balance.available_days
                    if remaining > 0:
                        if policy.carry_over_policy == "unlimited":
                            carried_over = remaining
                        elif policy.carry_over_policy == "limited" and policy.max_carry_over_days:
                            carried_over = min(remaining, policy.max_carry_over_days)
                except LeaveBalance.DoesNotExist:
                    pass

            # Determine initial accrued days
            if policy.accrual_frequency == "annual":
                initial_accrued = policy.days_per_year
            else:
                initial_accrued = Decimal("0")  # Monthly/bi-weekly accrue over time

            balance, created = LeaveBalance.objects.get_or_create(
                employee=employee,
                leave_type=policy.leave_type,
                year=current_year,
                organization=policy.organization,
                defaults={
                    "policy": policy,
                    "entitled_days": policy.days_per_year,
                    "accrued_days": initial_accrued,
                    "carried_over_days": carried_over,
                },
            )

            if created:
                count += 1

    logger.info("Initialized %d leave balances for year %d", count, current_year)
    return count


@shared_task
def accrue_biweekly_leave_balances():
    """
    Bi-weekly task: accrue leave balances for all active employees
    with bi-weekly accrual policies.
    """
    from apps.employees.models import EmployeeProfile
    from apps.leave.models import LeaveBalance, LeavePolicy

    current_year = date.today().year
    biweekly_policies = LeavePolicy.objects.filter(
        accrual_frequency="bi_weekly", is_active=True
    ).select_related("leave_type")

    count = 0
    for policy in biweekly_policies:
        biweekly_amount = policy.days_per_year / Decimal("26")  # ~26 bi-weekly periods per year

        employees = EmployeeProfile.objects.filter(
            organization=policy.organization,
            employment_status="active",
        )

        if policy.applicable_employment_types:
            employees = employees.filter(
                employment_type__in=policy.applicable_employment_types
            )

        for employee in employees:
            if employee.hire_date:
                days_employed = (date.today() - employee.hire_date).days
                if days_employed < policy.waiting_period_days:
                    continue

            balance, created = LeaveBalance.objects.get_or_create(
                employee=employee,
                leave_type=policy.leave_type,
                year=current_year,
                organization=policy.organization,
                defaults={
                    "policy": policy,
                    "entitled_days": policy.days_per_year,
                },
            )
            balance.accrued_days += biweekly_amount
            if balance.accrued_days > balance.entitled_days:
                balance.accrued_days = balance.entitled_days
            balance.save(update_fields=["accrued_days", "updated_at"])
            count += 1

    logger.info("Bi-weekly accrual: processed %d employee-policy combinations", count)
    return count


@shared_task
def check_document_expiry_alerts():
    """Check for documents expiring within the next 30 days and notify employees."""
    from apps.employees.models import Document
    from apps.notifications.services import create_notification

    threshold = date.today() + __import__("datetime").timedelta(days=30)
    expiring_docs = Document.objects.filter(
        expiry_date__lte=threshold,
        expiry_date__gte=date.today(),
    ).select_related("employee__user")

    count = 0
    for doc in expiring_docs:
        days_until = (doc.expiry_date - date.today()).days
        create_notification(
            recipient=doc.employee.user,
            type="document_expiry",
            title=f"Document Expiring Soon: {doc.name}",
            message=f"Your document '{doc.name}' ({doc.category}) will expire in {days_until} days on {doc.expiry_date}.",
            action_url=f"/employees/{doc.employee.id}",
            priority="high" if days_until <= 7 else "normal",
            related_object_type="document",
            related_object_id=doc.id,
        )
        count += 1

    logger.info("Document expiry alerts: sent %d notifications", count)
    return count


@shared_task
def send_leave_notification_email(notification_id):
    """Send an email for a notification."""
    from django.core.mail import send_mail
    from django.conf import settings

    from apps.notifications.models import Notification

    try:
        notification = Notification.objects.select_related("recipient").get(
            id=notification_id
        )
    except Notification.DoesNotExist:
        logger.error("Notification %s not found", notification_id)
        return

    send_mail(
        subject=notification.title,
        message=notification.message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[notification.recipient.email],
        fail_silently=True,
    )
    logger.info("Sent email for notification %s to %s", notification_id, notification.recipient.email)
