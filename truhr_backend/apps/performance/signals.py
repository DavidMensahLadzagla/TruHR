"""
Signals for Performance Management app.
"""
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import ContinuousFeedback, GoalUpdate


@receiver(post_save, sender=GoalUpdate)
def on_goal_update_saved(sender, instance, created, **kwargs):
    """After a GoalUpdate is saved, recalculate goal progress if it targets a KeyResult."""
    if not created:
        return
    if instance.key_result:
        # Update the KeyResult's current_value
        kr = instance.key_result
        if instance.new_value is not None:
            kr.current_value = instance.new_value
            kr.save(update_fields=["current_value", "updated_at"])
        # Recalculate the parent goal's progress
        instance.goal.recalculate_progress()
    elif instance.new_status:
        # Update goal status
        goal = instance.goal
        goal.status = instance.new_status
        goal.save(update_fields=["status", "updated_at"])


@receiver(post_save, sender=ContinuousFeedback)
def on_kudos_received(sender, instance, created, **kwargs):
    """Send notification when a public kudos is given."""
    if not created:
        return
    if instance.feedback_type != "recognition" or not instance.is_public:
        return

    from apps.notifications.models import Notification

    Notification.objects.create(
        recipient=instance.receiver,
        type="kudos_received",
        priority="normal",
        title=f"{instance.giver.get_full_name()} gave you a kudos!",
        message=instance.message[:500],
        action_url="/performance/feedback/kudos",
        related_object_type="performance.ContinuousFeedback",
        related_object_id=instance.id,
    )
