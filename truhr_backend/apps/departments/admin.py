from django.contrib import admin
from mptt.admin import DraggableMPTTAdmin

from .models import CostCenter, Department, JobTitle, Location, Position, Team


@admin.register(Department)
class DepartmentAdmin(DraggableMPTTAdmin):
    list_display = ("tree_actions", "indented_title", "code", "head", "organization", "is_active")
    list_display_links = ("indented_title",)
    list_filter = ("organization", "is_active")
    search_fields = ("name", "code")


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "country", "is_headquarters", "is_active")
    list_filter = ("country", "is_headquarters", "is_active")
    search_fields = ("name", "city")


@admin.register(JobTitle)
class JobTitleAdmin(admin.ModelAdmin):
    list_display = ("title", "level", "job_family", "is_active")
    list_filter = ("level", "job_family", "is_active")
    search_fields = ("title",)


@admin.register(CostCenter)
class CostCenterAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "is_active")
    search_fields = ("code", "name")


@admin.register(Position)
class PositionAdmin(admin.ModelAdmin):
    list_display = ("title", "department", "location", "is_filled", "is_active")
    list_filter = ("is_filled", "is_active", "department")


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("name", "department", "lead", "is_active")
    list_filter = ("is_active", "department")
    search_fields = ("name",)
    filter_horizontal = ("members",)
