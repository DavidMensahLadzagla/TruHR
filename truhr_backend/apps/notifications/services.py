"""Service functions for creating notifications."""

import logging

from .models import Notification

logger = logging.getLogger(__name__)


def create_notification(
    recipient,
    type,
    title,
    message,
    action_url="",
    priority="normal",
    related_object_type="",
    related_object_id=None,
):
    """Create an in-app notification and optionally send email."""
    notification = Notification.objects.create(
        recipient=recipient,
        type=type,
        priority=priority,
        title=title,
        message=message,
        action_url=action_url,
        related_object_type=related_object_type,
        related_object_id=related_object_id,
    )
    logger.info("Created notification: %s for user %s", title, recipient.email)
    return notification


def notify_leave_request_submitted(leave_request):
    """Notify approvers about a new leave request."""
    for approval in leave_request.approvals.filter(status="pending"):
        create_notification(
            recipient=approval.approver,
            type="leave_request",
            title="New Leave Request",
            message=f"{leave_request.employee.user.full_name} has submitted a "
            f"{leave_request.leave_type.name} request for "
            f"{leave_request.start_date} to {leave_request.end_date}.",
            action_url=f"/leave/requests/{leave_request.id}",
            related_object_type="leave_request",
            related_object_id=leave_request.id,
        )


def notify_leave_request_approved(leave_request):
    """Notify the employee that their leave request was approved."""
    create_notification(
        recipient=leave_request.employee.user,
        type="leave_approved",
        title="Leave Request Approved",
        message=f"Your {leave_request.leave_type.name} request for "
        f"{leave_request.start_date} to {leave_request.end_date} has been approved.",
        action_url=f"/leave/requests/{leave_request.id}",
        related_object_type="leave_request",
        related_object_id=leave_request.id,
    )


def notify_leave_request_rejected(leave_request):
    """Notify the employee that their leave request was rejected."""
    create_notification(
        recipient=leave_request.employee.user,
        type="leave_rejected",
        title="Leave Request Rejected",
        message=f"Your {leave_request.leave_type.name} request for "
        f"{leave_request.start_date} to {leave_request.end_date} has been rejected."
        f"{' Reason: ' + leave_request.rejection_reason if leave_request.rejection_reason else ''}",
        action_url=f"/leave/requests/{leave_request.id}",
        priority="high",
        related_object_type="leave_request",
        related_object_id=leave_request.id,
    )
