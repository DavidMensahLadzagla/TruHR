from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.permissions import IsSuperAdmin

from .models import Organization
from .serializers import (
    OrganizationBrandingSerializer,
    OrganizationPublicSerializer,
    OrganizationSerializer,
)


class CurrentOrganizationView(generics.RetrieveUpdateAPIView):
    """GET/PATCH the current user's organization."""

    serializer_class = OrganizationSerializer

    def get_object(self):
        return self.request.user.organization

    def get_permissions(self):
        if self.request.method == "PATCH":
            return [permissions.IsAuthenticated(), IsSuperAdmin()]
        return [permissions.IsAuthenticated()]


class OrganizationBrandingView(generics.UpdateAPIView):
    """PATCH organization branding (logo, colors)."""

    serializer_class = OrganizationBrandingSerializer
    permission_classes = [permissions.IsAuthenticated, IsSuperAdmin]

    def get_object(self):
        return self.request.user.organization


class OrganizationLookupView(APIView):
    """Public endpoint to validate an org code during signup."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def get(self, request, code):
        try:
            org = Organization.objects.get(code=code.upper(), is_active=True)
            return Response(OrganizationPublicSerializer(org).data)
        except Organization.DoesNotExist:
            return Response(
                {"error": True, "detail": "Organization not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
