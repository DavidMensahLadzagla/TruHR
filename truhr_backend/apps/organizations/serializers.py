from rest_framework import serializers

from .models import Organization


class OrganizationSerializer(serializers.ModelSerializer):
    """Full organization details (for super admins)."""

    employee_count = serializers.SerializerMethodField()

    class Meta:
        model = Organization
        fields = [
            "id",
            "name",
            "slug",
            "code",
            "domain",
            "logo_url",
            "primary_color",
            "secondary_color",
            "timezone",
            "date_format",
            "fiscal_year_start_month",
            "default_currency",
            "country",
            "settings",
            "is_active",
            "subscription_plan",
            "max_employees",
            "employee_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "code", "slug", "created_at", "updated_at"]

    def get_employee_count(self, obj):
        return obj.users.filter(is_active=True).count()


class OrganizationBrandingSerializer(serializers.ModelSerializer):
    """Branding-only fields for updating org appearance."""

    class Meta:
        model = Organization
        fields = ["logo_url", "primary_color", "secondary_color", "name"]


class OrganizationPublicSerializer(serializers.ModelSerializer):
    """Minimal public info (for login page, org lookup)."""

    class Meta:
        model = Organization
        fields = ["name", "slug", "logo_url", "primary_color"]
