from datetime import date, timedelta

from django.db.models import Avg, Count, F, Q
from django.utils import timezone
from django.utils.text import slugify
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.mixins import TenantQuerySetMixin
from core.permissions import IsHRAdmin, IsManager

from .models import (
    Application,
    CareerPageSettings,
    Interview,
    Job,
    OfferLetter,
    PipelineStage,
    Scorecard,
    StageTransition,
)
from .serializers import (
    ApplicationListSerializer,
    ApplicationSerializer,
    CareerPageJobSerializer,
    CareerPageSettingsSerializer,
    InterviewSerializer,
    JobListSerializer,
    JobSerializer,
    MoveApplicationSerializer,
    OfferLetterSerializer,
    PipelineStageSerializer,
    PublicApplicationSerializer,
    RecruitmentAnalyticsSerializer,
    ScorecardSerializer,
    StageTransitionSerializer,
)


# =====================================================================
# Pipeline Stages
# =====================================================================


class PipelineStageListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = PipelineStage.objects.all()
    serializer_class = PipelineStageSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]


class PipelineStageDetailView(
    TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView
):
    queryset = PipelineStage.objects.all()
    serializer_class = PipelineStageSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])


# =====================================================================
# Jobs
# =====================================================================


class JobListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = Job.objects.select_related(
        "department", "location", "hiring_manager", "recruiter"
    ).all()
    filterset_fields = ["status", "department", "location", "employment_type", "visibility"]
    search_fields = ["title", "description"]
    ordering_fields = ["created_at", "published_at", "title"]

    def get_serializer_class(self):
        if self.request.method == "GET":
            return JobListSerializer
        return JobSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated(), IsManager()]

    def perform_create(self, serializer):
        title = serializer.validated_data.get("title", "")
        slug = slugify(title)
        # Ensure unique slug within org
        org = self.request.user.organization
        base_slug = slug
        counter = 1
        while Job.objects.filter(organization=org, slug=slug).exists():
            slug = f"{base_slug}-{counter}"
            counter += 1
        serializer.save(organization=org, slug=slug)


class JobDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = Job.objects.select_related(
        "department", "location", "hiring_manager", "recruiter"
    ).all()
    serializer_class = JobSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def perform_destroy(self, instance):
        instance.status = "cancelled"
        instance.save(update_fields=["status", "updated_at"])


