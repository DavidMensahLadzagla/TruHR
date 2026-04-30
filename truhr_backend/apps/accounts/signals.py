"""Signals for the accounts app."""

import logging

from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import User

logger = logging.getLogger(__name__)


@receiver(post_save, sender=User)
def create_employee_profile_on_user_creation(sender, instance, created, **kwargs):
    """Auto-create an EmployeeProfile when a new User is created."""
    if not created:
        return

    from apps.employees.models import EmployeeProfile

    profile, was_created = EmployeeProfile.objects.get_or_create(
        user=instance,
        organization=instance.organization,
    )

    if was_created:
        logger.info(
            "Auto-created EmployeeProfile for user %s (org=%s)",
            instance.email,
            instance.organization,
        )
