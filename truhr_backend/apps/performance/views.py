from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.mixins import TenantQuerySetMixin
from core.permissions import IsHRAdmin, IsManager

from .models import (
    CalibrationSession,
    Competency,
    CompetencyFramework,
    CompetencyRating,
    ContinuousFeedback,
    Goal,
    GoalUpdate,
    KeyResult,
    PerformanceReview,
    PIP,
    PIPMilestone,
    ReviewCycle,
    ReviewParticipant,
    ReviewSection,
)
from .serializers import (
    CalibrationSessionSerializer,
    CompetencyFrameworkDetailSerializer,
    CompetencyFrameworkListSerializer,
    CompetencyFrameworkWriteSerializer,
    CompetencyRatingSerializer,
    CompetencySerializer,
    CompetencyWriteSerializer,
    ContinuousFeedbackListSerializer,
    ContinuousFeedbackWriteSerializer,
    GoalDetailSerializer,
    GoalListSerializer,
    GoalUpdateSerializer,
    GoalWriteSerializer,
    KeyResultSerializer,
    PerformanceReviewDetailSerializer,
    PerformanceReviewListSerializer,
    PerformanceReviewWriteSerializer,
    PIPDetailSerializer,
    PIPListSerializer,
    PIPMilestoneSerializer,
    PIPWriteSerializer,
    ReviewCycleDetailSerializer,
    ReviewCycleListSerializer,
    ReviewCycleWriteSerializer,
    ReviewParticipantSerializer,
    ReviewSectionSerializer,
    ReviewSectionWriteSerializer,
)
from .utils import advance_cycle_phase, aggregate_review_scores, get_review_progress_summary


# ---------------------------------------------------------------------------
# Competency Frameworks
# ---------------------------------------------------------------------------


class CompetencyFrameworkListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = CompetencyFramework.objects.prefetch_related("competencies").all()
    filterset_fields = ["is_active", "is_default"]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return CompetencyFrameworkWriteSerializer
        return CompetencyFrameworkListSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]


class CompetencyFrameworkDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = CompetencyFramework.objects.prefetch_related("competencies").all()

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return CompetencyFrameworkWriteSerializer
        return CompetencyFrameworkDetailSerializer

    def get_permissions(self):
        if self.request.method in ("PUT", "PATCH", "DELETE"):
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])


# ---------------------------------------------------------------------------
# Competencies
# ---------------------------------------------------------------------------


class CompetencyListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = Competency.objects.select_related("framework").all()
    filterset_fields = ["framework", "is_active"]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return CompetencyWriteSerializer
        return CompetencySerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        framework_id = self.kwargs.get("framework_pk")
        if framework_id:
            qs = qs.filter(framework_id=framework_id)
        return qs


class CompetencyDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = Competency.objects.select_related("framework").all()

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return CompetencyWriteSerializer
        return CompetencySerializer

    def get_permissions(self):
        if self.request.method in ("PUT", "PATCH", "DELETE"):
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]


# ---------------------------------------------------------------------------
# Review Cycles
# ---------------------------------------------------------------------------


class ReviewCycleListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = ReviewCycle.objects.select_related("framework").all()
    filterset_fields = ["status", "cycle_type"]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return ReviewCycleWriteSerializer
        return ReviewCycleListSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        serializer.save(
            organization=self.request.user.organization,
            created_by=self.request.user,
        )


class ReviewCycleDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = ReviewCycle.objects.select_related("framework").all()

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return ReviewCycleWriteSerializer
        return ReviewCycleDetailSerializer

    def get_permissions(self):
        if self.request.method in ("PUT", "PATCH", "DELETE"):
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]

    def perform_destroy(self, instance):
        if instance.status != "draft":
            from rest_framework.exceptions import ValidationError
            raise ValidationError("Only draft cycles can be deleted.")
        instance.delete()


