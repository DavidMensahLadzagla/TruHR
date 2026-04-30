from rest_framework import serializers

from apps.accounts.serializers import UserListSerializer
from apps.departments.serializers import DepartmentSerializer, LocationSerializer, PositionSerializer

from .models import Document, EmergencyContact, EmployeeProfile, EmploymentHistory


class EmergencyContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmergencyContact
        fields = [
            "id",
            "name",
            "relationship",
            "phone_number",
            "email",
            "is_primary",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class EmploymentHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = EmploymentHistory
        fields = [
            "id",
            "change_type",
            "effective_date",
            "description",
            "previous_department",
            "new_department",
            "previous_position",
            "new_position",
            "previous_manager",
            "new_manager",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class DocumentSerializer(serializers.ModelSerializer):
    uploaded_by_name = serializers.CharField(source="uploaded_by.full_name", read_only=True)

    class Meta:
        model = Document
        fields = [
            "id",
            "name",
            "category",
            "description",
            "file_url",
            "file_name",
            "file_size",
            "mime_type",
            "storage_path",
            "expiry_date",
            "uploaded_by",
            "uploaded_by_name",
            "created_at",
        ]
        read_only_fields = ["id", "uploaded_by", "created_at"]


class EmployeeProfileSerializer(serializers.ModelSerializer):
    """Full employee profile serializer."""

    user_detail = UserListSerializer(source="user", read_only=True)
    department_detail = DepartmentSerializer(source="department", read_only=True)
    position_detail = PositionSerializer(source="position", read_only=True)
    location_detail = LocationSerializer(source="location", read_only=True)
    reports_to_detail = UserListSerializer(source="reports_to", read_only=True)
    emergency_contacts = EmergencyContactSerializer(many=True, read_only=True)

    class Meta:
        model = EmployeeProfile
        fields = [
            "id",
            "user",
            "user_detail",
            "employee_id",
            # Personal
            "date_of_birth",
            "gender",
            "marital_status",
            "nationality",
            "phone_number",
            "personal_email",
            # Address
            "address_line1",
            "address_line2",
            "city",
            "state_province",
            "country",
            "postal_code",
            # Employment
            "department",
            "department_detail",
            "position",
            "position_detail",
            "location",
            "location_detail",
            "reports_to",
            "reports_to_detail",
            "employment_status",
            "employment_type",
            "hire_date",
            "probation_end_date",
            "termination_date",
            # Profile
            "avatar_url",
            "custom_fields",
            # Relations
            "emergency_contacts",
            # Timestamps
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class EmployeeListSerializer(serializers.ModelSerializer):
    """Lightweight employee serializer for list views."""

    first_name = serializers.CharField(source="user.first_name", read_only=True)
    last_name = serializers.CharField(source="user.last_name", read_only=True)
    email = serializers.CharField(source="user.email", read_only=True)
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True, default="")
    position_title = serializers.SerializerMethodField()

    class Meta:
        model = EmployeeProfile
        fields = [
            "id",
            "user",
            "employee_id",
            "first_name",
            "last_name",
            "email",
            "full_name",
            "department",
            "department_name",
            "position_title",
            "employment_status",
            "employment_type",
            "avatar_url",
            "hire_date",
        ]

    def get_position_title(self, obj):
        if obj.position and obj.position.title:
            return obj.position.title.title
        return ""


class OrgChartSerializer(serializers.ModelSerializer):
    """Serializer for org chart visualization."""

    first_name = serializers.CharField(source="user.first_name", read_only=True)
    last_name = serializers.CharField(source="user.last_name", read_only=True)
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    email = serializers.CharField(source="user.email", read_only=True)
    department_name = serializers.CharField(source="department.name", read_only=True, default="")
    position_title = serializers.SerializerMethodField()
    direct_reports = serializers.SerializerMethodField()

    class Meta:
        model = EmployeeProfile
        fields = [
            "id",
            "user",
            "full_name",
            "first_name",
            "last_name",
            "email",
            "avatar_url",
            "department_name",
            "position_title",
            "reports_to",
            "direct_reports",
        ]

    def get_position_title(self, obj):
        if obj.position and obj.position.title:
            return obj.position.title.title
        return ""

    def get_direct_reports(self, obj):
        reports = EmployeeProfile.objects.filter(
            reports_to=obj.user,
            employment_status="active",
            organization=obj.organization,
        ).select_related("user", "department", "position__title")
        return OrgChartSerializer(reports, many=True).data
