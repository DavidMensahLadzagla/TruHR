from datetime import timedelta

from django.db.models import Q
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.mixins import TenantQuerySetMixin
from core.permissions import IsHRAdmin, IsManager

from .models import (
    EquipmentAssignment,
    ExitInterview,
    KnowledgeTransferItem,
    OnboardingTask,
    OnboardingTemplate,
    OnboardingTemplateTask,
    OnboardingWorkflow,
)
from .serializers import (
    EquipmentAssignmentSerializer,
    ExitInterviewSerializer,
    KnowledgeTransferItemSerializer,
    OnboardingTaskSerializer,
    OnboardingTaskUpdateSerializer,
    OnboardingTemplateListSerializer,
    OnboardingTemplateSerializer,
    OnboardingTemplateTaskSerializer,
    OnboardingWorkflowCreateSerializer,
    OnboardingWorkflowListSerializer,
    OnboardingWorkflowSerializer,
)


# =====================================================================
# Templates
# =====================================================================


class OnboardingTemplateListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = OnboardingTemplate.objects.prefetch_related("tasks").all()
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]
    filterset_fields = ["workflow_type", "is_active", "department"]

    def get_serializer_class(self):
        if self.request.method == "GET":
            return OnboardingTemplateListSerializer
        return OnboardingTemplateSerializer


class OnboardingTemplateDetailView(
    TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView
):
    queryset = OnboardingTemplate.objects.prefetch_related("tasks").all()
    serializer_class = OnboardingTemplateSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])


# --- Template Tasks ---


class TemplateTaskListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = OnboardingTemplateTask.objects.all()
    serializer_class = OnboardingTemplateTaskSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def get_queryset(self):
        qs = super().get_queryset()
        template_id = self.kwargs.get("template_pk")
        if template_id:
            qs = qs.filter(template_id=template_id)
        return qs

    def perform_create(self, serializer):
        template_id = self.kwargs.get("template_pk")
        template = OnboardingTemplate.objects.get(
            pk=template_id, organization=self.request.user.organization
        )
        serializer.save(
            organization=self.request.user.organization,
            template=template,
        )


class TemplateTaskDetailView(
    TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView
):
    queryset = OnboardingTemplateTask.objects.all()
    serializer_class = OnboardingTemplateTaskSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]


# =====================================================================
# Workflows
# =====================================================================


class OnboardingWorkflowListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = OnboardingWorkflow.objects.select_related(
        "employee__user", "initiated_by"
    ).all()
    filterset_fields = ["workflow_type", "status", "employee"]

    def get_serializer_class(self):
        if self.request.method == "GET":
            return OnboardingWorkflowListSerializer
        return OnboardingWorkflowCreateSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated(), IsManager()]

    def perform_create(self, serializer):
        """Create workflow and instantiate tasks from template."""
        workflow = serializer.save(
            organization=self.request.user.organization,
            initiated_by=self.request.user,
            status="in_progress",
        )
        template = workflow.template
        if template:
            self._instantiate_tasks(workflow, template)

    def _instantiate_tasks(self, workflow, template):
        """Create OnboardingTask instances from template tasks."""
        template_tasks = template.tasks.filter(is_active=True).order_by("order")
        task_map = {}  # template_task_id -> created OnboardingTask

        for tt in template_tasks:
            due_date = None
            if workflow.target_start_date:
                due_date = workflow.target_start_date + timedelta(days=tt.due_days_offset)

            task = OnboardingTask.objects.create(
                organization=workflow.organization,
                workflow=workflow,
                template_task=tt,
                title=tt.title,
                description=tt.description,
                stakeholder=tt.stakeholder,
                priority=tt.priority,
                due_date=due_date,
                requires_document=tt.requires_document,
                document_url=tt.document_template_url,
                order=tt.order,
            )
            task_map[tt.pk] = task

        # Wire up dependencies
        for tt in template_tasks:
            if tt.depends_on_id and tt.depends_on_id in task_map:
                task = task_map[tt.pk]
                task.depends_on = task_map[tt.depends_on_id]
                task.save(update_fields=["depends_on"])


class OnboardingWorkflowDetailView(
    TenantQuerySetMixin, generics.RetrieveUpdateAPIView
):
    queryset = OnboardingWorkflow.objects.select_related(
        "employee__user", "initiated_by"
    ).prefetch_related("tasks__assigned_to").all()
    serializer_class = OnboardingWorkflowSerializer
    permission_classes = [permissions.IsAuthenticated, IsManager]


# --- Workflow Tasks ---


class WorkflowTaskListView(TenantQuerySetMixin, generics.ListAPIView):
    """List tasks for a specific workflow."""

    queryset = OnboardingTask.objects.select_related("assigned_to").all()
    serializer_class = OnboardingTaskSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = super().get_queryset()
        workflow_id = self.kwargs.get("workflow_pk")
        if workflow_id:
            qs = qs.filter(workflow_id=workflow_id)
        return qs


class MyOnboardingTasksView(generics.ListAPIView):
    """List tasks assigned to the current user across all workflows."""

    serializer_class = OnboardingTaskSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return OnboardingTask.objects.filter(
            organization=self.request.user.organization,
            assigned_to=self.request.user,
            status__in=["pending", "in_progress"],
        ).select_related("workflow__employee__user").order_by("due_date")