class ReviewCycleAdvancePhaseView(TenantQuerySetMixin, APIView):
    """Manually advance a cycle to the next phase (HR admin only)."""
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def post(self, request, pk):
        cycle = generics.get_object_or_404(
            ReviewCycle.objects.filter(organization=request.user.organization), pk=pk
        )
        if cycle.status in ("completed", "cancelled"):
            return Response(
                {"detail": "Cannot advance a completed or cancelled cycle."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        advance_cycle_phase(cycle)
        return Response(
            ReviewCycleDetailSerializer(cycle).data,
            status=status.HTTP_200_OK,
        )


class ReviewCycleProgressView(TenantQuerySetMixin, APIView):
    """Returns aggregate progress statistics for an HR dashboard."""
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def get(self, request, pk):
        cycle = generics.get_object_or_404(
            ReviewCycle.objects.filter(organization=request.user.organization), pk=pk
        )
        summary = get_review_progress_summary(cycle, request.user.organization)
        return Response(summary)


# ---------------------------------------------------------------------------
# Review Participants
# ---------------------------------------------------------------------------


class ReviewParticipantListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = ReviewParticipant.objects.select_related("employee").all()
    serializer_class = ReviewParticipantSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def get_queryset(self):
        qs = super().get_queryset()
        cycle_id = self.kwargs.get("cycle_pk")
        if cycle_id:
            qs = qs.filter(cycle_id=cycle_id)
        return qs


class ReviewParticipantDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = ReviewParticipant.objects.all()
    serializer_class = ReviewParticipantSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]


# ---------------------------------------------------------------------------
# Performance Reviews
# ---------------------------------------------------------------------------


class PerformanceReviewListView(TenantQuerySetMixin, generics.ListAPIView):
    queryset = PerformanceReview.objects.select_related(
        "employee", "manager", "cycle"
    ).all()
    serializer_class = PerformanceReviewListSerializer
    filterset_fields = ["cycle", "status", "manager"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        # Employees only see their own reviews; managers see their team's; HR sees all
        if hasattr(user, "role"):
            if user.role not in ("hr_admin", "super_admin"):
                if user.role == "manager":
                    qs = qs.filter(
                        models_q := __import__("django.db.models", fromlist=["Q"]).Q(
                            employee=user
                        ) | __import__("django.db.models", fromlist=["Q"]).Q(
                            manager=user
                        )
                    )
                else:
                    qs = qs.filter(employee=user)
        return qs


class MyPerformanceReviewView(TenantQuerySetMixin, generics.ListAPIView):
    """Returns the current user's own reviews."""
    serializer_class = PerformanceReviewListSerializer
    filterset_fields = ["cycle", "status"]

    def get_queryset(self):
        return PerformanceReview.objects.filter(
            organization=self.request.user.organization,
            employee=self.request.user,
        ).select_related("cycle", "manager")


class PerformanceReviewDetailView(TenantQuerySetMixin, generics.RetrieveUpdateAPIView):
    queryset = PerformanceReview.objects.select_related(
        "employee", "manager", "cycle"
    ).prefetch_related("sections__competency_ratings__competency").all()

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return PerformanceReviewWriteSerializer
        return PerformanceReviewDetailSerializer

    def get_permissions(self):
        if self.request.method in ("PUT", "PATCH"):
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]


class ReviewAcknowledgeView(TenantQuerySetMixin, APIView):
    """Employee acknowledges their review results."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        review = generics.get_object_or_404(
            PerformanceReview.objects.filter(
                organization=request.user.organization,
                employee=request.user,
            ),
            pk=pk,
        )
        if review.status != "results_shared":
            return Response(
                {"detail": "Review results have not been shared yet."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        review.status = "acknowledged"
        review.acknowledged_at = timezone.now()
        review.employee_comments = request.data.get("employee_comments", "")
        review.save(update_fields=["status", "acknowledged_at", "employee_comments", "updated_at"])
        return Response(PerformanceReviewDetailSerializer(review).data)


class ReviewCalculateScoresView(TenantQuerySetMixin, APIView):
    """Trigger score aggregation for a review (HR/manager action)."""
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def post(self, request, pk):
        review = generics.get_object_or_404(
            PerformanceReview.objects.filter(organization=request.user.organization),
            pk=pk,
        )
        result = aggregate_review_scores(review)
        return Response(result)


# ---------------------------------------------------------------------------
# Review Sections
# ---------------------------------------------------------------------------


class ReviewSectionListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = ReviewSection.objects.select_related("reviewer").prefetch_related(
        "competency_ratings__competency"
    ).all()
    serializer_class = ReviewSectionSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        review_id = self.kwargs.get("review_pk")
        if review_id:
            qs = qs.filter(review_id=review_id)
        return qs

    def get_permissions(self):
        return [permissions.IsAuthenticated()]


class ReviewSectionDetailView(TenantQuerySetMixin, generics.RetrieveUpdateAPIView):
    queryset = ReviewSection.objects.prefetch_related("competency_ratings__competency").all()

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return ReviewSectionWriteSerializer
        return ReviewSectionSerializer

    def get_permissions(self):
        return [permissions.IsAuthenticated()]


class ReviewSectionSubmitView(TenantQuerySetMixin, APIView):
    """Mark a review section as submitted."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        section = generics.get_object_or_404(
            ReviewSection.objects.filter(organization=request.user.organization),
            pk=pk,
        )
        if section.reviewer != request.user:
            return Response(
                {"detail": "You can only submit your own review sections."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if section.is_submitted:
            return Response(
                {"detail": "This section has already been submitted."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        section.is_submitted = True
        section.submitted_at = timezone.now()
        section.save(update_fields=["is_submitted", "submitted_at", "updated_at"])

        # Update the parent review status
        review = section.review
        if section.section_type == "self":
            review.status = "self_submitted"
            review.save(update_fields=["status", "updated_at"])
            # Notify manager
            if review.manager:
                from apps.notifications.models import Notification
                Notification.objects.create(
                    recipient=review.manager,
                    type="review_submitted",
                    priority="normal",
                    title=f"{review.employee.get_full_name()} submitted their self-review",
                    message=f"Self-review for {review.employee.get_full_name()} in '{review.cycle.name}' is ready for your assessment.",
                    action_url=f"/performance/reviews/{review.id}/manager",
                    related_object_type="performance.PerformanceReview",
                    related_object_id=review.id,
                )
        elif section.section_type == "manager":
            review.status = "manager_submitted"
            review.save(update_fields=["status", "updated_at"])

        return Response(ReviewSectionSerializer(section).data)


# ---------------------------------------------------------------------------
# Competency Ratings
# ---------------------------------------------------------------------------


class CompetencyRatingListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = CompetencyRating.objects.select_related("competency").all()
    serializer_class = CompetencyRatingSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        section_id = self.kwargs.get("section_pk")
        if section_id:
            qs = qs.filter(section_id=section_id)
        return qs

    def get_permissions(self):
        return [permissions.IsAuthenticated()]


class CompetencyRatingDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = CompetencyRating.objects.all()
    serializer_class = CompetencyRatingSerializer
    permission_classes = [permissions.IsAuthenticated]


# ---------------------------------------------------------------------------
# Goals
# ---------------------------------------------------------------------------


class GoalListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = Goal.objects.select_related("employee", "cycle").prefetch_related("key_results").all()
    filterset_fields = ["status", "goal_type", "visibility", "cycle", "employee"]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return GoalWriteSerializer
        return GoalListSerializer

    def get_permissions(self):
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        # Employees see their own goals + team/org goals; managers see team goals
        if hasattr(user, "role") and user.role not in ("hr_admin", "super_admin"):
            from django.db.models import Q
            qs = qs.filter(
                Q(employee=user)
                | Q(visibility="organization")
                | Q(visibility="team", employee__employee__manager=user)
            )
        return qs

    def perform_create(self, serializer):
        serializer.save(
            organization=self.request.user.organization,
            employee=self.request.user,
        )


class GoalDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = Goal.objects.select_related("employee", "cycle").prefetch_related(
        "key_results", "aligned_goals"
    ).all()

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return GoalWriteSerializer
        return GoalDetailSerializer

    def get_permissions(self):
        return [permissions.IsAuthenticated()]


class GoalUpdateListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = GoalUpdate.objects.select_related("author", "key_result").all()
    serializer_class = GoalUpdateSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        goal_id = self.kwargs.get("goal_pk")
        if goal_id:
            qs = qs.filter(goal_id=goal_id)
        return qs

    def get_permissions(self):
        return [permissions.IsAuthenticated()]


# ---------------------------------------------------------------------------
# Key Results
# ---------------------------------------------------------------------------


class KeyResultListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = KeyResult.objects.all()
    serializer_class = KeyResultSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        goal_id = self.kwargs.get("goal_pk")
        if goal_id:
            qs = qs.filter(goal_id=goal_id)
        return qs

    def get_permissions(self):
        return [permissions.IsAuthenticated()]


class KeyResultDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = KeyResult.objects.all()
    serializer_class = KeyResultSerializer
    permission_classes = [permissions.IsAuthenticated]


# ---------------------------------------------------------------------------
# Continuous Feedback / Kudos
# ---------------------------------------------------------------------------


class ContinuousFeedbackListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = ContinuousFeedback.objects.select_related("giver", "receiver").all()
    filterset_fields = ["feedback_type", "receiver", "giver"]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return ContinuousFeedbackWriteSerializer
        return ContinuousFeedbackListSerializer

    def get_permissions(self):
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        # Coaching notes visible only to giver/manager/HR; others see public + their own
        if hasattr(user, "role") and user.role not in ("hr_admin", "super_admin"):
            from django.db.models import Q
            qs = qs.exclude(
                feedback_type="coaching"
            ).filter(
                Q(is_public=True) | Q(giver=user) | Q(receiver=user)
            )
        return qs

    def perform_create(self, serializer):
        serializer.save(
            organization=self.request.user.organization,
            giver=self.request.user,
        )


class KudosFeedView(TenantQuerySetMixin, generics.ListAPIView):
    """Public kudos feed for the organization."""
    serializer_class = ContinuousFeedbackListSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return ContinuousFeedback.objects.filter(
            organization=self.request.user.organization,
            feedback_type="recognition",
            is_public=True,
        ).select_related("giver", "receiver").order_by("-created_at")[:50]


# ---------------------------------------------------------------------------
# PIPs
# ---------------------------------------------------------------------------


class PIPListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = PIP.objects.select_related("employee", "manager").all()
    filterset_fields = ["status", "employee", "manager"]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return PIPWriteSerializer
        return PIPListSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated(), IsManager()]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if hasattr(user, "role") and user.role not in ("hr_admin", "super_admin"):
            from django.db.models import Q
            qs = qs.filter(Q(employee=user) | Q(manager=user) | Q(hr_contact=user))
        return qs


class PIPDetailView(TenantQuerySetMixin, generics.RetrieveUpdateAPIView):
    queryset = PIP.objects.select_related("employee", "manager").prefetch_related(
        "milestones"
    ).all()

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return PIPWriteSerializer
        return PIPDetailSerializer

    def get_permissions(self):
        if self.request.method in ("PUT", "PATCH"):
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]


class PIPCloseView(TenantQuerySetMixin, APIView):
    """Close a PIP with an outcome."""
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def post(self, request, pk):
        pip = generics.get_object_or_404(
            PIP.objects.filter(organization=request.user.organization), pk=pk
        )
        outcome_status = request.data.get("status")
        if outcome_status not in ("completed_successfully", "completed_unsuccessfully", "cancelled"):
            return Response(
                {"detail": "Invalid status. Must be one of: completed_successfully, completed_unsuccessfully, cancelled."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        pip.status = outcome_status
        pip.outcome_notes = request.data.get("outcome_notes", "")
        pip.closed_at = timezone.now()
        pip.closed_by = request.user
        pip.save(update_fields=["status", "outcome_notes", "closed_at", "closed_by", "updated_at"])
        return Response(PIPDetailSerializer(pip).data)


class PIPMilestoneListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = PIPMilestone.objects.all()
    serializer_class = PIPMilestoneSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = super().get_queryset()
        pip_id = self.kwargs.get("pip_pk")
        if pip_id:
            qs = qs.filter(pip_id=pip_id)
        return qs


class PIPMilestoneDetailView(TenantQuerySetMixin, generics.RetrieveUpdateAPIView):
    queryset = PIPMilestone.objects.all()
    serializer_class = PIPMilestoneSerializer
    permission_classes = [permissions.IsAuthenticated]


# ---------------------------------------------------------------------------
# Calibration Sessions
# ---------------------------------------------------------------------------


class CalibrationSessionListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = CalibrationSession.objects.select_related("cycle", "facilitator").all()
    serializer_class = CalibrationSessionSerializer
    filterset_fields = ["cycle", "is_completed"]
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]


class CalibrationSessionDetailView(TenantQuerySetMixin, generics.RetrieveUpdateAPIView):
    queryset = CalibrationSession.objects.all()
    serializer_class = CalibrationSessionSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]
