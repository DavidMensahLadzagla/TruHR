from django.urls import path

from . import views

app_name = "performance"

urlpatterns = [
    # Competency Frameworks
    path("frameworks/", views.CompetencyFrameworkListCreateView.as_view(), name="framework-list"),
    path("frameworks/<uuid:pk>/", views.CompetencyFrameworkDetailView.as_view(), name="framework-detail"),
    path("frameworks/<uuid:framework_pk>/competencies/", views.CompetencyListCreateView.as_view(), name="framework-competency-list"),

    # Competencies (standalone)
    path("competencies/", views.CompetencyListCreateView.as_view(), name="competency-list"),
    path("competencies/<uuid:pk>/", views.CompetencyDetailView.as_view(), name="competency-detail"),

    # Review Cycles
    path("cycles/", views.ReviewCycleListCreateView.as_view(), name="cycle-list"),
    path("cycles/<uuid:pk>/", views.ReviewCycleDetailView.as_view(), name="cycle-detail"),
    path("cycles/<uuid:pk>/advance/", views.ReviewCycleAdvancePhaseView.as_view(), name="cycle-advance"),
    path("cycles/<uuid:pk>/progress/", views.ReviewCycleProgressView.as_view(), name="cycle-progress"),
    path("cycles/<uuid:cycle_pk>/participants/", views.ReviewParticipantListCreateView.as_view(), name="cycle-participant-list"),

    # Review Participants
    path("participants/<uuid:pk>/", views.ReviewParticipantDetailView.as_view(), name="participant-detail"),

    # Performance Reviews
    path("reviews/", views.PerformanceReviewListView.as_view(), name="review-list"),
    path("reviews/mine/", views.MyPerformanceReviewView.as_view(), name="review-mine"),
    path("reviews/<uuid:pk>/", views.PerformanceReviewDetailView.as_view(), name="review-detail"),
    path("reviews/<uuid:pk>/acknowledge/", views.ReviewAcknowledgeView.as_view(), name="review-acknowledge"),
    path("reviews/<uuid:pk>/calculate-scores/", views.ReviewCalculateScoresView.as_view(), name="review-calculate-scores"),

    # Review Sections
    path("reviews/<uuid:review_pk>/sections/", views.ReviewSectionListCreateView.as_view(), name="review-section-list"),
    path("sections/<uuid:pk>/", views.ReviewSectionDetailView.as_view(), name="section-detail"),
    path("sections/<uuid:pk>/submit/", views.ReviewSectionSubmitView.as_view(), name="section-submit"),

    # Competency Ratings
    path("sections/<uuid:section_pk>/ratings/", views.CompetencyRatingListCreateView.as_view(), name="section-rating-list"),
    path("ratings/<uuid:pk>/", views.CompetencyRatingDetailView.as_view(), name="rating-detail"),

    # Goals
    path("goals/", views.GoalListCreateView.as_view(), name="goal-list"),
    path("goals/<uuid:pk>/", views.GoalDetailView.as_view(), name="goal-detail"),
    path("goals/<uuid:goal_pk>/key-results/", views.KeyResultListCreateView.as_view(), name="goal-keyresult-list"),
    path("goals/<uuid:goal_pk>/updates/", views.GoalUpdateListCreateView.as_view(), name="goal-update-list"),

    # Key Results (standalone)
    path("key-results/<uuid:pk>/", views.KeyResultDetailView.as_view(), name="keyresult-detail"),

    # Continuous Feedback
    path("feedback/", views.ContinuousFeedbackListCreateView.as_view(), name="feedback-list"),
    path("feedback/kudos/", views.KudosFeedView.as_view(), name="kudos-feed"),

    # PIPs
    path("pips/", views.PIPListCreateView.as_view(), name="pip-list"),
    path("pips/<uuid:pk>/", views.PIPDetailView.as_view(), name="pip-detail"),
    path("pips/<uuid:pk>/close/", views.PIPCloseView.as_view(), name="pip-close"),
    path("pips/<uuid:pip_pk>/milestones/", views.PIPMilestoneListCreateView.as_view(), name="pip-milestone-list"),
    path("milestones/<uuid:pk>/", views.PIPMilestoneDetailView.as_view(), name="milestone-detail"),

    # Calibration Sessions
    path("calibration/", views.CalibrationSessionListCreateView.as_view(), name="calibration-list"),
    path("calibration/<uuid:pk>/", views.CalibrationSessionDetailView.as_view(), name="calibration-detail"),
]
