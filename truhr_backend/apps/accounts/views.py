import logging

from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.permissions import IsHRAdmin, IsSuperAdmin

from .models import User
from .serializers import MeSerializer, UserListSerializer, UserSerializer, UserSyncSerializer

logger = logging.getLogger(__name__)


class MeView(generics.RetrieveUpdateAPIView):
    """GET/PATCH the current authenticated user's profile."""

    serializer_class = MeSerializer

    def get_object(self):
        user = self.request.user
        # Update last login timestamp
        if not user.last_login_at or (
            timezone.now() - user.last_login_at
        ).total_seconds() > 300:
            User.objects.filter(pk=user.pk).update(last_login_at=timezone.now())
        return user


class UserListView(generics.ListAPIView):
    """List users in the current organization. HR Admin+ only."""

    serializer_class = UserListSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]
    filterset_fields = ["role", "is_active"]
    search_fields = ["email", "first_name", "last_name"]
    ordering_fields = ["first_name", "last_name", "email", "created_at"]

    def get_queryset(self):
        return User.objects.filter(organization=self.request.user.organization)


class UserDetailView(generics.RetrieveUpdateAPIView):
    """GET/PATCH a specific user. HR Admin+ only."""

    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated, IsHRAdmin]

    def get_queryset(self):
        return User.objects.filter(organization=self.request.user.organization)


class UserDeactivateView(APIView):
    """POST to deactivate a user. Super Admin only."""

    permission_classes = [permissions.IsAuthenticated, IsSuperAdmin]

    def post(self, request, pk):
        try:
            user = User.objects.get(
                pk=pk, organization=request.user.organization
            )
        except User.DoesNotExist:
            return Response(
                {"error": True, "detail": "User not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if user == request.user:
            return Response(
                {"error": True, "detail": "You cannot deactivate yourself."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user.is_active = False
        user.save(update_fields=["is_active", "updated_at"])
        return Response({"detail": "User deactivated successfully."})


class UserSyncView(APIView):
    """
    Internal endpoint called by Supabase Edge Function on auth.user.created.
    Authenticated via INTERNAL_API_KEY header (not JWT).
    """

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        from django.conf import settings

        # Verify internal API key
        api_key = request.META.get("HTTP_X_INTERNAL_API_KEY", "")
        if not api_key or api_key != settings.INTERNAL_API_KEY:
            return Response(
                {"error": True, "detail": "Unauthorized."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        serializer = UserSyncSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        from apps.organizations.models import Organization

        try:
            organization = Organization.objects.get(
                code=data["org_code"].upper(), is_active=True
            )
        except Organization.DoesNotExist:
            return Response(
                {"error": True, "detail": "Organization not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        user, created = User.objects.get_or_create(
            supabase_uid=data["supabase_uid"],
            defaults={
                "email": data["email"],
                "first_name": data.get("first_name", ""),
                "last_name": data.get("last_name", ""),
                "organization": organization,
                "role": data.get("role", "employee"),
            },
        )

        if created:
            logger.info("Created Django user for supabase_uid=%s via webhook", data["supabase_uid"])
            return Response(
                UserSerializer(user).data, status=status.HTTP_201_CREATED
            )
        else:
            logger.info("User already exists for supabase_uid=%s", data["supabase_uid"])
            return Response(UserSerializer(user).data, status=status.HTTP_200_OK)
