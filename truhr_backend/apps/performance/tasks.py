"""
Celery tasks for Performance Management.
"""
from celery import shared_task
from django.utils import timezone


@shared_task(name="apps.performance.tasks.send_review_reminders")
def send_review_reminders():
    """
    Daily at 8am: send reminders to employees/managers who have pending review actions.
    """
    from apps.notifications.models import Notification
    from .models import ReviewCycle, PerformanceReview, ReviewSection

    now = timezone.now()
    today = now.date()

    # Find active cycles
    active_cycles = ReviewCycle.objects.filter(
        status__in=("self_review", "manager_review", "peer_review")
    ).select_related("organization")

    notifications = []

    for cycle in active_cycles:
        # Self-review reminders: deadline within 3 days
        if cycle.status == "self_review":
            deadline = cycle.self_review_deadline
            days_left = (deadline.date() - today).days
            if 0 <= days_left <= 3:
                pending_reviews = PerformanceReview.objects.filter(
                    cycle=cycle,
                    status__in=("not_started", "self_in_progress"),
                ).select_related("employee")
                for review in pending_reviews:
                    notifications.append(
                        Notification(
                            recipient=review.employee,
                            type="review_submitted",
                            priority="high" if days_left <= 1 else "normal",
                            title=f"Self-Review Due in {days_left} day(s): {cycle.name}",
                            message=(
                                f"Your self-review for '{cycle.name}' is due on "
                                f"{deadline.strftime('%d %b %Y')}. Please complete it."
                            ),
                            action_url=f"/performance/reviews/{review.id}/self",
                            related_object_type="performance.PerformanceReview",
                            related_object_id=review.id,
                        )
                    )

        # Manager review reminders: deadline within 3 days
        elif cycle.status == "manager_review":
            deadline = cycle.manager_review_deadline
            days_left = (deadline.date() - today).days
            if 0 <= days_left <= 3:
                pending = PerformanceReview.objects.filter(
                    cycle=cycle,
                    status__in=("self_submitted", "manager_in_progress"),
                    manager__isnull=False,
                ).select_related("manager")
                for review in pending:
                    notifications.append(
                        Notification(
                            recipient=review.manager,
                            type="review_submitted",
                            priority="high" if days_left <= 1 else "normal",
                            title=f"Manager Review Due in {days_left} day(s): {cycle.name}",
                            message=(
                                f"Your review for {review.employee.get_full_name()} "
                                f"in '{cycle.name}' is due on {deadline.strftime('%d %b %Y')}."
                            ),
                            action_url=f"/performance/reviews/{review.id}/manager",
                            related_object_type="performance.PerformanceReview",
                            related_object_id=review.id,
                        )
                    )

    if notifications:
        Notification.objects.bulk_create(notifications, ignore_conflicts=True)

    return f"Sent {len(notifications)} review reminder(s)."


@shared_task(name="apps.performance.tasks.auto_close_review_cycles")
def auto_close_review_cycles():
    """
    Daily at 00:30: advance review cycles whose phase deadline has passed.
    """
    from .models import ReviewCycle
    from .utils import advance_cycle_phase

    now = timezone.now()

    # Self review phase ended
    cycles_self = ReviewCycle.objects.filter(
        status="self_review", self_review_deadline__lt=now
    )
    for cycle in cycles_self:
        advance_cycle_phase(cycle)

    # Manager review phase ended
    cycles_mgr = ReviewCycle.objects.filter(
        status="manager_review", manager_review_deadline__lt=now
    )
    for cycle in cycles_mgr:
        advance_cycle_phase(cycle)

    # Peer review phase ended
    cycles_peer = ReviewCycle.objects.filter(
        status="peer_review", peer_review_deadline__lt=now
    )
    for cycle in cycles_peer:
        advance_cycle_phase(cycle)

    # Calibration phase ended
    cycles_cal = ReviewCycle.objects.filter(
        status="calibration", calibration_deadline__lt=now
    )
    for cycle in cycles_cal:
        advance_cycle_phase(cycle)

    total = (
        cycles_self.count()
        + cycles_mgr.count()
        + cycles_peer.count()
        + cycles_cal.count()
    )
    return f"Advanced {total} review cycle(s)."


@shared_task(name="apps.performance.tasks.check_pip_milestones")
def check_pip_milestones():
    """
    Daily at 9am: notify employees and managers about due/overdue PIP milestones.
    """
    from apps.notifications.models import Notification
    from .models import PIPMilestone

    today = timezone.now().date()
    notifications = []

    # Due today or tomorrow
    due_soon = PIPMilestone.objects.filter(
        status__in=("pending", "in_progress"),
        due_date__lte=today,
        due_date__gte=today,
    ).select_related("pip__employee", "pip__manager")

    for milestone in due_soon:
        # Notify employee
        notifications.append(
            Notification(
                recipient=milestone.pip.employee,
                type="pip_milestone_due",
                priority="high",
                title=f"PIP Milestone Due: {milestone.title}",
                message=(
                    f"Your PIP milestone '{milestone.title}' is due today. "
                    "Please update your manager on progress."
                ),
                action_url=f"/performance/pips/{milestone.pip_id}",
                related_object_type="performance.PIPMilestone",
                related_object_id=milestone.id,
            )
        )

    # Overdue: notify manager
    overdue = PIPMilestone.objects.filter(
        status__in=("pending", "in_progress"),
        due_date__lt=today,
    ).select_related("pip__employee", "pip__manager")

    for milestone in overdue:
        if milestone.pip.manager:
            notifications.append(
                Notification(
                    recipient=milestone.pip.manager,
                    type="pip_milestone_overdue",
                    priority="urgent",
                    title=f"PIP Milestone Overdue: {milestone.title}",
                    message=(
                        f"{milestone.pip.employee.get_full_name()}'s PIP milestone "
                        f"'{milestone.title}' is overdue (was due {milestone.due_date})."
                    ),
                    action_url=f"/performance/pips/{milestone.pip_id}",
                    related_object_type="performance.PIPMilestone",
                    related_object_id=milestone.id,
                )
            )

    if notifications:
        Notification.objects.bulk_create(notifications, ignore_conflicts=True)

    return f"Sent {len(notifications)} PIP milestone notification(s)."
