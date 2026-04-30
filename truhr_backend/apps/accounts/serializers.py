from rest_framework import serializers

from apps.organizations.serializers import OrganizationSerializer

from .models import User


class UserSerializer(serializers.ModelSerializer):
    """Full user serializer for admin views."""

    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "supabase_uid",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "organization",
            "role",
            "is_active",
            "mfa_enabled",
            "last_login_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "supabase_uid",
            "email",
            "organization",
            "created_at",
            "updated_at",
            "last_login_at",
        ]


class UserListSerializer(serializers.ModelSerializer):
    """Lightweight user serializer for dropdowns and lists."""

    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name", "full_name", "role", "is_active"]


class MeSerializer(serializers.ModelSerializer):
    """Current user profile with nested organization details."""

    full_name = serializers.CharField(read_only=True)
    organization = OrganizationSerializer(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "supabase_uid",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "organization",
            "role",
            "is_active",
            "mfa_enabled",
            "last_login_at",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "supabase_uid",
            "email",
            "organization",
            "role",
            "is_active",
            "created_at",
            "last_login_at",
        ]


class UserSyncSerializer(serializers.Serializer):
    """Serializer for the internal user sync endpoint (webhook from Supabase)."""

    supabase_uid = serializers.UUIDField()
    email = serializers.EmailField()
    first_name = serializers.CharField(max_length=150, required=False, default="")
    last_name = serializers.CharField(max_length=150, required=False, default="")
    org_code = serializers.CharField(max_length=20)
    role = serializers.ChoiceField(
        choices=User.ROLE_CHOICES, required=False, default="employee"
    )
