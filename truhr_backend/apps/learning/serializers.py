from rest_framework import serializers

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


# ---------------------------------------------------------------------------
# Skills
# ---------------------------------------------------------------------------


class SkillCategorySerializer(serializers.ModelSerializer):
    skill_count = serializers.IntegerField(source="skills.count", read_only=True)

    class Meta:
        model = SkillCategory
        fields = ["id", "name", "color", "icon", "order", "skill_count"]


class SkillListSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Skill
        fields = [
            "id", "name", "category", "category_name",
            "description", "is_active",
        ]


class SkillDetailSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Skill
        exclude = ["embedding"]  # Never expose raw embedding vector to API


class SkillWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skill
        fields = ["name", "category", "description", "level_descriptors", "is_active"]


class EmployeeSkillSerializer(serializers.ModelSerializer):
    skill_name = serializers.CharField(source="skill.name", read_only=True)
    skill_category = serializers.CharField(source="skill.category.name", read_only=True)
    skill_gap = serializers.IntegerField(read_only=True)
    employee_name = serializers.CharField(source="employee.get_full_name", read_only=True)

    class Meta:
        model = EmployeeSkill
        fields = [
            "id", "employee", "employee_name", "skill", "skill_name", "skill_category",
            "current_level", "target_level", "source",
            "endorsement_count", "last_endorsed_at",
            "notes", "skill_gap",
        ]
        read_only_fields = ["endorsement_count", "last_endorsed_at"]


class EmployeeSkillWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmployeeSkill
        fields = ["skill", "current_level", "target_level", "source", "notes"]

    def validate_current_level(self, value):
        if not (1 <= value <= 5):
            raise serializers.ValidationError("current_level must be between 1 and 5.")
        return value

    def validate_target_level(self, value):
        if value is not None and not (1 <= value <= 5):
            raise serializers.ValidationError("target_level must be between 1 and 5.")
        return value


# ---------------------------------------------------------------------------
# Courses
# ---------------------------------------------------------------------------


class CourseModuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = CourseModule
        fields = [
            "id", "title", "description", "module_type",
            "content_url", "duration_minutes", "order", "is_required",
        ]


class CourseListSerializer(serializers.ModelSerializer):
    skills_taught_names = serializers.SerializerMethodField()
    enrollment_count = serializers.IntegerField(read_only=True)
    completion_rate = serializers.FloatField(read_only=True)

    class Meta:
        model = Course
        fields = [
            "id", "title", "slug", "course_type", "status", "difficulty",
            "thumbnail_url", "duration_minutes", "cost_per_seat",
            "requires_manager_approval", "is_mandatory",
            "provider_name", "skills_taught_names",
            "enrollment_count", "completion_rate", "created_at",
        ]

    def get_skills_taught_names(self, obj):
        return list(obj.skills_taught.values_list("name", flat=True))


class CourseDetailSerializer(serializers.ModelSerializer):
    modules = CourseModuleSerializer(many=True, read_only=True)
    skills_taught = SkillListSerializer(many=True, read_only=True)
    enrollment_count = serializers.IntegerField(read_only=True)
    completion_count = serializers.IntegerField(read_only=True)
    completion_rate = serializers.FloatField(read_only=True)

    class Meta:
        model = Course
        exclude = ["search_vector"]


class CourseWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Course
        fields = [
            "title", "description", "course_type", "status", "difficulty",
            "thumbnail_url", "external_url", "duration_minutes",
            "skills_taught", "tags", "cost_per_seat",
            "requires_manager_approval", "is_mandatory",
            "provider_name", "provider_course_id",
        ]


# ---------------------------------------------------------------------------
# Enrollments
# ---------------------------------------------------------------------------


class ModuleCompletionSerializer(serializers.ModelSerializer):
    module_title = serializers.CharField(source="module.title", read_only=True)

    class Meta:
        model = ModuleCompletion
        fields = [
            "id", "enrollment", "module", "module_title",
            "completed_at", "time_spent_minutes", "quiz_score",
        ]
        read_only_fields = ["completed_at"]


class CourseEnrollmentListSerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(source="course.title", read_only=True)
    course_type = serializers.CharField(source="course.course_type", read_only=True)
    employee_name = serializers.CharField(source="employee.get_full_name", read_only=True)

    class Meta:
        model = CourseEnrollment
        fields = [
            "id", "course", "course_title", "course_type",
            "employee", "employee_name",
            "status", "progress_pct", "enrolled_at", "completed_at", "due_date",
            "rating",
        ]


class CourseEnrollmentDetailSerializer(serializers.ModelSerializer):
    course = CourseListSerializer(read_only=True)
    module_completions = ModuleCompletionSerializer(many=True, read_only=True)
    employee_name = serializers.CharField(source="employee.get_full_name", read_only=True)

    class Meta:
        model = CourseEnrollment
        fields = "__all__"


class CourseEnrollmentCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CourseEnrollment
        fields = ["course", "due_date"]

    def validate_course(self, course):
        employee = self.context["request"].user
        if CourseEnrollment.objects.filter(
            employee=employee,
            course=course,
            status__in=("enrolled", "in_progress", "completed"),
        ).exists():
            raise serializers.ValidationError(
                "You are already enrolled in or have completed this course."
            )
        return course

    def create(self, validated_data):
        employee = self.context["request"].user
        course = validated_data["course"]
        initial_status = "pending_approval" if course.requires_manager_approval else "enrolled"
        return CourseEnrollment.objects.create(
            employee=employee,
            organization=employee.organization,
            status=initial_status,
            **validated_data,
        )


