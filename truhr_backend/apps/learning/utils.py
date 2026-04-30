"""
Business logic for Learning & Development.
"""
from __future__ import annotations


def get_skill_gaps(employee_user, top_n: int = 10) -> list[dict]:
    """
    Returns the employee's skills where target_level > current_level,
    sorted by gap size descending.
    """
    from .models import EmployeeSkill

    employee_skills = EmployeeSkill.objects.filter(
        employee=employee_user,
        target_level__isnull=False,
    ).select_related("skill__category")

    gaps = []
    for es in employee_skills:
        gap = es.skill_gap
        if gap and gap > 0:
            gaps.append({
                "skill_id": str(es.skill_id),
                "skill_name": es.skill.name,
                "category": es.skill.category.name,
                "current_level": es.current_level,
                "target_level": es.target_level,
                "gap": gap,
            })

    gaps.sort(key=lambda x: x["gap"], reverse=True)
    return gaps[:top_n]


def get_recommended_courses(employee_user, limit: int = 10) -> list:
    """
    Returns courses relevant to the employee's skill gaps that they are not yet
    enrolled in. Matching is done by skills_taught intersection with gap skills.

    Phase 4: will use pgvector similarity search instead.
    """
    from .models import Course, CourseEnrollment, EmployeeSkill

    # Get skill IDs with gaps
    gap_skill_ids = EmployeeSkill.objects.filter(
        employee=employee_user,
        target_level__isnull=False,
    ).values_list("skill_id", flat=True)

    # Get courses teaching those skills, excluding already enrolled
    enrolled_course_ids = CourseEnrollment.objects.filter(
        employee=employee_user,
        status__in=("enrolled", "in_progress", "completed"),
    ).values_list("course_id", flat=True)

    courses = Course.objects.filter(
        organization=employee_user.organization,
        status="published",
        skills_taught__in=gap_skill_ids,
    ).exclude(
        id__in=enrolled_course_ids,
    ).distinct().order_by("-created_at")[:limit]

    return list(courses)


def calculate_learning_path_progress(path_enrollment) -> float:
    """
    Calculates the overall % completion of a learning path based on
    individual course enrollments.
    """
    from .models import CourseEnrollment, LearningPathCourse

    path_courses = LearningPathCourse.objects.filter(
        learning_path=path_enrollment.learning_path,
        is_required=True,
    ).values_list("course_id", flat=True)

    total = len(list(path_courses))
    if total == 0:
        return 100.0

    completed = CourseEnrollment.objects.filter(
        employee=path_enrollment.employee,
        course_id__in=path_courses,
        status="completed",
    ).count()

    return round((completed / total) * 100, 1)


def get_team_skill_heatmap(manager_user) -> list[dict]:
    """
    Returns a skill × employee matrix for the manager's team.
    Used to render the TeamSkillHeatmap component.
    """
    from django.db.models import Avg
    from .models import EmployeeSkill, Skill

    # Get direct reports
    from apps.employees.models import EmployeeProfile
    team_ids = EmployeeProfile.objects.filter(
        reports_to=manager_user,
    ).values_list("user_id", flat=True)

    skills = Skill.objects.filter(
        organization=manager_user.organization,
        is_active=True,
    ).prefetch_related("employee_proficiencies")

    result = []
    for skill in skills:
        team_skills = skill.employee_proficiencies.filter(employee_id__in=team_ids)
        result.append({
            "skill_id": str(skill.id),
            "skill_name": skill.name,
            "category": skill.category.name if hasattr(skill, "category") else "",
            "avg_level": float(
                team_skills.aggregate(avg=Avg("current_level"))["avg"] or 0
            ),
            "employee_levels": list(
                team_skills.values("employee_id", "current_level")
            ),
        })

    return result
