import logging

import jwt
from django.conf import settings

logger = logging.getLogger(__name__)


class SupabaseAuthMiddleware:
    """
    Django middleware that attaches Supabase JWT payload to the request.
    This runs before DRF authentication and makes the raw payload
    available at request.supabase_user for non-DRF views.

    DRF views should rely on SupabaseTokenAuthentication instead.
    """

    EXEMPT_PATHS = ["/api/internal/", "/admin/", "/health/"]

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Skip exempt paths
        if any(request.path.startswith(path) for path in self.EXEMPT_PATHS):
            return self.get_response(request)

        auth_header = request.META.get("HTTP_AUTHORIZATION", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
            try:
                payload = jwt.decode(
                    token,
                    settings.SUPABASE_JWT_SECRET,
                    algorithms=["HS256"],
                    audience="authenticated",
                )
                request.supabase_user = payload
            except jwt.InvalidTokenError:
                request.supabase_user = None
        else:
            request.supabase_user = None

        return self.get_response(request)
