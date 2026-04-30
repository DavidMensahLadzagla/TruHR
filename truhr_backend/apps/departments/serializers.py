from rest_framework import serializers

from apps.accounts.serializers import UserListSerializer

from .models import CostCenter, Department, JobTitle, Location, Position, Team


class DepartmentSerializer(serializers.ModelSerializer):
    """Flat department serializer."""

    head_detail = UserListSerializer(source="head", read_only=True)
    children_count = serializers.SerializerMethodField()
    employee_count = serializers.SerializerMethodField()

    class Meta:
        model = Department
        fields = [
            "id",
            "name",
            "code",
            "description",
            "parent",
            "head",
            "head_detail",
            "is_active",
            "children_count",
            "employee_count",
            "level",
            "tree_id",
            "lft",
            "rght",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "level", "tree_id", "lft", "rght", "created_at", "updated_at"]

    def get_children_count(self, obj):
        return obj.get_children().count()

    def get_employee_count(self, obj):
        return obj.employees.filter(employment_status="active").count()


class DepartmentTreeSerializer(serializers.ModelSerializer):
    """Recursive department tree serializer."""

    children = serializers.SerializerMethodField()
    head_detail = UserListSerializer(source="head", read_only=True)

    class Meta:
        model = Department
        fields = [
            "id",
            "name",
            "code",
            "description",
            "head",
            "head_detail",
            "is_active",
            "children",
        ]

    def get_children(self, obj):
        children = obj.get_children().filter(is_active=True)
        return DepartmentTreeSerializer(children, many=True).data


class LocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Location
        fields = [
            "id",
            "name",
            "address_line1",
            "address_line2",
            "city",
            "state_province",
            "country",
            "postal_code",
            "timezone",
            "is_headquarters",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class JobTitleSerializer(serializers.ModelSerializer):
    class Meta:
        model = JobTitle
        fields = [
            "id",
            "title",
            "description",
            "level",
            "job_family",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class CostCenterSerializer(serializers.ModelSerializer):
    class Meta:
        model = CostCenter
        fields = ["id", "code", "name", "description", "is_active", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class PositionSerializer(serializers.ModelSerializer):
    title_detail = JobTitleSerializer(source="title", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True)

    class Meta:
        model = Position
        fields = [
            "id",
            "title",
            "title_detail",
            "department",
            "department_name",
            "location",
            "cost_center",
            "is_filled",
            "is_active",
            "headcount",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class TeamSerializer(serializers.ModelSerializer):
    lead_detail = UserListSerializer(source="lead", read_only=True)
    members_detail = UserListSerializer(source="members", many=True, read_only=True)
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = Team
        fields = [
            "id",
            "name",
            "description",
            "department",
            "lead",
            "lead_detail",
            "members",
            "members_detail",
            "member_count",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_member_count(self, obj):
        return obj.members.count()


class TeamMemberSerializer(serializers.Serializer):
    """Serializer for adding/removing team members."""

    user_ids = serializers.ListField(child=serializers.UUIDField())