class EnrollmentRatingSerializer(serializers.ModelSerializer):
    class Meta:
        model = CourseEnrollment
        fields = ["rating", "feedback"]

    def validate_rating(self, value):
        if not (1 <= value <= 5):
            raise serializers.ValidationError("Rating must be between 1 and 5.")
        return value


# ---------------------------------------------------------------------------
# Learning Paths
# ---------------------------------------------------------------------------


class LearningPathCourseSerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(source="course.title", read_only=True)
    course_type = serializers.CharField(source="course.course_type", read_only=True)
    course_duration = serializers.IntegerField(source="course.duration_minutes", read_only=True)

    class Meta:
        model = LearningPathCourse
        fields = [
            "id", "course", "course_title", "course_type",
            "course_duration", "order", "is_required",
        ]


class LearningPathListSerializer(serializers.ModelSerializer):
    course_count = serializers.IntegerField(source="path_courses.count", read_only=True)
    target_skills_names = serializers.SerializerMethodField()

    class Meta:
        model = LearningPath
        fields = [
            "id", "title", "description", "thumbnail_url",
            "estimated_hours", "is_active",
            "course_count", "target_skills_names", "created_at",
        ]

    def get_target_skills_names(self, obj):
        return list(obj.target_skills.values_list("name", flat=True))


class LearningPathDetailSerializer(serializers.ModelSerializer):
    path_courses = LearningPathCourseSerializer(many=True, read_only=True)
    target_skills = SkillListSerializer(many=True, read_only=True)

    class Meta:
        model = LearningPath
        fields = "__all__"


class LearningPathWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = LearningPath
        fields = [
            "title", "description", "target_skills",
            "thumbnail_url", "estimated_hours", "is_active",
        ]


class LearningPathEnrollmentSerializer(serializers.ModelSerializer):
    path_title = serializers.CharField(source="learning_path.title", read_only=True)
    employee_name = serializers.CharField(source="employee.get_full_name", read_only=True)

    class Meta:
        model = LearningPathEnrollment
        fields = [
            "id", "learning_path", "path_title",
            "employee", "employee_name",
            "progress_pct", "started_at", "completed_at", "is_completed",
        ]


# ---------------------------------------------------------------------------
# Certifications
# ---------------------------------------------------------------------------


class CertificationSerializer(serializers.ModelSerializer):
    validates_skills_names = serializers.SerializerMethodField()

    class Meta:
        model = Certification
        fields = [
            "id", "name", "issuing_body", "description",
            "validity_period_months", "renewal_notice_days",
            "validates_skills", "validates_skills_names", "is_active",
        ]

    def get_validates_skills_names(self, obj):
        return list(obj.validates_skills.values_list("name", flat=True))


class EmployeeCertificationSerializer(serializers.ModelSerializer):
    certification_name = serializers.CharField(source="certification.name", read_only=True)
    issuing_body = serializers.CharField(source="certification.issuing_body", read_only=True)
    employee_name = serializers.CharField(source="employee.get_full_name", read_only=True)
    days_until_expiry = serializers.SerializerMethodField()

    class Meta:
        model = EmployeeCertification
        fields = [
            "id", "employee", "employee_name", "certification", "certification_name",
            "issuing_body", "status", "issued_date", "expiry_date",
            "credential_id", "credential_url", "certificate_file_url",
            "days_until_expiry",
        ]
        read_only_fields = ["status"]

    def get_days_until_expiry(self, obj):
        if obj.expiry_date:
            from django.utils import timezone
            delta = obj.expiry_date - timezone.now().date()
            return delta.days
        return None


class EmployeeCertificationWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmployeeCertification
        fields = [
            "certification", "issued_date", "expiry_date",
            "credential_id", "credential_url", "certificate_file_url",
        ]


# ---------------------------------------------------------------------------
# Learning Budget
# ---------------------------------------------------------------------------


class LearningBudgetSerializer(serializers.ModelSerializer):
    spent_amount = serializers.DecimalField(
        max_digits=12, decimal_places=2, read_only=True
    )
    remaining_amount = serializers.DecimalField(
        max_digits=12, decimal_places=2, read_only=True
    )
    utilization_pct = serializers.FloatField(read_only=True)
    employee_name = serializers.CharField(source="employee.get_full_name", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)

    class Meta:
        model = LearningBudget
        fields = [
            "id", "scope", "year", "employee", "employee_name",
            "department", "department_name",
            "total_amount", "currency", "notes",
            "spent_amount", "remaining_amount", "utilization_pct",
        ]


class LearningBudgetWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = LearningBudget
        fields = [
            "scope", "year", "employee", "department",
            "total_amount", "currency", "notes",
        ]

    def validate(self, attrs):
        scope = attrs.get("scope")
        if scope == "employee" and not attrs.get("employee"):
            raise serializers.ValidationError("employee is required for employee-scoped budgets.")
        if scope == "department" and not attrs.get("department"):
            raise serializers.ValidationError("department is required for department-scoped budgets.")
        return attrs


class LearningBudgetExpenseSerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(source="course.title", read_only=True)
    employee_name = serializers.CharField(source="employee.get_full_name", read_only=True)
    approved_by_name = serializers.CharField(source="approved_by.get_full_name", read_only=True)

    class Meta:
        model = LearningBudgetExpense
        fields = [
            "id", "employee", "employee_name", "course", "course_title",
            "amount", "status",
            "approved_by", "approved_by_name", "approved_at",
            "rejection_reason", "receipt_url", "notes",
            "created_at",
        ]
        read_only_fields = ["approved_by", "approved_at"]


class LearningBudgetExpenseWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = LearningBudgetExpense
        fields = ["course", "amount", "receipt_url", "notes"]

    def create(self, validated_data):
        validated_data["employee"] = self.context["request"].user
        return super().create(validated_data)
