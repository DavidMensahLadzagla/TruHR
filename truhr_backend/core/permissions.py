from rest_framework.permissions import BasePermission


class IsSuperAdmin(BasePermission):
    """Only super_admin role."""

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated and request.user.role == "super_admin"
        )


class IsHRAdmin(BasePermission):
    """super_admin or hr_admin roles."""

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and request.user.role in ("super_admin", "hr_admin")
        )


class IsManager(BasePermission):
    """super_admin, hr_admin, or manager roles."""

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and request.user.role in ("super_admin", "hr_admin", "manager")
        )


class IsOwnerOrHRAdmin(BasePermission):
    """
    Object-level permission: user can access own data,
    HR admins and super admins can access all within the org.
    """

    def has_object_permission(self, request, view, obj):
        if request.user.role in ("super_admin", "hr_admin"):
            return True
        # Check if the object has a 'user' FK or is the user itself
        obj_user = getattr(obj, "user", None)
        if obj_user is not None:
            return obj_user == request.user
        return obj == request.user


class IsSameOrganization(BasePermission):
    """Ensures the object belongs to the requesting user's organization."""

    def has_object_permission(self, request, view, obj):
        obj_org = getattr(obj, "organization_id", None)
        if obj_org is None:
            return True
        return obj_org == request.user.organization_id
