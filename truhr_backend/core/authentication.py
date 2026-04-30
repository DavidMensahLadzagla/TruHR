import logging

import jwt
from django.conf import settings
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

logger = logging.getLogger(__name__)


class SupabaseTokenAuthentication(BaseAuthentication):
    """
    DRF authentication class that verifies Supabase-issued JWTs.
    Extracts the Bearer token from the Authorization header,
    decodes it using the Supabase JWT secret, and returns the
    corresponding Django User.
    """

    keyword = "Bearer"

    def authenticate(self, request):
        auth_header = request.META.get("HTTP_AUTHORIZATION", "")
        if not auth_header.startswith(f"{self.keyword} "):
            return None

        token = auth_header[len(self.keyword) + 1 :]
        if not token:
            return None

        try:
            payload = jwt.decode(
                token,
                settings.SUPABASE_JWT_SECRET,
                algorithms=["HS256"],
                audience="authenticated",
            )
        except jwt.ExpiredSignatureError:
            raise AuthenticationFailed("Token has expired.")
        except jwt.InvalidTokenError as e:
            raise AuthenticationFailed(f"Invalid token: {e}")

        supabase_uid = payload.get("sub")
        if not supabase_uid:
            raise AuthenticationFailed("Token missing 'sub' claim.")

        # Lazy import to avoid circular imports
        from apps.accounts.models import User

        try:
            user = User.objects.select_related("organization").get(
                supabase_uid=supabase_uid
            )
        except User.DoesNotExist:
            # Auto-create user from JWT claims (fallback sync)
            user = self._create_user_from_jwt(payload)

        if not user.is_active:
            raise AuthenticationFailed("User account is deactivated.")

        # Attach the raw JWT payload for convenience
        request.supabase_user = payload
        return (user, token)

    def _create_user_from_jwt(self, payload):
        """Create a Django user from Supabase JWT claims (fallback sync path)."""
        from apps.accounts.models import User
        from apps.organizations.models import Organization

        supabase_uid = payload["sub"]
        email = payload.get("email", "")
        user_metadata = payload.get("user_metadata", {})

        org_code = user_metadata.get("org_code", "")
        if not org_code:
            raise AuthenticationFailed(
                "No organization code in user metadata. "
                "Please sign up through the proper flow."
            )

        try:
            organization = Organization.objects.get(code=org_code, is_active=True)
        except Organization.DoesNotExist:
            raise AuthenticationFailed(f"Organization with code '{org_code}' not found.")

        user, created = User.objects.get_or_create(
            supabase_uid=supabase_uid,
            defaults={
                "email": email,
                "first_name": user_metadata.get("first_name", ""),
                "last_name": user_metadata.get("last_name", ""),
                "organization": organization,
                "role": "employee",
            },
        )

        if created:
            logger.info(
                "Auto-created Django user for supabase_uid=%s (fallback sync)",
                supabase_uid,
            )

        return user
