from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.mixins import TenantQuerySetMixin
from core.permissions import IsHRAdmin

from .models import CostCenter, Department, JobTitle, Location, Position, Team
from .serializers import (
    CostCenterSerializer,
    DepartmentSerializer,
    DepartmentTreeSerializer,
    JobTitleSerializer,
    LocationSerializer,
    PositionSerializer,
    TeamMemberSerializer,
    TeamSerializer,
)


# --- Departments ---


class DepartmentListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = Department.objects.select_related("head").all()
    serializer_class = DepartmentSerializer
    filterset_fields = ["is_active", "parent"]
    search_fields = ["name", "code"]
    ordering_fields = ["name", "code", "created_at"]

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]


class DepartmentDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = Department.objects.select_related("head").all()
    serializer_class = DepartmentSerializer

    def get_permissions(self):
        if self.request.method in ("PATCH", "PUT", "DELETE"):
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]

    def perform_destroy(self, instance):
        # Soft delete
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])


class DepartmentTreeView(TenantQuerySetMixin, generics.ListAPIView):
    """Returns the full department tree (root nodes with nested children)."""

    serializer_class = DepartmentTreeSerializer

    def get_queryset(self):
        qs = Department.objects.filter(
            organization=self.request.user.organization,
            parent__isnull=True,
            is_active=True,
        )
        return qs


# --- Locations ---


class LocationListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = Location.objects.all()
    serializer_class = LocationSerializer
    filterset_fields = ["is_active", "country", "is_headquarters"]
    search_fields = ["name", "city"]

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]


class LocationDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = Location.objects.all()
    serializer_class = LocationSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])


# --- Job Titles ---


class JobTitleListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = JobTitle.objects.all()
    serializer_class = JobTitleSerializer
    filterset_fields = ["is_active", "level", "job_family"]
    search_fields = ["title"]

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]


class JobTitleDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = JobTitle.objects.all()
    serializer_class = JobTitleSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])


# --- Cost Centers ---


class CostCenterListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = CostCenter.objects.all()
    serializer_class = CostCenterSerializer
    filterset_fields = ["is_active"]
    search_fields = ["code", "name"]

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]


class CostCenterDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = CostCenter.objects.all()
    serializer_class = CostCenterSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])


# --- Positions ---


class PositionListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = Position.objects.select_related("title", "department", "location").all()
    serializer_class = PositionSerializer
    filterset_fields = ["is_active", "is_filled", "department"]
    search_fields = ["title__title"]

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]


class PositionDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = Position.objects.select_related("title", "department", "location").all()
    serializer_class = PositionSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])


# --- Teams ---


class TeamListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    queryset = Team.objects.select_related("lead", "department").prefetch_related("members").all()
    serializer_class = TeamSerializer
    filterset_fields = ["is_active", "department"]
    search_fields = ["name"]

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]


class TeamDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = Team.objects.select_related("lead", "department").prefetch_related("members").all()
    serializer_class = TeamSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active", "updated_at"])


class TeamAddMembersView(APIView):
    """POST to add members to a team."""

    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def post(self, request, pk):
        try:
            team = Team.objects.get(pk=pk, organization=request.user.organization)
        except Team.DoesNotExist:
            return Response(
                {"error": True, "detail": "Team not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = TeamMemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        from apps.accounts.models import User

        users = User.objects.filter(
            id__in=serializer.validated_data["user_ids"],
            organization=request.user.organization,
        )
        team.members.add(*users)
        return Response(TeamSerializer(team).data)


class TeamRemoveMembersView(APIView):
    """POST to remove members from a team."""

    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def post(self, request, pk):
        try:
            team = Team.objects.get(pk=pk, organization=request.user.organization)
        except Team.DoesNotExist:
            return Response(
                {"error": True, "detail": "Team not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = TeamMemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        team.members.remove(*serializer.validated_data["user_ids"])
        return Response(TeamSerializer(team).data)
