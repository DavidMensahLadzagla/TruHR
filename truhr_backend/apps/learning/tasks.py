"""
Celery tasks for Learning & Development.
"""
from celery import shared_task
from django.utils import timezone


@shared_task(name="apps.learning.tasks.check_certification_expiry")
def check_certification_expiry():
    """
    Weekly on Monday at 7am: find certifications expiring within the notice window
    and send renewal reminders. Uses expiry_notified_at for deduplication.
    """
    from apps.notifications.models import Notification
    from .models import EmployeeCertification

    today = timezone.now().date()
    notifications = []

    # Find certifications that are expiring soon and haven't been notified yet
    expiring = EmployeeCertification.objects.filter(
        status__in=("valid", "expiring_soon"),
        expiry_date__isnull=False,
        expiry_notified_at__isnull=True,
    ).select_related("employee", "certification")

    for cert in expiring:
        notice_days = cert.certification.renewal_notice_days
        days_until_expiry = (cert.expiry_date - today).days

        if 0 <= days_until_expiry <= notice_days:
            notifications.append(
                Notification(
                    recipient=cert.employee,
                    type="certification_expiring",
                    priority="high",
                    title=f"Certification Expiring in {days_until_expiry} day(s): {cert.certification.name}",
                    message=(
                        f"Your '{cert.certification.name}' certification expires on "
                        f"{cert.expiry_date}. Please renew it before it expires."
                    ),
                    action_url=f"/learning/certifications/{cert.id}",
                    related_object_type="learning.EmployeeCertification",
                    related_object_id=cert.id,
                )
            )
            cert.expiry_notified_at = timezone.now()
            if days_until_expiry <= notice_days:
                cert.status = "expiring_soon"
            cert.save(update_fields=["expiry_notified_at", "status"])

    # Find expired certifications and notify employee + manager
    newly_expired = EmployeeCertification.objects.filter(
        status__in=("valid", "expiring_soon"),
        expiry_date__lt=today,
    ).select_related("employee", "certification")

    for cert in newly_expired:
        cert.status = "expired"
        cert.save(update_fields=["status"])

        notifications.append(
            Notification(
                recipient=cert.employee,
                type="certification_expired",
                priority="urgent",
                title=f"Certification Expired: {cert.certification.name}",
                message=(
                    f"Your '{cert.certification.name}' certification expired on "
                    f"{cert.expiry_date}. Please renew immediately."
                ),
                action_url=f"/learning/certifications/{cert.id}",
                related_object_type="learning.EmployeeCertification",
                related_object_id=cert.id,
            )
        )

    if notifications:
        Notification.objects.bulk_create(notifications, ignore_conflicts=True)

    return f"Processed {len(notifications)} certification expiry notification(s)."


@shared_task(name="apps.learning.tasks.send_learning_budget_alerts")
def send_learning_budget_alerts():
    """
    Monthly on the 1st at 9am: notify employees whose learning budget utilization
    has crossed 80% (i.e., less than 20% remaining).
    """
    from apps.notifications.models import Notification
    from .models import LearningBudget

    current_year = timezone.now().year
    budgets = LearningBudget.objects.filter(
        year=current_year,
        scope="employee",
        employee__isnull=False,
    ).select_related("employee")

    notifications = []
    for budget in budgets:
        utilization = budget.utilization_pct
        if utilization >= 80:
            remaining = float(budget.remaining_amount)
            notifications.append(
                Notification(
                    recipient=budget.employee,
                    type="learning_budget_low",
                    priority="normal",
                    title="Learning Budget Alert: Less than 20% Remaining",
                    message=(
                        f"You have used {utilization:.1f}% of your {current_year} learning budget. "
                        f"Remaining: {budget.currency} {remaining:.2f}."
                    ),
                    action_url="/learning/budget",
                    related_object_type="learning.LearningBudget",
                    related_object_id=budget.id,
                )
            )

    if notifications:
        Notification.objects.bulk_create(notifications, ignore_conflicts=True)

    return f"Sent {len(notifications)} learning budget alert(s)."


@shared_task(name="apps.learning.tasks.update_course_search_vectors")
def update_course_search_vectors():
    """
    Weekly: rebuild search vectors for all published courses.
    Replicates the pattern used for Employee/Job search vectors.
    """
    from django.contrib.postgres.search import SearchVector
    from .models import Course

    Course.objects.filter(status="published").update(
        search_vector=(
            SearchVector("title", weight="A")
            + SearchVector("description", weight="B")
            + SearchVector("provider_name", weight="C")
        )
    )
    return "Course search vectors updated."


@shared_task(name="apps.learning.tasks.sync_learning_path_progress")
def sync_learning_path_progress():
    """
    Daily: recalculate progress for all active learning path enrollments.
    Ensures consistency when individual course enrollments are completed.
    """
    from .models import LearningPathEnrollment
    from .utils import calculate_learning_path_progress

    enrollments = LearningPathEnrollment.objects.filter(
        is_completed=False
    ).select_related("learning_path", "employee")

    updated = 0
    for enrollment in enrollments:
        progress = calculate_learning_path_progress(enrollment)
        enrollment.progress_pct = progress
        if progress >= 100:
            enrollment.is_completed = True
            enrollment.completed_at = timezone.now()
            # Send notification
            from apps.notifications.models import Notification
            Notification.objects.get_or_create(
                recipient=enrollment.employee,
                type="learning_path_completed",
                related_object_type="learning.LearningPathEnrollment",
                related_object_id=enrollment.id,
                defaults={
                    "priority": "normal",
                    "title": f"Learning Path Completed: {enrollment.learning_path.title}",
                    "message": (
                        f"Congratulations! You have completed the "
                        f"'{enrollment.learning_path.title}' learning path."
                    ),
                    "action_url": f"/learning/paths/{enrollment.learning_path_id}",
                },
            )
        enrollment.save(update_fields=["progress_pct", "is_completed", "completed_at", "updated_at"])
        updated += 1

    return f"Synced progress for {updated} learning path enrollment(s)."
