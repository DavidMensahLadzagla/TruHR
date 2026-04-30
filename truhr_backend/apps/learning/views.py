from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.mixins import TenantQuerySetMixin
from core.permissions import IsHRAdmin, IsManager

from .models import (
    Certification,
    Course,
    CourseEnrollment,
    CourseModule,
    EmployeeCertification,
    EmployeeSkill,
    LearningBudget,
    LearningBudgetExpense,
    LearningPath,
    LearningPathEnrollment,
    ModuleCompletion,
    Skill,
    SkillCategory,
)
from .serializers import (
    CertificationSerializer,
    CourseDetailSerializer,
    CourseEnrollmentCreateSerializer,
    CourseEnrollmentDetailSerializer,
    CourseEnrollmentListSerializer,
    CourseListSerializer,
    CourseModuleSerializer,
    CourseWriteSerializer,
    EmployeeCertificationSerializer,
    EmployeeCertificationWriteSerializer,
    EmployeeSkillSerializer,
    EmployeeSkillWriteSerializer,
    EnrollmentRatingSerializer,
    LearningBudgetExpenseSerializer,
    LearningBudgetExpenseWriteSerializer,
    LearningBudgetSerializer,
    LearningBudgetWriteSerializer,
    LearningPathDetailSerializer,
    LearningPathEnrollmentSerializer,
    LearningPathListSerializer,
    LearningPathWriteSerializer,
    ModuleCompletionSerializer,
    SkillCategorySerializer,
    SkillDetailSerializer,
    SkillListSerializer,
    SkillWriteSerializer,
)
from .utils import get_recommended_courses, get_skill_gaps


# ---------------------------------------------------------------------------
# Skill Categories
# ---------------------------------------------------------------------------


class SkillCategoryListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = SkillCategory.objects.all()
    serializer_class = SkillCategorySerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]


class SkillCategoryDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = SkillCategory.objects.all()
    serializer_class = SkillCategorySerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]


# ---------------------------------------------------------------------------
# Skills
# ---------------------------------------------------------------------------


class SkillListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = Skill.objects.select_related("category").all()
    filterset_fields = ["category", "is_active"]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return SkillWriteSerializer
        return SkillListSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]


class SkillDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = Skill.objects.select_related("category").all()

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return SkillWriteSerializer
        return SkillDetailSerializer

    def get_permissions(self):
        if self.request.method in ("PUT", "PATCH", "DELETE"):
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])


# ---------------------------------------------------------------------------
# Employee Skills
# ---------------------------------------------------------------------------


class EmployeeSkillListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = EmployeeSkill.objects.select_related("skill__category", "employee").all()
    serializer_class = EmployeeSkillSerializer
    filterset_fields = ["employee", "skill", "source"]

    def get_permissions(self):
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        # HR sees all; managers see their team's; others see their own
        if hasattr(user, "role") and user.role not in ("hr_admin", "super_admin"):
            from django.db.models import Q
            qs = qs.filter(Q(employee=user))
        return qs

    def perform_create(self, serializer):
        serializer.save(
            organization=self.request.user.organization,
            employee=self.request.user,
        )


class EmployeeSkillDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = EmployeeSkill.objects.select_related("skill__category").all()

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return EmployeeSkillWriteSerializer
        return EmployeeSkillSerializer

    def get_permissions(self):
        return [permissions.IsAuthenticated()]


