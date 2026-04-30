class TenantQuerySetMixin:
    """
    Mixin for DRF views that automatically:
    1. Filters querysets by the requesting user's organization
    2. Sets organization_id on create
    """

    def get_queryset(self):
        qs = super().get_queryset()
        if hasattr(self.request, "user") and self.request.user.is_authenticated:
            return qs.filter(organization=self.request.user.organization)
        return qs.none()

    def perform_create(self, serializer):
        serializer.save(organization=self.request.user.organization)
