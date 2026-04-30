from rest_framework import serializers

from apps.accounts.serializers import UserListSerializer

from .models import (
    EquipmentAssignment,
    ExitInterview,
    KnowledgeTransferItem,
    OnboardingTask,
    OnboardingTemplate,
    OnboardingTemplateTask,
    OnboardingWorkflow,
)


# --- Template Serializers ---


class OnboardingTemplateTaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = OnboardingTemplateTask
        fields = [
            "id",
            "title",
            "description",
            "stakeholder",
            "priority",
            "due_days_offset",
            "order",
            "depends_on",
            "requires_document",
            "document_template_url",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class OnboardingTemplateSerializer(serializers.ModelSerializer):
    tasks = OnboardingTemplateTaskSerializer(many=True, read_only=True)
    task_count = serializers.SerializerMethodField()

    class Meta:
        model = OnboardingTemplate
        fields = [
            "id",
            "name",
            "description",
            "workflow_type",
            "department",
            "position",
            "is_active",
            "tasks",
            "task_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_task_count(self, obj):
        return obj.tasks.filter(is_active=True).count()


class OnboardingTemplateListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for list views."""

    task_count = serializers.SerializerMethodField()

    class Meta:
        model = OnboardingTemplate
        fields = [
            "id",
            "name",
            "description",
            "workflow_type",
            "department",
            "position",
            "is_active",
            "task_count",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def get_task_count(self, obj):
        return obj.tasks.filter(is_active=True).count()


# --- Workflow Serializers ---


class OnboardingTaskSerializer(serializers.ModelSerializer):
    assigned_to_detail = UserListSerializer(source="assigned_to", read_only=True)
    completed_by_detail = UserListSerializer(source="completed_by", read_only=True)

    class Meta:
        model = OnboardingTask
        fields = [
            "id",
            "workflow",
            "template_task",
            "title",
            "description",
            "stakeholder",
            "priority",
            "assigned_to",
            "assigned_to_detail",
            "status",
            "due_date",
            "completed_at",
            "completed_by",
            "completed_by_detail",
            "depends_on",
            "requires_document",
            "document_url",
            "signed_document_url",
            "order",
            "notes",
            "created_at",
        ]
        read_only_fields = ["id", "completed_at", "completed_by", "created_at"]


class OnboardingTaskUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating task status and assignment."""

    class Meta:
        model = OnboardingTask
        fields = [
            "status",
            "assigned_to",
            "notes",
            "document_url",
            "signed_document_url",
        ]


class OnboardingWorkflowSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(
        source="employee.user.full_name", read_only=True
    )
    initiated_by_detail = UserListSerializer(source="initiated_by", read_only=True)
    tasks = OnboardingTaskSerializer(many=True, read_only=True)
    progress_percentage = serializers.IntegerField(read_only=True)

    class Meta:
        model = OnboardingWorkflow
        fields = [
            "id",
            "employee",
            "employee_name",
            "template",
            "workflow_type",
            "status",
            "target_start_date",
            "actual_completion_date",
            "initiated_by",
            "initiated_by_detail",
            "notes",
            "tasks",
            "progress_percentage",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "initiated_by",
            "actual_completion_date",
            "created_at",
            "updated_at",
        ]


class OnboardingWorkflowListSerializer(serializers.ModelSerializer):
    """Lightweight workflow list serializer."""

    employee_name = serializers.CharField(
        source="employee.user.full_name", read_only=True
    )
    progress_percentage = serializers.IntegerField(read_only=True)

    class Meta:
        model = OnboardingWorkflow
        fields = [
            "id",
            "employee",
            "employee_name",
            "workflow_type",
            "status",
            "target_start_date",
            "progress_percentage",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class OnboardingWorkflowCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating a workflow from a template."""

    class Meta:
        model = OnboardingWorkflow
        fields = [
            "employee",
            "template",
            "workflow_type",
            "target_start_date",
            "notes",
        ]


# --- Equipment ---


class EquipmentAssignmentSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(
        source="employee.user.full_name", read_only=True
    )
    assigned_by_detail = UserListSerializer(source="assigned_by", read_only=True)

    class Meta:
        model = EquipmentAssignment
        fields = [
            "id",
            "employee",
            "employee_name",
            "workflow",
            "category",
            "name",
            "serial_number",
            "asset_tag",
            "description",
            "status",
            "assigned_date",
            "assigned_by",
            "assigned_by_detail",
            "returned_date",
            "return_condition",
            "notes",
            "created_at",
        ]
        read_only_fields = ["id", "assigned_by", "created_at"]


# --- Exit Interview ---


class ExitInterviewSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(
        source="employee.user.full_name", read_only=True
    )
    conducted_by_detail = UserListSerializer(source="conducted_by", read_only=True)

    class Meta:
        model = ExitInterview
        fields = [
            "id",
            "employee",
            "employee_name",
            "workflow",
            "conducted_by",
            "conducted_by_detail",
            "interview_date",
            "primary_reason",
            "secondary_reasons",
            "overall_satisfaction",
            "management_rating",
            "work_environment_rating",
            "compensation_rating",
            "growth_opportunities_rating",
            "what_went_well",
            "what_could_improve",
            "would_recommend",
            "would_return",
            "additional_comments",
            "is_confidential",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


# --- Knowledge Transfer ---


class KnowledgeTransferItemSerializer(serializers.ModelSerializer):
    departing_employee_name = serializers.CharField(
        source="departing_employee.user.full_name", read_only=True
    )
    receiving_employee_name = serializers.CharField(
        source="receiving_employee.user.full_name",
        read_only=True,
        default="",
    )

    class Meta:
        model = KnowledgeTransferItem
        fields = [
            "id",
            "workflow",
            "departing_employee",
            "departing_employee_name",
            "receiving_employee",
            "receiving_employee_name",
            "topic",
            "description",
            "status",
            "documentation_url",
            "notes",
            "due_date",
            "completed_at",
            "created_at",
        ]
        read_only_fields = ["id", "completed_at", "created_at"]