class MySkillGapsView(TenantQuerySetMixin, APIView):
    """Returns the current user's skill gaps sorted by severity."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        gaps = get_skill_gaps(request.user)
        return Response(gaps)


class EndorseSkillView(TenantQuerySetMixin, APIView):
    """Endorse a colleague's skill."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        employee_skill = generics.get_object_or_404(
            EmployeeSkill.objects.filter(organization=request.user.organization),
            pk=pk,
        )
        if employee_skill.employee == request.user:
            return Response(
                {"detail": "You cannot endorse your own skills."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        employee_skill.endorsement_count += 1
        employee_skill.last_endorsed_at = timezone.now()
        employee_skill.save(update_fields=["endorsement_count", "last_endorsed_at", "updated_at"])
        return Response({"endorsement_count": employee_skill.endorsement_count})


class TeamSkillHeatmapView(TenantQuerySetMixin, APIView):
    """Returns a skill heatmap for the manager's direct reports."""
    permission_classes = [permissions.IsAuthenticated, IsManager]

    def get(self, request):
        from .utils import get_team_skill_heatmap
        data = get_team_skill_heatmap(request.user)
        return Response(data)


# ---------------------------------------------------------------------------
# Courses
# ---------------------------------------------------------------------------


class CourseListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = Course.objects.prefetch_related("skills_taught").all()
    filterset_fields = ["status", "course_type", "difficulty", "is_mandatory"]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return CourseWriteSerializer
        return CourseListSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        # Non-HR users see published courses only
        user = self.request.user
        if hasattr(user, "role") and user.role not in ("hr_admin", "super_admin"):
            qs = qs.filter(status="published")
        return qs

    def perform_create(self, serializer):
        serializer.save(
            organization=self.request.user.organization,
            created_by=self.request.user,
        )


class CourseDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = Course.objects.prefetch_related(
        "modules", "skills_taught"
    ).all()

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return CourseWriteSerializer
        return CourseDetailSerializer

    def get_permissions(self):
        if self.request.method in ("PUT", "PATCH", "DELETE"):
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]

    def perform_destroy(self, instance):
        instance.status = "archived"
        instance.save(update_fields=["status", "updated_at"])


class CourseSearchView(TenantQuerySetMixin, generics.ListAPIView):
    """Full-text search over published courses."""
    serializer_class = CourseListSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        from django.contrib.postgres.search import SearchQuery, SearchRank
        q = self.request.query_params.get("q", "").strip()
        qs = Course.objects.filter(
            organization=self.request.user.organization,
            status="published",
        )
        if q:
            query = SearchQuery(q)
            qs = qs.filter(search_vector=query).annotate(
                rank=SearchRank("search_vector", query)
            ).order_by("-rank")
        return qs


class RecommendedCoursesView(TenantQuerySetMixin, APIView):
    """Returns courses recommended based on the employee's skill gaps."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        courses = get_recommended_courses(request.user)
        serializer = CourseListSerializer(courses, many=True, context={"request": request})
        return Response(serializer.data)


# ---------------------------------------------------------------------------
# Course Modules
# ---------------------------------------------------------------------------


class CourseModuleListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = CourseModule.objects.all()
    serializer_class = CourseModuleSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def get_queryset(self):
        qs = super().get_queryset()
        course_id = self.kwargs.get("course_pk")
        if course_id:
            qs = qs.filter(course_id=course_id)
        return qs


class CourseModuleDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = CourseModule.objects.all()
    serializer_class = CourseModuleSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]


# ---------------------------------------------------------------------------
# Enrollments
# ---------------------------------------------------------------------------


class CourseEnrollmentListView(TenantQuerySetMixin, generics.ListAPIView):
    queryset = CourseEnrollment.objects.select_related("course", "employee").all()
    serializer_class = CourseEnrollmentListSerializer
    filterset_fields = ["status", "course"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if hasattr(user, "role") and user.role not in ("hr_admin", "super_admin"):
            qs = qs.filter(employee=user)
        return qs


class MyEnrollmentsView(TenantQuerySetMixin, generics.ListAPIView):
    """Current user's own enrollments."""
    serializer_class = CourseEnrollmentListSerializer
    filterset_fields = ["status"]
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return CourseEnrollment.objects.filter(
            organization=self.request.user.organization,
            employee=self.request.user,
        ).select_related("course").order_by("-enrolled_at")


class CourseEnrollView(TenantQuerySetMixin, APIView):
    """Self-enroll in a course."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, course_pk):
        course = generics.get_object_or_404(
            Course.objects.filter(organization=request.user.organization, status="published"),
            pk=course_pk,
        )
        serializer = CourseEnrollmentCreateSerializer(
            data={"course": course.id, **request.data},
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        enrollment = serializer.save()
        return Response(
            CourseEnrollmentListSerializer(enrollment).data,
            status=status.HTTP_201_CREATED,
        )


class CourseEnrollmentDetailView(TenantQuerySetMixin, generics.RetrieveAPIView):
    queryset = CourseEnrollment.objects.select_related("course", "employee").prefetch_related(
        "module_completions__module"
    ).all()
    serializer_class = CourseEnrollmentDetailSerializer
    permission_classes = [permissions.IsAuthenticated]


class EnrollmentDropView(TenantQuerySetMixin, APIView):
    """Drop (withdraw from) a course enrollment."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        enrollment = generics.get_object_or_404(
            CourseEnrollment.objects.filter(
                organization=request.user.organization,
                employee=request.user,
            ),
            pk=pk,
        )
        if enrollment.status == "completed":
            return Response(
                {"detail": "Cannot drop a completed course."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        enrollment.status = "dropped"
        enrollment.save(update_fields=["status", "updated_at"])
        return Response({"status": "dropped"})


class EnrollmentApproveView(TenantQuerySetMixin, APIView):
    """Manager/HR approves a pending enrollment."""
    permission_classes = [permissions.IsAuthenticated, IsManager]

    def post(self, request, pk):
        enrollment = generics.get_object_or_404(
            CourseEnrollment.objects.filter(
                organization=request.user.organization,
                status="pending_approval",
            ),
            pk=pk,
        )
        enrollment.status = "enrolled"
        enrollment.approved_by = request.user
        enrollment.approved_at = timezone.now()
        enrollment.save(update_fields=["status", "approved_by", "approved_at", "updated_at"])
        return Response(CourseEnrollmentListSerializer(enrollment).data)


class EnrollmentRateView(TenantQuerySetMixin, APIView):
    """Employee rates a completed course."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        enrollment = generics.get_object_or_404(
            CourseEnrollment.objects.filter(
                organization=request.user.organization,
                employee=request.user,
                status="completed",
            ),
            pk=pk,
        )
        serializer = EnrollmentRatingSerializer(enrollment, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


# ---------------------------------------------------------------------------
# Module Completions
# ---------------------------------------------------------------------------


class ModuleCompletionCreateView(TenantQuerySetMixin, APIView):
    """Mark a module as completed within an enrollment."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, enrollment_pk, module_pk):
        enrollment = generics.get_object_or_404(
            CourseEnrollment.objects.filter(
                organization=request.user.organization,
                employee=request.user,
            ),
            pk=enrollment_pk,
        )
        module = generics.get_object_or_404(
            CourseModule.objects.filter(course=enrollment.course),
            pk=module_pk,
        )
        completion, created = ModuleCompletion.objects.get_or_create(
            enrollment=enrollment,
            module=module,
            defaults={
                "organization": request.user.organization,
                "time_spent_minutes": request.data.get("time_spent_minutes", 0),
                "quiz_score": request.data.get("quiz_score"),
            },
        )
        return Response(
            ModuleCompletionSerializer(completion).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


# ---------------------------------------------------------------------------
# Learning Paths
# ---------------------------------------------------------------------------


class LearningPathListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = LearningPath.objects.prefetch_related("target_skills", "path_courses").all()
    filterset_fields = ["is_active"]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return LearningPathWriteSerializer
        return LearningPathListSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if hasattr(user, "role") and user.role not in ("hr_admin", "super_admin"):
            qs = qs.filter(is_active=True)
        return qs

    def perform_create(self, serializer):
        serializer.save(
            organization=self.request.user.organization,
            created_by=self.request.user,
        )


class LearningPathDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = LearningPath.objects.prefetch_related(
        "path_courses__course", "target_skills"
    ).all()

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return LearningPathWriteSerializer
        return LearningPathDetailSerializer

    def get_permissions(self):
        if self.request.method in ("PUT", "PATCH", "DELETE"):
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])


class LearningPathEnrollView(TenantQuerySetMixin, APIView):
    """Enroll in a learning path."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        path = generics.get_object_or_404(
            LearningPath.objects.filter(
                organization=request.user.organization, is_active=True
            ),
            pk=pk,
        )
        enrollment, created = LearningPathEnrollment.objects.get_or_create(
            learning_path=path,
            employee=request.user,
            defaults={"organization": request.user.organization},
        )
        return Response(
            LearningPathEnrollmentSerializer(enrollment).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class MyLearningPathEnrollmentsView(TenantQuerySetMixin, generics.ListAPIView):
    """Current user's learning path enrollments."""
    serializer_class = LearningPathEnrollmentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return LearningPathEnrollment.objects.filter(
            organization=self.request.user.organization,
            employee=self.request.user,
        ).select_related("learning_path").order_by("-started_at")


# ---------------------------------------------------------------------------
# Certifications
# ---------------------------------------------------------------------------


class CertificationListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = Certification.objects.prefetch_related("validates_skills").all()
    serializer_class = CertificationSerializer
    filterset_fields = ["is_active"]

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]


class CertificationDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = Certification.objects.all()
    serializer_class = CertificationSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])


class EmployeeCertificationListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = EmployeeCertification.objects.select_related(
        "certification", "employee"
    ).all()
    filterset_fields = ["status", "certification", "employee"]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return EmployeeCertificationWriteSerializer
        return EmployeeCertificationSerializer

    def get_permissions(self):
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if hasattr(user, "role") and user.role not in ("hr_admin", "super_admin"):
            qs = qs.filter(employee=user)
        return qs

    def perform_create(self, serializer):
        serializer.save(
            organization=self.request.user.organization,
            employee=self.request.user,
        )


class EmployeeCertificationDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = EmployeeCertification.objects.all()

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return EmployeeCertificationWriteSerializer
        return EmployeeCertificationSerializer

    def get_permissions(self):
        return [permissions.IsAuthenticated()]


# ---------------------------------------------------------------------------
# Learning Budget
# ---------------------------------------------------------------------------


class LearningBudgetListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = LearningBudget.objects.select_related("employee", "department").all()
    filterset_fields = ["scope", "year"]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return LearningBudgetWriteSerializer
        return LearningBudgetSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if hasattr(user, "role") and user.role not in ("hr_admin", "super_admin"):
            qs = qs.filter(employee=user)
        return qs


