import django_filters

from .models import Goal, PerformanceReview, ReviewCycle


class ReviewCycleFilter(django_filters.FilterSet):
    status = django_filters.ChoiceFilter(choices=[
        ("draft", "Draft"),
        ("self_review", "Self Review"),
        ("manager_review", "Manager Review"),
        ("peer_review", "Peer Review"),
        ("calibration", "Calibration"),
        ("results_shared", "Results Shared"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ])
    cycle_start_after = django_filters.DateFilter(field_name="cycle_start", lookup_expr="gte")
    cycle_start_before = django_filters.DateFilter(field_name="cycle_start", lookup_expr="lte")

    class Meta:
        model = ReviewCycle
        fields = ["status", "cycle_type"]


class GoalFilter(django_filters.FilterSet):
    due_before = django_filters.DateFilter(field_name="due_date", lookup_expr="lte")
    due_after = django_filters.DateFilter(field_name="due_date", lookup_expr="gte")

    class Meta:
        model = Goal
        fields = ["status", "goal_type", "visibility", "cycle", "employee"]
