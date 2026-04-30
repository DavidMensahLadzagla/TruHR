from django.contrib import admin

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
    LearningPathCourse,
    LearningPathEnrollment,
    ModuleCompletion,
    Skill,
    SkillCategory,
)


@admin.register(SkillCategory)
class SkillCategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "organization", "color", "order"]
    list_filter = ["organization"]
    ordering = ["order", "name"]


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ["name", "category", "organization", "is_active"]
    list_filter = ["is_active", "category", "organization"]
    search_fields = ["name"]


@admin.register(EmployeeSkill)
class EmployeeSkillAdmin(admin.ModelAdmin):
    list_display = ["employee", "skill", "current_level", "target_level", "source"]
    list_filter = ["source", "current_level"]
    search_fields = ["employee__email", "skill__name"]


class CourseModuleInline(admin.TabularInline):
    model = CourseModule
    extra = 0
    fields = ["title", "module_type", "duration_minutes", "order", "is_required"]


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ["title", "organization", "course_type", "status", "difficulty", "cost_per_seat"]
    list_filter = ["status", "course_type", "difficulty", "is_mandatory", "organization"]
    search_fields = ["title", "description"]
    inlines = [CourseModuleInline]
    filter_horizontal = ["skills_taught"]
    readonly_fields = ["slug", "created_at", "updated_at"]


@admin.register(CourseEnrollment)
class CourseEnrollmentAdmin(admin.ModelAdmin):
    list_display = ["employee", "course", "status", "progress_pct", "enrolled_at", "completed_at"]
    list_filter = ["status", "course"]
    search_fields = ["employee__email", "course__title"]
    readonly_fields = ["enrolled_at", "completed_at"]


@admin.register(ModuleCompletion)
class ModuleCompletionAdmin(admin.ModelAdmin):
    list_display = ["enrollment", "module", "completed_at", "time_spent_minutes"]
    readonly_fields = ["completed_at"]


class LearningPathCourseInline(admin.TabularInline):
    model = LearningPathCourse
    extra = 0
    fields = ["course", "order", "is_required"]


@admin.register(LearningPath)
class LearningPathAdmin(admin.ModelAdmin):
    list_display = ["title", "organization", "is_active", "estimated_hours"]
    list_filter = ["is_active", "organization"]
    search_fields = ["title"]
    inlines = [LearningPathCourseInline]
    filter_horizontal = ["target_skills"]


@admin.register(LearningPathEnrollment)
class LearningPathEnrollmentAdmin(admin.ModelAdmin):
    list_display = ["employee", "learning_path", "progress_pct", "is_completed", "started_at"]
    list_filter = ["is_completed"]


@admin.register(Certification)
class CertificationAdmin(admin.ModelAdmin):
    list_display = ["name", "organization", "issuing_body", "validity_period_months", "is_active"]
    list_filter = ["is_active", "organization"]
    search_fields = ["name", "issuing_body"]
    filter_horizontal = ["validates_skills"]


@admin.register(EmployeeCertification)
class EmployeeCertificationAdmin(admin.ModelAdmin):
    list_display = ["employee", "certification", "status", "issued_date", "expiry_date"]
    list_filter = ["status", "certification"]
    search_fields = ["employee__email", "certification__name"]
    readonly_fields = ["status", "expiry_notified_at"]


@admin.register(LearningBudget)
class LearningBudgetAdmin(admin.ModelAdmin):
    list_display = ["organization", "scope", "year", "employee", "department", "total_amount"]
    list_filter = ["scope", "year", "organization"]


@admin.register(LearningBudgetExpense)
class LearningBudgetExpenseAdmin(admin.ModelAdmin):
    list_display = ["employee", "course", "amount", "status", "approved_by", "approved_at"]
    list_filter = ["status"]
    search_fields = ["employee__email", "course__title"]
