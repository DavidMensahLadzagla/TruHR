"""
Signals for Learning & Development app.
"""
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import CourseEnrollment, EmployeeCertification, ModuleCompletion


@receiver(post_save, sender=ModuleCompletion)
def on_module_completed(sender, instance, created, **kwargs):
    """Recalculate enrollment progress when a module is completed."""
    if created:
        instance.enrollment.recalculate_progress()


@receiver(post_save, sender=CourseEnrollment)
def on_enrollment_completed(sender, instance, **kwargs):
    """Send notification when a course is completed."""
    if instance.status == "completed":
        from apps.notifications.models import Notification
        Notification.objects.get_or_create(
            recipient=instance.employee,
            type="course_completed",
            related_object_type="learning.CourseEnrollment",
            related_object_id=instance.id,
            defaults={
                "priority": "normal",
                "title": f"Course Completed: {instance.course.title}",
                "message": (
                    f"Congratulations! You have successfully completed "
                    f"'{instance.course.title}'."
                ),
                "action_url": f"/learning/courses/{instance.course_id}",
            },
        )


@receiver(post_save, sender=CourseEnrollment)
def on_enrollment_confirmed(sender, instance, created, **kwargs):
    """Send notification when an employee is enrolled in a course."""
    if created and instance.status == "enrolled":
        from apps.notifications.models import Notification
        Notification.objects.create(
            recipient=instance.employee,
            type="course_enrollment_confirmed",
            priority="normal",
            title=f"Enrolled: {instance.course.title}",
            message=(
                f"You have been enrolled in '{instance.course.title}'. "
                + (f"Due date: {instance.due_date}." if instance.due_date else "")
            ),
            action_url=f"/learning/courses/{instance.course_id}",
            related_object_type="learning.CourseEnrollment",
            related_object_id=instance.id,
        )


@receiver(post_save, sender=EmployeeCertification)
def on_certification_status_changed(sender, instance, **kwargs):
    """Send notification when a certification is expiring or expired."""
    from apps.notifications.models import Notification

    if instance.status == "expiring_soon" and not instance.expiry_notified_at:
        from django.utils import timezone
        Notification.objects.get_or_create(
            recipient=instance.employee,
            type="certification_expiring",
            related_object_type="learning.EmployeeCertification",
            related_object_id=instance.id,
            defaults={
                "priority": "high",
                "title": f"Certification Expiring Soon: {instance.certification.name}",
                "message": (
                    f"Your '{instance.certification.name}' certification expires on "
                    f"{instance.expiry_date}. Please renew it."
                ),
                "action_url": f"/learning/certifications/{instance.id}",
            },
        )
        instance.expiry_notified_at = timezone.now()
        instance.save(update_fields=["expiry_notified_at"])
