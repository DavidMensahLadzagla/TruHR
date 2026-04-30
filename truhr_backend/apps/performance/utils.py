"""
Business logic for Performance Management.
"""
from __future__ import annotations

from django.utils import timezone


def calculate_weighted_competency_score(review_section) -> float | None:
    """
    Computes a weighted average score from all CompetencyRatings in a section.
    Weight per competency is defined on the Competency.weight field.
    Returns a float between 1.0 and 5.0, or None if no ratings exist.
    """
    ratings = list(
        review_section.competency_ratings.select_related("competency").all()
    )
    if not ratings:
        return None
    total_weight = sum(float(r.competency.weight) for r in ratings)
    if total_weight == 0:
        return None
    weighted_sum = sum(float(r.rating) * float(r.competency.weight) for r in ratings)
    return weighted_sum / total_weight


def aggregate_review_scores(review) -> dict:
    """
    Aggregates all sections into composite scores and writes results back to
    PerformanceReview rating fields.
    """
    from .models import ReviewSection

    sections = review.sections.prefetch_related("competency_ratings__competency").all()

    self_score = None
    manager_score = None
    peer_scores = []

    for section in sections:
        score = calculate_weighted_competency_score(section)
        if score is None:
            continue
        if section.section_type == "self":
            self_score = score
        elif section.section_type == "manager":
            manager_score = score
        elif section.section_type in ("peer", "skip_level"):
            peer_scores.append(score)

    peer_score = (sum(peer_scores) / len(peer_scores)) if peer_scores else None

    # Goal achievement score
    goal_score = None
    if review.cycle.include_goals:
        goals = review.employee.goals.filter(
            cycle=review.cycle, status__in=("active", "on_track", "at_risk", "behind", "completed")
        )
        if goals.exists():
            goal_score = float(goals.aggregate(
                avg=__import__("django.db.models", fromlist=["Avg"]).Avg("progress")
            )["avg"] or 0) / 20  # Convert 0-100% to 0-5 scale

    # Composite: manager 60%, peer 20%, goal 20% (when all present)
    components = []
    weights = []
    if manager_score is not None:
        components.append(manager_score * 0.6)
        weights.append(0.6)
    if peer_score is not None:
        components.append(peer_score * 0.2)
        weights.append(0.2)
    if goal_score is not None:
        components.append(goal_score * 0.2)
        weights.append(0.2)

    composite_score = None
    if components:
        total_weight = sum(weights)
        composite_score = sum(components) / total_weight

    result = {
        "self_competency_score": self_score,
        "manager_competency_score": manager_score,
        "peer_competency_score": peer_score,
        "goal_achievement_score": goal_score,
        "composite_score": composite_score,
    }

    # Write suggested ratings back
    if self_score is not None:
        review.self_overall_rating = suggest_overall_rating(self_score)
    if manager_score is not None:
        review.manager_overall_rating = suggest_overall_rating(manager_score)
    review.save(update_fields=["self_overall_rating", "manager_overall_rating", "updated_at"])

    return result


def suggest_overall_rating(composite_score: float) -> int:
    """Maps a composite score (1.0–5.0) to OVERALL_RATING_CHOICES int (1–5)."""
    if composite_score < 2.0:
        return 1
    elif composite_score < 3.0:
        return 2
    elif composite_score < 3.8:
        return 3
    elif composite_score <= 4.5:
        return 4
    else:
        return 5


def advance_cycle_phase(cycle) -> None:
    """
    Moves a ReviewCycle to its next logical phase and triggers notifications.
    Called by Celery tasks.
    """
    from apps.notifications.models import Notification

    TRANSITIONS = {
        "draft": "self_review",
        "self_review": "manager_review",
        "manager_review": "peer_review",  # if enabled, else calibration/results_shared
        "peer_review": "calibration",     # if enabled, else results_shared
        "calibration": "results_shared",
        "results_shared": "completed",
    }

    current = cycle.status
    if current not in TRANSITIONS:
        return

    next_status = TRANSITIONS[current]

    # Skip peer_review phase if not enabled
    if next_status == "peer_review" and not cycle.include_peer_review:
        if cycle.calibration_deadline:
            next_status = "calibration"
        else:
            next_status = "results_shared"

    # Skip calibration phase if no deadline set
    if next_status == "calibration" and not cycle.calibration_deadline:
        next_status = "results_shared"

    cycle.status = next_status
    cycle.save(update_fields=["status", "updated_at"])

    # Notify participants of phase change
    if next_status == "self_review":
        participants = cycle.participants.select_related("employee").filter(is_active=True)
        notifications = []
        for p in participants:
            notifications.append(
                Notification(
                    recipient=p.employee,
                    type="review_cycle_started",
                    priority="normal",
                    title=f"Performance Review Cycle Started: {cycle.name}",
                    message=(
                        f"Your self-review for '{cycle.name}' is now open. "
                        f"Deadline: {cycle.self_review_deadline.strftime('%d %b %Y')}."
                    ),
                    action_url=f"/performance/reviews/{cycle.id}/self",
                    related_object_type="performance.ReviewCycle",
                    related_object_id=cycle.id,
                )
            )
        Notification.objects.bulk_create(notifications)

    elif next_status == "results_shared":
        reviews = cycle.reviews.select_related("employee").all()
        notifications = [
            Notification(
                recipient=r.employee,
                type="review_completed",
                priority="normal",
                title="Your Performance Review Results Are Available",
                message=f"Results for '{cycle.name}' have been shared. Log in to view your feedback.",
                action_url=f"/performance/reviews/{r.id}",
                related_object_type="performance.PerformanceReview",
                related_object_id=r.id,
            )
            for r in reviews
        ]
        Notification.objects.bulk_create(notifications)


def get_review_progress_summary(cycle, organization) -> dict:
    """Returns aggregate statistics for a cycle (HR dashboard)."""
    from .models import PerformanceReview

    reviews = PerformanceReview.objects.filter(cycle=cycle, organization=organization)
    total = reviews.count()

    self_submitted = reviews.filter(
        status__in=("self_submitted", "manager_in_progress", "manager_submitted",
                    "peer_pending", "calibrated", "results_shared", "acknowledged")
    ).count()

    manager_submitted = reviews.filter(
        status__in=("manager_submitted", "peer_pending", "calibrated",
                    "results_shared", "acknowledged")
    ).count()

    rating_dist = {}
    for i in range(1, 6):
        rating_dist[i] = reviews.filter(
            calibrated_rating=i
        ).count() or reviews.filter(manager_overall_rating=i).count()

    return {
        "total_participants": total,
        "self_reviews_submitted": self_submitted,
        "self_reviews_pending": total - self_submitted,
        "manager_reviews_submitted": manager_submitted,
        "manager_reviews_pending": total - manager_submitted,
        "rating_distribution": rating_dist,
    }


def compute_pip_risk_score(employee_user) -> float:
    """
    Returns a risk score 0.0–1.0. Stub — fully implemented in Phase 4 analytics.
    """
    score = 0.0
    # Last review rating factor
    last_review = employee_user.performance_reviews.order_by("-created_at").first()
    if last_review and last_review.final_rating:
        score += (5 - last_review.final_rating) / 5 * 0.5

    # Active PIP factor
    active_pips = employee_user.pips.filter(status="active").count()
    if active_pips > 0:
        score += min(active_pips * 0.25, 0.5)

    return min(score, 1.0)
