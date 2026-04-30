import logging
from datetime import date, timedelta

from celery import shared_task
from django.utils import timezone

logger = logging.getLogger(__name__)


@shared_task(name="apps.onboarding.tasks.send_onboarding_task_reminders")
def send_onboarding_task_reminders():
    """
    Send reminder notifications for onboarding/offboarding tasks
    that are due within the next 2 days or overdue.
    """
    from apps.notifications.models import Notification
    from apps.onboarding.models import OnboardingTask

    today = date.today()
    reminder_cutoff = today + timedelta(days=2)

    overdue_tasks = OnboardingTask.objects.filter(
        status__in=["pending", "in_progress"],
        due_date__lte=reminder_cutoff,
        assigned_to__isnull=False,
    ).select_related("assigned_to", "workflow__employee__user")

    created = 0
    for task in overdue_tasks:
        is_overdue = task.due_date and task.due_date < today
        title = (
            f"OVERDUE: {task.title}" if is_overdue
            else f"Upcoming: {task.title} (due {task.due_date})"
        )
        employee_name = task.workflow.employee.user.full_name

        Notification.objects.get_or_create(
            recipient=task.assigned_to,
            type="onboarding_task",
            related_object_id=task.pk,
            defaults={
                "title": title,
                "message": (
                    f"Onboarding task for {employee_name}: {task.title}. "
                    f"Due: {task.due_date}."
                ),
                "priority": "high" if is_overdue else "normal",
                "action_url": f"/onboarding/workflows/{task.workflow_id}",
                "related_object_type": "onboarding.OnboardingTask",
            },
        )
        created += 1

    logger.info("Sent %d onboarding task reminders", created)
    return created


@shared_task(name="apps.onboarding.tasks.auto_start_onboarding_workflows")
def auto_start_onboarding_workflows():
    """
    Automatically transition workflows from not_started to in_progress
    when the target start date is reached.
    """
    from apps.onboarding.models import OnboardingWorkflow

    today = date.today()
    workflows = OnboardingWorkflow.objects.filter(
        status="not_started",
        target_start_date__lte=today,
    )

    count = workflows.update(status="in_progress", updated_at=timezone.now())
    logger.info("Auto-started %d onboarding workflows", count)
    return count
