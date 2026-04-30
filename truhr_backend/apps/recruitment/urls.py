from django.urls import path

from . import views

app_name = "recruitment"

urlpatterns = [
    # Pipeline Stages
    path(
        "stages/",
        views.PipelineStageListCreateView.as_view(),
        name="stage-list",
    ),
    path(
        "stages/<uuid:pk>/",
        views.PipelineStageDetailView.as_view(),
        name="stage-detail",
    ),
    # Jobs
    path(
        "jobs/",
        views.JobListCreateView.as_view(),
        name="job-list",
    ),
    path(
        "jobs/<uuid:pk>/",
        views.JobDetailView.as_view(),
        name="job-detail",
    ),
    path(
        "jobs/<uuid:pk>/publish/",
        views.JobPublishView.as_view(),
        name="job-publish",
    ),
    path(
        "jobs/<uuid:pk>/close/",
        views.JobCloseView.as_view(),
        name="job-close",
    ),
    # Applications
    path(
        "applications/",
        views.ApplicationListCreateView.as_view(),
        name="application-list",
    ),
    path(
        "applications/<uuid:pk>/",
        views.ApplicationDetailView.as_view(),
        name="application-detail",
    ),
    path(
        "applications/<uuid:pk>/move-stage/",
        views.ApplicationMoveStageView.as_view(),
        name="application-move",
    ),
    path(
        "applications/<uuid:pk>/reject/",
        views.ApplicationRejectView.as_view(),
        name="application-reject",
    ),
    path(
        "applications/<uuid:pk>/timeline/",
        views.ApplicationTimelineView.as_view(),
        name="application-timeline",
    ),
    # Interviews
    path(
        "interviews/",
        views.InterviewListCreateView.as_view(),
        name="interview-list",
    ),
    path(
        "interviews/<uuid:pk>/",
        views.InterviewDetailView.as_view(),
        name="interview-detail",
    ),
    path(
        "interviews/mine/",
        views.MyInterviewsView.as_view(),
        name="my-interviews",
    ),
    # Scorecards
    path(
        "scorecards/",
        views.ScorecardListCreateView.as_view(),
        name="scorecard-list",
    ),
    path(
        "scorecards/<uuid:pk>/",
        views.ScorecardDetailView.as_view(),
        name="scorecard-detail",
    ),
    # Offer Letters
    path(
        "offers/",
        views.OfferLetterListCreateView.as_view(),
        name="offer-list",
    ),
    path(
        "offers/<uuid:pk>/",
        views.OfferLetterDetailView.as_view(),
        name="offer-detail",
    ),
    path(
        "offers/<uuid:pk>/approve/",
        views.OfferLetterApproveView.as_view(),
        name="offer-approve",
    ),
    path(
        "offers/<uuid:pk>/send/",
        views.OfferLetterSendView.as_view(),
        name="offer-send",
    ),
    path(
        "offers/<uuid:pk>/respond/",
        views.OfferLetterRespondView.as_view(),
        name="offer-respond",
    ),
    path(
        "offers/<uuid:pk>/download/",
        views.OfferLetterDownloadView.as_view(),
        name="offer-download",
    ),
    # Career Page (Admin)
    path(
        "career-page/",
        views.CareerPageSettingsView.as_view(),
        name="career-settings",
    ),
    # Analytics
    path(
        "analytics/",
        views.RecruitmentAnalyticsView.as_view(),
        name="analytics",
    ),
    # Public Career Page (no auth)
    path(
        "careers/<slug:org_slug>/",
        views.PublicCareerPageView.as_view(),
        name="public-career-page",
    ),
    path(
        "careers/<slug:org_slug>/<slug:job_slug>/",
        views.PublicJobDetailView.as_view(),
        name="public-job-detail",
    ),
    path(
        "careers/<slug:org_slug>/<slug:job_slug>/apply/",
        views.PublicApplicationSubmitView.as_view(),
        name="public-apply",
    ),
]