class LearningBudgetDetailView(TenantQuerySetMixin, generics.RetrieveUpdateAPIView):
    queryset = LearningBudget.objects.all()

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return LearningBudgetWriteSerializer
        return LearningBudgetSerializer

    def get_permissions(self):
        if self.request.method in ("PUT", "PATCH"):
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]


class LearningBudgetExpenseListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = LearningBudgetExpense.objects.select_related(
        "employee", "course", "approved_by"
    ).all()
    filterset_fields = ["status", "employee"]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return LearningBudgetExpenseWriteSerializer
        return LearningBudgetExpenseSerializer

    def get_permissions(self):
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if hasattr(user, "role") and user.role not in ("hr_admin", "super_admin"):
            qs = qs.filter(employee=user)
        return qs

    def perform_create(self, serializer):
        serializer.save(organization=self.request.user.organization)


class LearningBudgetExpenseApproveView(TenantQuerySetMixin, APIView):
    """Manager/HR approves a learning budget expense."""
    permission_classes = [permissions.IsAuthenticated, IsManager]

    def post(self, request, pk):
        expense = generics.get_object_or_404(
            LearningBudgetExpense.objects.filter(
                organization=request.user.organization,
                status="pending_approval",
            ),
            pk=pk,
        )
        action = request.data.get("action")
        if action not in ("approve", "reject"):
            return Response(
                {"detail": "action must be 'approve' or 'reject'."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if action == "approve":
            expense.status = "approved"
            expense.approved_by = request.user
            expense.approved_at = timezone.now()
        else:
            expense.status = "rejected"
            expense.rejection_reason = request.data.get("rejection_reason", "")
        expense.save(update_fields=["status", "approved_by", "approved_at", "rejection_reason", "updated_at"])
        return Response(LearningBudgetExpenseSerializer(expense).data)
