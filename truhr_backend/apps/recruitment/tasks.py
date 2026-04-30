import logging
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

logger = logging.getLogger(__name__)


@shared_task(name="apps.recruitment.tasks.send_interview_reminders")
def send_interview_reminders():
    """
    Send reminder notifications to interviewers for interviews
    scheduled within the next 24 hours.
    """
    from apps.notifications.models import Notification
    from apps.recruitment.models import Interview

    now = timezone.now()
    reminder_window = now + timedelta(hours=24)

    upcoming = Interview.objects.filter(
        status__in=["scheduled", "confirmed"],
        scheduled_at__gte=now,
        scheduled_at__lte=reminder_window,
    ).select_related("application__job").prefetch_related("interviewers")

    created = 0
    for interview in upcoming:
        candidate = interview.application.candidate_full_name
        job_title = interview.application.job.title

        for interviewer in interview.interviewers.all():
            _, was_created = Notification.objects.get_or_create(
                recipient=interviewer,
                type="interview_reminder",
                related_object_id=interview.pk,
                defaults={
                    "title": f"Interview tomorrow: {candidate}",
                    "message": (
                        f"You have an interview with {candidate} for {job_title} "
                        f"at {interview.scheduled_at.strftime('%I:%M %p')}."
                    ),
                    "priority": "high",
                    "action_url": f"/recruitment/interviews/{interview.pk}",
                    "related_object_type": "recruitment.Interview",
                },
            )
            if was_created:
                created += 1

    logger.info("Sent %d interview reminder notifications", created)
    return created


@shared_task(name="apps.recruitment.tasks.expire_offer_letters")
def expire_offer_letters():
    """
    Automatically expire offer letters that have passed their expiry date
    and haven't been responded to.
    """
    from apps.notifications.models import Notification
    from apps.recruitment.models import OfferLetter

    now = timezone.now()
    expired = OfferLetter.objects.filter(
        status="sent",
        expires_at__lt=now,
    ).select_related("application__job")

    count = 0
    for offer in expired:
        offer.status = "expired"
        offer.save(update_fields=["status", "updated_at"])

        # Notify the recruiter / HR
        if offer.application.job.recruiter:
            Notification.objects.create(
                recipient=offer.application.job.recruiter,
                type="offer_expired",
                title=f"Offer expired: {offer.application.candidate_full_name}",
                message=(
                    f"The offer for {offer.position_title} sent to "
                    f"{offer.application.candidate_full_name} has expired."
                ),
                priority="normal",
                action_url=f"/recruitment/offers/{offer.pk}",
                related_object_type="recruitment.OfferLetter",
                related_object_id=offer.pk,
            )
        count += 1

    logger.info("Expired %d offer letters", count)
    return count


@shared_task(name="apps.recruitment.tasks.close_filled_jobs")
def close_filled_jobs():
    """
    Automatically close jobs where all openings have been filled.
    """
    from django.db.models import F

    from apps.recruitment.models import Job

    filled_jobs = Job.objects.filter(
        status="open",
        filled__gte=F("openings"),
    )

    count = filled_jobs.update(status="closed", updated_at=timezone.now())
    logger.info("Auto-closed %d fully-filled jobs", count)
    return count