class JobPublishView(APIView):
    """Publish a job posting (draft -> open)."""

    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def post(self, request, pk):
        try:
            job = Job.objects.get(
                pk=pk, organization=request.user.organization
            )
        except Job.DoesNotExist:
            return Response(
                {"error": True, "detail": "Job not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if job.status != "draft":
            return Response(
                {"error": True, "detail": "Only draft jobs can be published."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        job.status = "open"
        job.published_at = timezone.now()
        job.save(update_fields=["status", "published_at", "updated_at"])
        return Response(JobSerializer(job).data)


class JobCloseView(APIView):
    """Close a job posting."""

    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def post(self, request, pk):
        try:
            job = Job.objects.get(
                pk=pk, organization=request.user.organization
            )
        except Job.DoesNotExist:
            return Response(
                {"error": True, "detail": "Job not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        job.status = "closed"
        job.save(update_fields=["status", "updated_at"])
        return Response(JobSerializer(job).data)


# =====================================================================
# Applications
# =====================================================================


class ApplicationListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = Application.objects.select_related(
        "job", "stage", "referrer"
    ).all()
    filterset_fields = ["job", "stage", "source", "is_active"]
    search_fields = [
        "candidate_first_name",
        "candidate_last_name",
        "candidate_email",
    ]
    ordering_fields = ["created_at", "ai_match_score"]

    def get_serializer_class(self):
        if self.request.method == "GET":
            return ApplicationListSerializer
        return ApplicationSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated(), IsManager()]

    def perform_create(self, serializer):
        org = self.request.user.organization
        # Default to the default pipeline stage
        if not serializer.validated_data.get("stage"):
            default_stage = PipelineStage.objects.filter(
                organization=org, is_default=True
            ).first()
            if default_stage:
                serializer.save(organization=org, stage=default_stage)
                return
        serializer.save(organization=org)


class ApplicationDetailView(TenantQuerySetMixin, generics.RetrieveUpdateAPIView):
    queryset = Application.objects.select_related(
        "job", "stage", "referrer"
    ).prefetch_related("interviews", "scorecards", "transitions").all()
    serializer_class = ApplicationSerializer
    permission_classes = [permissions.IsAuthenticated, IsManager]


class ApplicationMoveStageView(APIView):
    """Move an application to a different pipeline stage (Kanban drag-and-drop)."""

    permission_classes = [permissions.IsAuthenticated, IsManager]

    def post(self, request, pk):
        serializer = MoveApplicationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            application = Application.objects.get(
                pk=pk, organization=request.user.organization
            )
        except Application.DoesNotExist:
            return Response(
                {"error": True, "detail": "Application not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            new_stage = PipelineStage.objects.get(
                pk=serializer.validated_data["stage_id"],
                organization=request.user.organization,
            )
        except PipelineStage.DoesNotExist:
            return Response(
                {"error": True, "detail": "Pipeline stage not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        old_stage = application.stage

        # Record transition
        StageTransition.objects.create(
            organization=request.user.organization,
            application=application,
            from_stage=old_stage,
            to_stage=new_stage,
            moved_by=request.user,
            notes=serializer.validated_data.get("notes", ""),
        )

        application.stage = new_stage

        # Handle terminal stages
        if new_stage.is_rejection:
            application.rejected_at = timezone.now()
            application.is_active = False
        elif new_stage.is_terminal and not new_stage.is_rejection:
            application.hired_at = timezone.now()
            application.is_active = False
            # Increment filled count on job
            job = application.job
            job.filled = F("filled") + 1
            job.save(update_fields=["filled", "updated_at"])

        application.save()
        return Response(ApplicationSerializer(application).data)


class ApplicationRejectView(APIView):
    """Reject an application with a reason."""

    permission_classes = [permissions.IsAuthenticated, IsManager]

    def post(self, request, pk):
        try:
            application = Application.objects.get(
                pk=pk, organization=request.user.organization
            )
        except Application.DoesNotExist:
            return Response(
                {"error": True, "detail": "Application not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        rejection_stage = PipelineStage.objects.filter(
            organization=request.user.organization, is_rejection=True
        ).first()

        if rejection_stage:
            StageTransition.objects.create(
                organization=request.user.organization,
                application=application,
                from_stage=application.stage,
                to_stage=rejection_stage,
                moved_by=request.user,
                notes=request.data.get("rejection_reason", ""),
            )
            application.stage = rejection_stage

        application.rejected_at = timezone.now()
        application.rejection_reason = request.data.get("rejection_reason", "")
        application.is_active = False
        application.save()

        return Response(ApplicationSerializer(application).data)


class ApplicationTimelineView(generics.ListAPIView):
    """Get the transition history for an application."""

    serializer_class = StageTransitionSerializer
    permission_classes = [permissions.IsAuthenticated, IsManager]

    def get_queryset(self):
        return StageTransition.objects.filter(
            application_id=self.kwargs["pk"],
            organization=self.request.user.organization,
        ).select_related("from_stage", "to_stage", "moved_by")


# =====================================================================
# Interviews
# =====================================================================


class InterviewListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = Interview.objects.select_related(
        "application__job", "organizer"
    ).prefetch_related("interviewers").all()
    serializer_class = InterviewSerializer
    filterset_fields = ["status", "interview_type", "application"]
    ordering_fields = ["scheduled_at"]

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated(), IsManager()]

    def perform_create(self, serializer):
        serializer.save(
            organization=self.request.user.organization,
            organizer=self.request.user,
        )


class InterviewDetailView(TenantQuerySetMixin, generics.RetrieveUpdateAPIView):
    queryset = Interview.objects.select_related(
        "application__job", "organizer"
    ).prefetch_related("interviewers", "scorecards").all()
    serializer_class = InterviewSerializer
    permission_classes = [permissions.IsAuthenticated, IsManager]


class MyInterviewsView(generics.ListAPIView):
    """List upcoming interviews for the current user (as interviewer)."""

    serializer_class = InterviewSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Interview.objects.filter(
            organization=self.request.user.organization,
            interviewers=self.request.user,
            status__in=["scheduled", "confirmed"],
            scheduled_at__gte=timezone.now(),
        ).select_related("application__job", "organizer").order_by("scheduled_at")


# =====================================================================
# Scorecards
# =====================================================================


class ScorecardListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = Scorecard.objects.select_related(
        "reviewer", "application", "interview"
    ).all()
    serializer_class = ScorecardSerializer
    filterset_fields = ["application", "interview", "recommendation"]
    permission_classes = [permissions.IsAuthenticated, IsManager]

    def perform_create(self, serializer):
        serializer.save(
            organization=self.request.user.organization,
            reviewer=self.request.user,
        )


class ScorecardDetailView(TenantQuerySetMixin, generics.RetrieveUpdateAPIView):
    queryset = Scorecard.objects.select_related(
        "reviewer", "application", "interview"
    ).all()
    serializer_class = ScorecardSerializer
    permission_classes = [permissions.IsAuthenticated, IsManager]

    def perform_update(self, serializer):
        scorecard = serializer.save()
        if scorecard.is_submitted and not scorecard.submitted_at:
            scorecard.submitted_at = timezone.now()
            scorecard.save(update_fields=["submitted_at"])


# =====================================================================
# Offer Letters
# =====================================================================


class OfferLetterListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = OfferLetter.objects.select_related(
        "application__job", "approved_by"
    ).all()
    serializer_class = OfferLetterSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]
    filterset_fields = ["status", "application"]

    def perform_create(self, serializer):
        serializer.save(organization=self.request.user.organization)


class OfferLetterDetailView(TenantQuerySetMixin, generics.RetrieveUpdateAPIView):
    queryset = OfferLetter.objects.select_related(
        "application__job", "approved_by"
    ).all()
    serializer_class = OfferLetterSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]


class OfferLetterApproveView(APIView):
    """Approve an offer letter."""

    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def post(self, request, pk):
        try:
            offer = OfferLetter.objects.get(
                pk=pk, organization=request.user.organization
            )
        except OfferLetter.DoesNotExist:
            return Response(
                {"error": True, "detail": "Offer letter not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if offer.status != "pending_approval":
            return Response(
                {"error": True, "detail": "Offer is not pending approval."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        offer.status = "approved"
        offer.approved_by = request.user
        offer.approved_at = timezone.now()
        offer.save(update_fields=["status", "approved_by", "approved_at", "updated_at"])
        return Response(OfferLetterSerializer(offer).data)


class OfferLetterSendView(APIView):
    """Mark offer as sent to candidate."""

    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def post(self, request, pk):
        try:
            offer = OfferLetter.objects.get(
                pk=pk, organization=request.user.organization
            )
        except OfferLetter.DoesNotExist:
            return Response(
                {"error": True, "detail": "Offer letter not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if offer.status != "approved":
            return Response(
                {"error": True, "detail": "Offer must be approved before sending."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        offer.status = "sent"
        offer.sent_at = timezone.now()
        # Default expiry: 7 days
        if not offer.expires_at:
            offer.expires_at = timezone.now() + timedelta(days=7)
        offer.save(update_fields=["status", "sent_at", "expires_at", "updated_at"])
        return Response(OfferLetterSerializer(offer).data)


class OfferLetterRespondView(APIView):
    """Record candidate response to offer (accepted/declined)."""

    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def post(self, request, pk):
        try:
            offer = OfferLetter.objects.get(
                pk=pk, organization=request.user.organization
            )
        except OfferLetter.DoesNotExist:
            return Response(
                {"error": True, "detail": "Offer letter not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        action = request.data.get("action")  # "accept" or "decline"
        if action not in ("accept", "decline"):
            return Response(
                {"error": True, "detail": "Action must be 'accept' or 'decline'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        offer.responded_at = timezone.now()
        if action == "accept":
            offer.status = "accepted"
        else:
            offer.status = "declined"
            offer.decline_reason = request.data.get("decline_reason", "")

        offer.save()
        return Response(OfferLetterSerializer(offer).data)


class OfferLetterDownloadView(APIView):
    """Generate and download an offer letter as PDF (HR admin only)."""

    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def get(self, request, pk):
        from django.http import HttpResponse

        from .utils import generate_offer_letter_pdf

        try:
            offer = OfferLetter.objects.select_related(
                "application__job", "approved_by", "organization"
            ).get(pk=pk, organization=request.user.organization)
        except OfferLetter.DoesNotExist:
            return Response(
                {"error": True, "detail": "Offer letter not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            pdf_bytes = generate_offer_letter_pdf(offer)
        except Exception as exc:  # pragma: no cover
            return Response(
                {"error": True, "detail": str(exc)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        candidate_slug = (
            offer.application.candidate_name.lower().replace(" ", "_")
            if offer.application
            else "candidate"
        )
        filename = f"offer_letter_{candidate_slug}.pdf"
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


# =====================================================================
# Career Page (Public Endpoints)
# =====================================================================


class CareerPageSettingsView(TenantQuerySetMixin, generics.RetrieveUpdateAPIView):
    """Manage career page settings (HR admin only)."""

    queryset = CareerPageSettings.objects.all()
    serializer_class = CareerPageSettingsSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def get_object(self):
        obj, _ = CareerPageSettings.objects.get_or_create(
            organization=self.request.user.organization,
            defaults={"organization": self.request.user.organization},
        )
        return obj


class PublicCareerPageView(APIView):
    """Public career page — no auth required."""

    permission_classes = [permissions.AllowAny]

    def get(self, request, org_slug):
        from apps.organizations.models import Organization

        try:
            org = Organization.objects.get(slug=org_slug, is_active=True)
        except Organization.DoesNotExist:
            return Response(
                {"error": True, "detail": "Organization not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        settings_obj = CareerPageSettings.objects.filter(
            organization=org, is_published=True
        ).first()

        if not settings_obj:
            return Response(
                {"error": True, "detail": "Career page is not published."},
                status=status.HTTP_404_NOT_FOUND,
            )

        jobs = Job.objects.filter(
            organization=org,
            status="open",
            visibility__in=["external", "both"],
        ).select_related("department", "location").order_by("-published_at")

        return Response({
            "organization": {
                "name": org.name,
                "logo_url": org.logo_url,
            },
            "settings": CareerPageSettingsSerializer(settings_obj).data,
            "jobs": CareerPageJobSerializer(jobs, many=True).data,
        })


class PublicJobDetailView(APIView):
    """Public job detail — no auth required."""

    permission_classes = [permissions.AllowAny]

    def get(self, request, org_slug, job_slug):
        from apps.organizations.models import Organization

        try:
            org = Organization.objects.get(slug=org_slug, is_active=True)
        except Organization.DoesNotExist:
            return Response(
                {"error": True, "detail": "Organization not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            job = Job.objects.select_related("department", "location").get(
                organization=org,
                slug=job_slug,
                status="open",
                visibility__in=["external", "both"],
            )
        except Job.DoesNotExist:
            return Response(
                {"error": True, "detail": "Job not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(CareerPageJobSerializer(job).data)


class PublicApplicationSubmitView(APIView):
    """Submit an application from the public career page — no auth."""

    permission_classes = [permissions.AllowAny]

    def post(self, request, org_slug, job_slug):
        from apps.organizations.models import Organization

        try:
            org = Organization.objects.get(slug=org_slug, is_active=True)
        except Organization.DoesNotExist:
            return Response(
                {"error": True, "detail": "Organization not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            job = Job.objects.get(
                organization=org,
                slug=job_slug,
                status="open",
                visibility__in=["external", "both"],
            )
        except Job.DoesNotExist:
            return Response(
                {"error": True, "detail": "Job not found or not accepting applications."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = PublicApplicationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Check for duplicate
        email = serializer.validated_data["candidate_email"]
        if Application.objects.filter(job=job, candidate_email=email).exists():
            return Response(
                {"error": True, "detail": "You have already applied for this position."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Get default stage
        default_stage = PipelineStage.objects.filter(
            organization=org, is_default=True
        ).first()
        if not default_stage:
            default_stage = PipelineStage.objects.filter(
                organization=org, is_active=True
            ).order_by("order").first()

        if not default_stage:
            return Response(
                {"error": True, "detail": "Recruitment pipeline not configured."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        application = Application.objects.create(
            organization=org,
            job=job,
            stage=default_stage,
            source=serializer.validated_data.get("source", "career_page"),
            **{k: v for k, v in serializer.validated_data.items() if k != "source"},
        )

        return Response(
            {"message": "Application submitted successfully.", "id": str(application.id)},
            status=status.HTTP_201_CREATED,
        )


# =====================================================================
# Recruitment Analytics
# =====================================================================


class RecruitmentAnalyticsView(APIView):
    """Recruitment analytics dashboard data."""

    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def get(self, request):
        org = request.user.organization
        now = timezone.now()
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        total_jobs = Job.objects.filter(organization=org).count()
        open_jobs = Job.objects.filter(organization=org, status="open").count()
        total_applications = Application.objects.filter(organization=org).count()
        applications_this_month = Application.objects.filter(
            organization=org, created_at__gte=month_start
        ).count()

        # Average time to hire (from application created_at to hired_at)
        avg_tth = Application.objects.filter(
            organization=org,
            hired_at__isnull=False,
        ).aggregate(
            avg_days=Avg(F("hired_at") - F("created_at"))
        )["avg_days"]
        avg_time_to_hire = avg_tth.days if avg_tth else None

        # Source breakdown
        source_breakdown = dict(
            Application.objects.filter(organization=org)
            .values_list("source")
            .annotate(count=Count("id"))
            .order_by("-count")
        )

        # Stage breakdown
        stage_breakdown = dict(
            Application.objects.filter(organization=org, is_active=True)
            .values_list("stage__name")
            .annotate(count=Count("id"))
            .order_by("-count")
        )

        # Offer stats
        offers_sent = OfferLetter.objects.filter(
            organization=org,
            status__in=["sent", "accepted", "declined", "expired"],
        ).count()
        offers_accepted = OfferLetter.objects.filter(
            organization=org, status="accepted"
        ).count()
        offer_acceptance_rate = (
            round((offers_accepted / offers_sent) * 100, 1) if offers_sent > 0 else None
        )

        data = {
            "total_jobs": total_jobs,
            "open_jobs": open_jobs,
            "total_applications": total_applications,
            "applications_this_month": applications_this_month,
            "average_time_to_hire_days": avg_time_to_hire,
            "source_breakdown": source_breakdown,
            "stage_breakdown": stage_breakdown,
            "offers_sent": offers_sent,
            "offers_accepted": offers_accepted,
            "offer_acceptance_rate": offer_acceptance_rate,
        }

        serializer = RecruitmentAnalyticsSerializer(data)
        return Response(serializer.data)
