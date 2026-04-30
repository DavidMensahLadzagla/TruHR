from django.contrib import admin

from .models import Organization


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "slug", "subscription_plan", "is_active", "created_at")
    list_filter = ("subscription_plan", "is_active", "country")
    search_fields = ("name", "code", "slug")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("id", "created_at", "updated_at")
