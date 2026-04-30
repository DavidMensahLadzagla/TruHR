from django.urls import path

from . import views

app_name = "onboarding"

urlpatterns = [
    # Templates
    path(
        "templates/",
        views.OnboardingTemplateListCreateView.as_view(),
        name="template-list",
    ),
    path(
        "templates/<uuid:pk>/",
        views.OnboardingTemplateDetailView.as_view(),
        name="template-detail",
    ),
    # Template Tasks
    path(
        "templates/<uuid:template_pk>/tasks/",
        views.TemplateTaskListCreateView.as_view(),
        name="template-task-list",
    ),
    path(
        "templates/tasks/<uuid:pk>/",
        views.TemplateTaskDetailView.as_view(),
        name="template-task-detail",
    ),
    # Workflows
    path(
        "workflows/",
        views.OnboardingWorkflowListCreateView.as_view(),
        name="workflow-list",
    ),
    path(
        "workflows/<uuid:pk>/",
        views.OnboardingWorkflowDetailView.as_view(),
        name="workflow-detail",
    ),
    path(
        "workflows/<uuid:workflow_pk>/tasks/",
        views.WorkflowTaskListView.as_view(),
        name="workflow-task-list",
    ),
    # My Tasks
    path(
        "my-tasks/",
        views.MyOnboardingTasksView.as_view(),
        name="my-tasks",
    ),
    # Task operations
    path(
        "tasks/<uuid:pk>/",
        views.OnboardingTaskUpdateView.as_view(),
        name="task-update",
    ),
    path(
        "tasks/<uuid:pk>/complete/",
        views.OnboardingTaskCompleteView.as_view(),
        name="task-complete",
    ),
    # Equipment
    path(
        "equipment/",
        views.EquipmentAssignmentListCreateView.as_view(),
        name="equipment-list",
    ),
    path(
        "equipment/<uuid:pk>/",
        views.EquipmentAssignmentDetailView.as_view(),
        name="equipment-detail",
    ),
    path(
        "equipment/<uuid:pk>/return/",
        views.EquipmentReturnView.as_view(),
        name="equipment-return",
    ),
    # Exit Interviews
    path(
        "exit-interviews/",
        views.ExitInterviewListCreateView.as_view(),
        name="exit-interview-list",
    ),
    path(
        "exit-interviews/<uuid:pk>/",
        views.ExitInterviewDetailView.as_view(),
        name="exit-interview-detail",
    ),
    # Knowledge Transfer
    path(
        "knowledge-transfer/",
        views.KnowledgeTransferListCreateView.as_view(),
        name="knowledge-transfer-list",
    ),
    path(
        "knowledge-transfer/<uuid:pk>/",
        views.KnowledgeTransferDetailView.as_view(),
        name="knowledge-transfer-detail",
    ),
]
