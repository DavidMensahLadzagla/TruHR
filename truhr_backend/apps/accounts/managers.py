import uuid

from django.contrib.auth.models import BaseUserManager


class UserManager(BaseUserManager):
    """Custom manager for the User model that uses email as the identifier."""

    def create_user(self, email, organization, **extra_fields):
        if not email:
            raise ValueError("The Email field must be set")
        email = self.normalize_email(email)
        extra_fields.setdefault("supabase_uid", uuid.uuid4())
        user = self.model(email=email, organization=organization, **extra_fields)
        # Password is unused (auth via Supabase JWT) but set unusable for safety
        user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", "super_admin")

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        # For Django admin superuser, we need an org. Create a default one if needed.
        from apps.organizations.models import Organization

        org, _ = Organization.objects.get_or_create(
            code="ADMIN",
            defaults={
                "name": "System Administration",
                "slug": "system-admin",
            },
        )
        extra_fields.setdefault("organization", org)
        extra_fields.setdefault("first_name", "Admin")
        extra_fields.setdefault("last_name", "User")

        user = self.create_user(email, **extra_fields)
        # Set a usable password for Django admin login
        if "password" in extra_fields:
            user.set_password(extra_fields["password"])
            user.save(using=self._db)
        return user
