from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("email", "first_name", "last_name", "organization", "role", "is_active")
    list_filter = ("role", "is_active", "organization")
    search_fields = ("email", "first_name", "last_name")
    ordering = ("email",)
    readonly_fields = ("id", "supabase_uid", "created_at", "updated_at", "last_login_at")

    fieldsets = (
        (None, {"fields": ("email", "supabase_uid")}),
        ("Personal Info", {"fields": ("first_name", "last_name")}),
        ("Organization", {"fields": ("organization", "role")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "mfa_enabled")}),
        ("Timestamps", {"fields": ("created_at", "updated_at", "last_login_at")}),
    )

    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("email", "first_name", "last_name", "organization", "role"),
        }),
    )
