"""Signals for the leave app — auto-notify on leave request status changes."""

import logging

from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import LeaveRequest

logger = logging.getLogger(__name__)


@receiver(post_save, sender=LeaveRequest)
def notify_on_leave_request_status_change(sender, instance, created, **kwargs):
    """
    Send notifications when a leave request is created or its status changes.
    - Created (pending) → notify approvers
    - Approved → notify employee
    - Rejected → notify employee
    - Cancelled → notify approvers
    """
    from apps.notifications.services import (
        create_notification,
        notify_leave_request_approved,
        notify_leave_request_rejected,
        notify_leave_request_submitted,
    )
    from apps.leave.tasks import send_leave_notification_email

    if created and instance.status == "pending":
        notify_leave_request_submitted(instance)
        logger.info("Notified approvers for new leave request %s", instance.id)
        return

    if not created:
        if instance.status == "approved":
            notify_leave_request_approved(instance)
            # Queue email notification
            notification = instance.employee.user.notifications.filter(
                related_object_id=instance.id,
                type="leave_approved",
            ).first()
            if notification:
                send_leave_notification_email.delay(str(notification.id))
            logger.info("Notified employee of approved leave request %s", instance.id)

        elif instance.status == "rejected":
            notify_leave_request_rejected(instance)
            notification = instance.employee.user.notifications.filter(
                related_object_id=instance.id,
                type="leave_rejected",
            ).first()
            if notification:
                send_leave_notification_email.delay(str(notification.id))
            logger.info("Notified employee of rejected leave request %s", instance.id)

        elif instance.status == "cancelled":
            # Notify the approvers that the request was cancelled
            for approval in instance.approvals.all():
                create_notification(
                    recipient=approval.approver,
                    type="leave_cancelled",
                    title="Leave Request Cancelled",
                    message=(
                        f"{instance.employee.user.full_name} has cancelled their "
                        f"{instance.leave_type.name} request for "
                        f"{instance.start_date} to {instance.end_date}."
                    ),
                    action_url=f"/leave/requests/{instance.id}",
                    related_object_type="leave_request",
                    related_object_id=instance.id,
                )
            logger.info("Notified approvers of cancelled leave request %s", instance.id)
