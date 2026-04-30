from django.urls import path

from . import views

app_name = "learning"

urlpatterns = [
    # Skill Categories
    path("skill-categories/", views.SkillCategoryListCreateView.as_view(), name="skill-category-list"),
    path("skill-categories/<uuid:pk>/", views.SkillCategoryDetailView.as_view(), name="skill-category-detail"),

    # Skills
    path("skills/", views.SkillListCreateView.as_view(), name="skill-list"),
    path("skills/<uuid:pk>/", views.SkillDetailView.as_view(), name="skill-detail"),

    # Employee Skills
    path("employee-skills/", views.EmployeeSkillListCreateView.as_view(), name="employee-skill-list"),
    path("employee-skills/<uuid:pk>/", views.EmployeeSkillDetailView.as_view(), name="employee-skill-detail"),
    path("employee-skills/<uuid:pk>/endorse/", views.EndorseSkillView.as_view(), name="employee-skill-endorse"),
    path("employee-skills/gaps/", views.MySkillGapsView.as_view(), name="my-skill-gaps"),
    path("team-skill-heatmap/", views.TeamSkillHeatmapView.as_view(), name="team-skill-heatmap"),

    # Courses
    path("courses/", views.CourseListCreateView.as_view(), name="course-list"),
    path("courses/search/", views.CourseSearchView.as_view(), name="course-search"),
    path("courses/recommended/", views.RecommendedCoursesView.as_view(), name="course-recommended"),
    path("courses/<uuid:pk>/", views.CourseDetailView.as_view(), name="course-detail"),
    path("courses/<uuid:course_pk>/enroll/", views.CourseEnrollView.as_view(), name="course-enroll"),
    path("courses/<uuid:course_pk>/modules/", views.CourseModuleListCreateView.as_view(), name="course-module-list"),

    # Course Modules
    path("modules/<uuid:pk>/", views.CourseModuleDetailView.as_view(), name="module-detail"),

    # Enrollments
    path("enrollments/", views.CourseEnrollmentListView.as_view(), name="enrollment-list"),
    path("enrollments/mine/", views.MyEnrollmentsView.as_view(), name="my-enrollments"),
    path("enrollments/<uuid:pk>/", views.CourseEnrollmentDetailView.as_view(), name="enrollment-detail"),
    path("enrollments/<uuid:pk>/drop/", views.EnrollmentDropView.as_view(), name="enrollment-drop"),
    path("enrollments/<uuid:pk>/approve/", views.EnrollmentApproveView.as_view(), name="enrollment-approve"),
    path("enrollments/<uuid:pk>/rate/", views.EnrollmentRateView.as_view(), name="enrollment-rate"),
    path(
        "enrollments/<uuid:enrollment_pk>/complete-module/<uuid:module_pk>/",
        views.ModuleCompletionCreateView.as_view(),
        name="module-complete",
    ),

    # Learning Paths
    path("paths/", views.LearningPathListCreateView.as_view(), name="path-list"),
    path("paths/<uuid:pk>/", views.LearningPathDetailView.as_view(), name="path-detail"),
    path("paths/<uuid:pk>/enroll/", views.LearningPathEnrollView.as_view(), name="path-enroll"),
    path("paths/mine/", views.MyLearningPathEnrollmentsView.as_view(), name="my-path-enrollments"),

    # Certifications
    path("certifications/", views.CertificationListCreateView.as_view(), name="certification-list"),
    path("certifications/<uuid:pk>/", views.CertificationDetailView.as_view(), name="certification-detail"),

    # Employee Certifications
    path("my-certifications/", views.EmployeeCertificationListCreateView.as_view(), name="employee-cert-list"),
    path("my-certifications/<uuid:pk>/", views.EmployeeCertificationDetailView.as_view(), name="employee-cert-detail"),

    # Learning Budget
    path("budgets/", views.LearningBudgetListCreateView.as_view(), name="budget-list"),
    path("budgets/<uuid:pk>/", views.LearningBudgetDetailView.as_view(), name="budget-detail"),

    # Budget Expenses
    path("expenses/", views.LearningBudgetExpenseListCreateView.as_view(), name="expense-list"),
    path("expenses/<uuid:pk>/approve/", views.LearningBudgetExpenseApproveView.as_view(), name="expense-approve"),
]