class OnboardingTaskUpdateView(TenantQuerySetMixin, generics.UpdateAPIView):
    """Update task status, assignment, or documents."""

    queryset = OnboardingTask.objects.all()
    serializer_class = OnboardingTaskUpdateSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_update(self, serializer):
        task = serializer.save()

        # If completed, record who and when
        if task.status == "completed" and not task.completed_at:
            task.completed_at = timezone.now()
            task.completed_by = self.request.user
            task.save(update_fields=["completed_at", "completed_by"])

        # Check if all tasks are done → complete the workflow
        workflow = task.workflow
        pending = workflow.tasks.exclude(status__in=["completed", "skipped"]).count()
        if pending == 0 and workflow.status != "completed":
            workflow.status = "completed"
            workflow.actual_completion_date = timezone.now().date()
            workflow.save(update_fields=["status", "actual_completion_date", "updated_at"])


class OnboardingTaskCompleteView(APIView):
    """Quick-complete a task."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        try:
            task = OnboardingTask.objects.get(
                pk=pk, organization=request.user.organization
            )
        except OnboardingTask.DoesNotExist:
            return Response(
                {"error": True, "detail": "Task not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if task.status == "completed":
            return Response(
                {"error": True, "detail": "Task is already completed."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Check dependency
        if task.depends_on and task.depends_on.status != "completed":
            return Response(
                {"error": True, "detail": "Dependent task is not yet completed."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        task.status = "completed"
        task.completed_at = timezone.now()
        task.completed_by = request.user
        task.save(update_fields=["status", "completed_at", "completed_by", "updated_at"])

        # Auto-complete workflow if all done
        workflow = task.workflow
        pending = workflow.tasks.exclude(status__in=["completed", "skipped"]).count()
        if pending == 0:
            workflow.status = "completed"
            workflow.actual_completion_date = timezone.now().date()
            workflow.save(update_fields=["status", "actual_completion_date", "updated_at"])

        return Response(OnboardingTaskSerializer(task).data)


# =====================================================================
# Equipment
# =====================================================================


class EquipmentAssignmentListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = EquipmentAssignment.objects.select_related(
        "employee__user", "assigned_by"
    ).all()
    serializer_class = EquipmentAssignmentSerializer
    filterset_fields = ["status", "category", "employee"]

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated(), IsManager()]

    def perform_create(self, serializer):
        serializer.save(
            organization=self.request.user.organization,
            assigned_by=self.request.user,
        )


class EquipmentAssignmentDetailView(
    TenantQuerySetMixin, generics.RetrieveUpdateAPIView
):
    queryset = EquipmentAssignment.objects.select_related(
        "employee__user", "assigned_by"
    ).all()
    serializer_class = EquipmentAssignmentSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]


class EquipmentReturnView(APIView):
    """Mark equipment as returned (during offboarding)."""

    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def post(self, request, pk):
        try:
            equipment = EquipmentAssignment.objects.get(
                pk=pk, organization=request.user.organization
            )
        except EquipmentAssignment.DoesNotExist:
            return Response(
                {"error": True, "detail": "Equipment assignment not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        equipment.status = "returned"
        equipment.returned_date = timezone.now().date()
        equipment.return_condition = request.data.get("return_condition", "")
        equipment.save(update_fields=[
            "status", "returned_date", "return_condition", "updated_at"
        ])

        return Response(EquipmentAssignmentSerializer(equipment).data)


# =====================================================================
# Exit Interview
# =====================================================================


class ExitInterviewListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = ExitInterview.objects.select_related(
        "employee__user", "conducted_by"
    ).all()
    serializer_class = ExitInterviewSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]
    filterset_fields = ["primary_reason", "employee"]

    def perform_create(self, serializer):
        serializer.save(
            organization=self.request.user.organization,
            conducted_by=self.request.user,
        )


class ExitInterviewDetailView(TenantQuerySetMixin, generics.RetrieveUpdateAPIView):
    queryset = ExitInterview.objects.select_related(
        "employee__user", "conducted_by"
    ).all()
    serializer_class = ExitInterviewSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]


# =====================================================================
# Knowledge Transfer
# =====================================================================


class KnowledgeTransferListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = KnowledgeTransferItem.objects.select_related(
        "departing_employee__user", "receiving_employee__user"
    ).all()
    serializer_class = KnowledgeTransferItemSerializer
    permission_classes = [permissions.IsAuthenticated, IsManager]
    filterset_fields = ["status", "workflow", "departing_employee"]

    def perform_create(self, serializer):
        serializer.save(organization=self.request.user.organization)


class KnowledgeTransferDetailView(
    TenantQuerySetMixin, generics.RetrieveUpdateAPIView
):
    queryset = KnowledgeTransferItem.objects.select_related(
        "departing_employee__user", "receiving_employee__user"
    ).all()
    serializer_class = KnowledgeTransferItemSerializer
    permission_classes = [permissions.IsAuthenticated, IsManager]

    def perform_update(self, serializer):
        item = serializer.save()
        if item.status == "completed" and not item.completed_at:
            item.completed_at = timezone.now()
            item.save(update_fields=["completed_at"])
