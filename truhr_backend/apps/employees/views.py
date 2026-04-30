from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from core.mixins import TenantQuerySetMixin
from core.permissions import IsHRAdmin

from .models import Document, EmergencyContact, EmployeeProfile, EmploymentHistory
from .serializers import (
    DocumentSerializer,
    EmergencyContactSerializer,
    EmployeeListSerializer,
    EmployeeProfileSerializer,
    EmploymentHistorySerializer,
    OrgChartSerializer,
)


class EmployeeListCreateView(TenantQuerySetMixin, generics.ListCreateAPIView):
    """List all employees or create a new one."""

    queryset = EmployeeProfile.objects.select_related(
        "user", "department", "position__title", "location"
    ).all()
    filterset_fields = [
        "employment_status",
        "employment_type",
        "department",
        "location",
    ]
    search_fields = [
        "user__first_name",
        "user__last_name",
        "user__email",
        "employee_id",
    ]
    ordering_fields = [
        "user__first_name",
        "user__last_name",
        "hire_date",
        "created_at",
    ]

    def get_serializer_class(self):
        if self.request.method == "GET":
            return EmployeeListSerializer
        return EmployeeProfileSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]


class EmployeeDetailView(TenantQuerySetMixin, generics.RetrieveUpdateAPIView):
    """GET/PATCH a specific employee profile."""

    queryset = EmployeeProfile.objects.select_related(
        "user", "department", "position__title", "location", "reports_to"
    ).prefetch_related("emergency_contacts").all()
    serializer_class = EmployeeProfileSerializer

    def get_permissions(self):
        if self.request.method == "PATCH":
            return [permissions.IsAuthenticated(), IsHRAdmin()]
        return [permissions.IsAuthenticated()]


class EmployeeSearchView(APIView):
    """Full-text search across employees using PostgreSQL search."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        query = request.query_params.get("q", "").strip()
        if not query:
            return Response([])

        org = request.user.organization
        search_query = SearchQuery(query, search_type="websearch")
        vector = SearchVector("user__first_name", "user__last_name", "user__email", "employee_id")

        results = (
            EmployeeProfile.objects.filter(organization=org)
            .annotate(rank=SearchRank(vector, search_query))
            .filter(rank__gt=0.01)
            .order_by("-rank")
            .select_related("user", "department", "position__title")[:20]
        )

        serializer = EmployeeListSerializer(results, many=True)
        return Response(serializer.data)


class OrgChartView(APIView):
    """Returns org chart data starting from top-level employees (no reports_to)."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        org = request.user.organization
        top_level = EmployeeProfile.objects.filter(
            organization=org,
            reports_to__isnull=True,
            employment_status="active",
        ).select_related("user", "department", "position__title")

        serializer = OrgChartSerializer(top_level, many=True)
        return Response(serializer.data)


# --- Emergency Contacts ---


class EmergencyContactListCreateView(generics.ListCreateAPIView):
    """List/create emergency contacts for an employee."""

    serializer_class = EmergencyContactSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return EmergencyContact.objects.filter(
            employee__id=self.kwargs["employee_pk"],
            employee__organization=self.request.user.organization,
        )

    def perform_create(self, serializer):
        employee = EmployeeProfile.objects.get(
            id=self.kwargs["employee_pk"],
            organization=self.request.user.organization,
        )
        serializer.save(employee=employee, organization=self.request.user.organization)


class EmergencyContactDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET/PATCH/DELETE an emergency contact."""

    serializer_class = EmergencyContactSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return EmergencyContact.objects.filter(
            employee__id=self.kwargs["employee_pk"],
            employee__organization=self.request.user.organization,
        )


# --- Employment History ---


class EmploymentHistoryListCreateView(generics.ListCreateAPIView):
    """List/create employment history for an employee."""

    serializer_class = EmploymentHistorySerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def get_queryset(self):
        return EmploymentHistory.objects.filter(
            employee__id=self.kwargs["employee_pk"],
            employee__organization=self.request.user.organization,
        )

    def perform_create(self, serializer):
        employee = EmployeeProfile.objects.get(
            id=self.kwargs["employee_pk"],
            organization=self.request.user.organization,
        )
        serializer.save(employee=employee, organization=self.request.user.organization)


class EmploymentHistoryDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET/PATCH/DELETE an employment history record."""

    serializer_class = EmploymentHistorySerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def get_queryset(self):
        return EmploymentHistory.objects.filter(
            employee__id=self.kwargs["employee_pk"],
            employee__organization=self.request.user.organization,
        )


# --- Documents ---


class DocumentListCreateView(generics.ListCreateAPIView):
    """List/create documents for an employee."""

    serializer_class = DocumentSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["category"]

    def get_queryset(self):
        return Document.objects.filter(
            employee__id=self.kwargs["employee_pk"],
            employee__organization=self.request.user.organization,
        )

    def perform_create(self, serializer):
        employee = EmployeeProfile.objects.get(
            id=self.kwargs["employee_pk"],
            organization=self.request.user.organization,
        )
        serializer.save(
            employee=employee,
            organization=self.request.user.organization,
            uploaded_by=self.request.user,
        )


class DocumentDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET/PATCH/DELETE a document."""

    serializer_class = DocumentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Document.objects.filter(
            employee__id=self.kwargs["employee_pk"],
            employee__organization=self.request.user.organization,
        )
