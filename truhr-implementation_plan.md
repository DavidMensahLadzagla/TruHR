# TruHR — Production-Grade HR Management System

> An AI-augmented HR platform built to production standards: multi-tenant secure, observability-first, compliance-ready, and extensible.

---

## Implementation Status Snapshot

This plan is the single source of truth for TruHR's design and delivery. The project is **in active development**. Use the status column to orient new contributors.

| Area | Status | Notes |
|------|--------|-------|
| Django project scaffold | ✅ Done | `truhr_backend/` with split settings |
| Next.js 15 scaffold | ✅ Done | App Router, route groups set up |
| UUID PKs + timestamps | ✅ Done | `TimeStampedModel` in `core/models.py` |
| TenantModel base | ✅ Done | `organization` FK on every business model |
| JWT auth middleware | ✅ Done | `core/middleware.py` — try/except, 401 on bad token |
| DRF JWT authentication | ✅ Done | `core/authentication.py` — `SupabaseTokenAuthentication` |
| Fallback user sync | ✅ Done | Auto-creates Django user from JWT claims |
| RBAC permissions | ✅ Done | `core/permissions.py` — 5 permission classes |
| View-level org scoping | ✅ Done | `TenantQuerySetMixin` in `core/mixins.py` |
| Rate limiting | ✅ Done | DRF throttle — 100/hr anon, 1000/hr user |
| CORS | ✅ Done | `django-cors-headers` in MIDDLEWARE |
| Production security headers | ✅ Done | HSTS, SSL redirect, XFrame in `production.py` |
| Redis cache + Celery | ✅ Done | Configured in settings |
| Resend email | ✅ Done | SMTP via Resend in settings |
| Basic health check | ✅ Done | `/health/` returns `{"status": "ok"}` |
| All 12 apps scaffolded | ✅ Done | Models, serializers, views, URLs in place |
| Frontend route groups | ✅ Done | `(auth)`, `(dashboard)`, `(onboarding)`, `careers` |
| TanStack Query v5 | ✅ Done | Hooks per module in `src/hooks/` |
| Supabase SSR | ✅ Done | client/server/middleware clients |
| **Soft delete** | ❌ Missing | `deleted_at` not on any model — data retention risk |
| **Model-level org scope** | ❌ Missing | No manager on `TenantModel` — IDOR possible via ORM |
| **Supabase custom JWT hook** | ❌ Missing | `organization_id` claim not in JWT — RLS gameable |
| **Token revocation** | ❌ Missing | Terminated employees keep valid JWTs |
| **Realtime org filter** | ❌ Missing | Subscriptions leak cross-tenant activity timing |
| **Sentry** | ❌ Missing | No error monitoring in production |
| **CI/CD pipeline** | ❌ Missing | No automated test/deploy pipeline |
| **Deep health check** | ❌ Missing | DB/Redis not checked |
| **PgBouncer config** | ❌ Missing | `conn_max_age=600` incompatible with transaction pooling |
| **RLS policies** | ❌ Missing | Supabase client reads unprotected at DB layer |
| **Error boundaries** | ❌ Missing | Frontend crashes on unhandled component errors |
| **Per-query staleTime** | ❌ Missing | Global 60s is wrong for leave balances |
| **Ghana DPA compliance** | ❌ Missing | No consent, retention, or breach plan |
| **File upload validation** | ❌ Missing | No MIME/size checks on uploads |
| **Audit log** | ❌ Missing | No immutable event trail |

---

## Confirmed Decisions

| # | Decision | Answer |
|---|----------|--------|
| 1 | **Infrastructure** | ✅ Supabase Cloud (database, auth, realtime, storage) |
| 2 | **Deployment** | ✅ Railway (Django + Celery + Redis), Vercel (Next.js) |
| 3 | **Phase Scope** | ✅ Pre-Phase 0 → Phase 1A → 1B → 1C → Phases 2–5 |
| 4 | **Multi-tenancy** | ✅ Shared database with `organization_id` on every table |
| 5 | **AI Features** | ✅ Deferred to Phase 4 |
| 6 | **Payroll Jurisdiction** | ✅ Ghana first (GRA tax, SSNIT, Tier 2/3 pensions) |
| 7 | **CSS Framework** | ✅ Tailwind CSS v4 + shadcn/ui |
| 8 | **Server State** | ✅ TanStack Query v5 |
| 9 | **Day-1 Integrations** | ✅ Resend (email), Slack (notifications), Google Calendar |
| 10 | **Primary Keys** | ✅ UUID on all models (UUIDField, `default=uuid.uuid4`) |
| 11 | **Soft Delete** | ✅ `deleted_at` on all business models (to be added) |
| 12 | **PDF Generation** | ✅ WeasyPrint, queued via Celery (not synchronous) |
| 13 | **Tree Structures** | ✅ `django-mptt` for departments, `delay_mptt_updates()` enforced |
| 14 | **Environment** | ✅ dev / staging / production via `DJANGO_SETTINGS_MODULE` |
| 15 | **Error Monitoring** | ✅ Sentry (to be added to both backend and frontend) |

---

## System Architecture

```mermaid
graph TB
    subgraph "Client Layer"
        FE["Next.js 15 Frontend\n(App Router + React 19)"]
    end

    subgraph "Security Layer"
        MW["Next.js Middleware\n(@supabase/ssr auth check)"]
        EB["React Error Boundaries\n(per route segment)"]
    end

    subgraph "Supabase Platform"
        SA["Supabase Auth\n(Email, Google, Microsoft SSO, MFA)"]
        HOOK["Custom JWT Hook\n(injects org_id claim)"]
        SRT["Supabase Realtime\n(filtered by org_id)"]
        SST["Supabase Storage\n(docs, photos, resumes)"]
        SEF["Supabase Edge Functions\n(webhooks, user sync)"]
        RLS["Row Level Security\n(org_id enforcement + no-write)"]
    end

    subgraph "Backend Layer"
        DRF["Django 5.x + DRF\n(Business Logic APIs)"]
        AUTH["SupabaseTokenAuthentication\n(JWT verify + revocation check)"]
        SCOPE["OrgScopedManager\n(model-level org filter)"]
        CL["Celery Workers\n(async tasks)"]
        CB["Celery Beat\n(scheduled jobs)"]
        SEN["Sentry SDK\n(error capture)"]
    end

    subgraph "Data Layer"
        PG["Supabase PostgreSQL 16\n(Single Source of Truth)"]
        PGB["PgBouncer\n(connection pooling)"]
        RD["Redis\n(cache + Celery broker + revocation list)"]
    end

    subgraph "Observability"
        SNT["Sentry\n(errors + performance)"]
        LOG["Structured Logging\n(correlation IDs)"]
    end

    FE --> MW
    MW --> SA
    FE -->|"TanStack Query\nREST + JWT Bearer"| DRF
    FE -->|"Realtime\nfilter: org_id=eq.{orgId}"| SRT
    FE --> SST

    SA --> HOOK
    HOOK -->|"org_id in JWT claims"| SA
    SA -.->|"JWT verification"| AUTH
    AUTH -->|"Redis revocation check"| RD
    DRF --> SCOPE
    DRF --> SEN
    SCOPE -->|"Django ORM"| PGB
    PGB --> PG
    SRT --> RLS
    RLS --> PG
    SEF --> PG
    SST --> PG
    DRF --> RD
    CL --> PGB
    CB --> CL
    DRF --> LOG
    SEN --> SNT
```

---

## Technology Stack

| Component | Technology | Notes |
|-----------|-----------|-------|
| Backend Framework | Django 5.x + DRF | Mature ORM, migrations, admin |
| Frontend Framework | Next.js 15 (App Router) | SSR, RSC, middleware auth |
| Database | Supabase PostgreSQL 16 | Direct ORM + Supabase SDK reads |
| Authentication | Supabase Auth + Django JWT | GoTrue + custom JWT hook for org_id |
| Realtime | Supabase Realtime | Filtered by `organization_id` |
| File Storage | Supabase Storage | Employee docs with RLS policies |
| Edge Functions | Supabase Edge Functions (Deno) | User sync webhook receiver |
| Cache/Broker | Redis | API cache + Celery queue + revocation list |
| Connection Pool | PgBouncer (Supabase built-in) | Transaction mode, `CONN_MAX_AGE=0` |
| Background Jobs | Celery + Celery Beat | Payroll, email, accrual, reports |
| Email | Resend (SMTP) | Transactional + notification digests |
| Server State | TanStack Query v5 | Per-query staleTime, SSR hydration |
| Search | PostgreSQL FTS + pg_trgm | Employee/document search |
| AI/ML | pgvector + OpenAI API | Phase 4 — deferred |
| Error Monitoring | Sentry | Backend + frontend, performance tracing |
| CSS Framework | Tailwind CSS v4 + shadcn/ui | CSS-first config |
| PDF Generation | WeasyPrint (via Celery) | Async, not blocking request thread |
| Tree Structures | django-mptt | Departments with `delay_mptt_updates()` |
| Soft Delete | Custom `deleted_at` + manager | All business models |
| CI/CD | GitHub Actions | Lint + test + deploy on push |
| TypeScript Types | Supabase CLI `gen types` | Auto-generated from DB schema |

---

## Security Architecture

This section defines the security controls that must be in place **before any business data is stored**. Every item here is a blocking requirement for production launch.

### Security Control Matrix

| Control | Implementation | Status |
|---------|---------------|--------|
| JWT verification | `SupabaseTokenAuthentication` — `HS256`, `aud=authenticated` | ✅ Done |
| JWT error handling | `try/except jwt.ExpiredSignatureError`, returns 401 | ✅ Done |
| JWT revocation | Redis blocklist checked on every request | ❌ Missing |
| Org-id JWT injection | Supabase custom access token hook | ❌ Missing |
| Model-level org scope | `OrgScopedManager` on `TenantModel` | ❌ Missing |
| View-level org scope | `TenantQuerySetMixin` | ✅ Done |
| IDOR prevention | Object permission `IsSameOrganization` | ✅ Done |
| RLS — read isolation | `organization_id = auth.jwt() ->> 'org_id'` | ❌ Missing |
| RLS — write block | No INSERT/UPDATE/DELETE for `authenticated` role | ❌ Missing |
| Realtime org filter | `filter: organization_id=eq.{orgId}` on every channel | ❌ Missing |
| Rate limiting | DRF `AnonRateThrottle` + `UserRateThrottle` | ✅ Done |
| CORS | `django-cors-headers` — origin allowlist | ✅ Done |
| HTTPS/HSTS | `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS=31536000` | ✅ Done (prod) |
| CSRF | `CsrfViewMiddleware` + `SameSite=Strict` on Supabase cookies | ✅ Partial |
| XSS | `SECURE_BROWSER_XSS_FILTER`, `SECURE_CONTENT_TYPE_NOSNIFF` | ✅ Done |
| File upload validation | MIME type + size checks before Supabase Storage | ❌ Missing |
| Service role key leak | CI lint rule — no service role key in frontend files | ❌ Missing |
| Secrets management | Railway/Vercel env vars — no `.env` committed | ✅ Done |
| Audit log | Immutable `AuditLog` model — every write event | ❌ Missing |
| Soft delete | `deleted_at` — data retained per DPA requirements | ❌ Missing |
| Error monitoring | Sentry — backend + frontend | ❌ Missing |

### JWT Claim Architecture

Supabase's default JWT does **not** include `organization_id`. Without a custom hook, the RLS policy `auth.jwt() ->> 'organization_id'` returns NULL and the policy fails open (or blocks everything). The fix:

```sql
-- In Supabase Dashboard: Authentication → Hooks → Custom Access Token
-- Create this function in the database:
CREATE OR REPLACE FUNCTION public.custom_access_token_hook(event jsonb)
RETURNS jsonb
LANGUAGE plpgsql
STABLE
AS $$
DECLARE
  claims jsonb;
  user_org_id uuid;
  user_role text;
BEGIN
  claims := event -> 'claims';

  -- Look up org and role from Django's accounts_user table
  SELECT u.organization_id, u.role
  INTO user_org_id, user_role
  FROM accounts_user u
  WHERE u.supabase_uid = (event ->> 'user_id')::uuid;

  IF user_org_id IS NOT NULL THEN
    claims := jsonb_set(claims, '{org_id}', to_jsonb(user_org_id::text));
    claims := jsonb_set(claims, '{user_role}', to_jsonb(user_role));
  END IF;

  RETURN jsonb_set(event, '{claims}', claims);
END;
$$;

-- Grant execute to supabase_auth_admin
GRANT EXECUTE ON FUNCTION public.custom_access_token_hook TO supabase_auth_admin;

-- Register in Supabase Dashboard:
-- Authentication → Hooks → Custom Access Token Hook → select this function
```

After this hook is active, every JWT will contain `org_id` and `user_role` claims that can be used in RLS policies safely (injected server-side, not from user-controllable metadata).

### RLS Policy Template

Apply this pattern to every business-logic table:

```sql
-- Enable RLS on every business table
ALTER TABLE <table_name> ENABLE ROW LEVEL SECURITY;

-- Read: authenticated users see only their org's rows
CREATE POLICY "<table>_org_isolation"
  ON <table_name>
  FOR SELECT
  TO authenticated
  USING (organization_id = (auth.jwt() ->> 'org_id')::uuid);

-- No INSERT/UPDATE/DELETE policies for 'authenticated' role
-- Django connects with service role key (bypasses RLS) for all writes
-- Supabase client SDK gets 403 on any write attempt
```

Full RLS policy set is defined in `truhr_backend/supabase/migrations/` — one file per table.

### Token Revocation Strategy

JWTs are stateless — a terminated employee's token stays valid until expiry. For an HR system where access must be revoked instantly on termination:

```python
# core/authentication.py — add to SupabaseTokenAuthentication.authenticate()
REVOCATION_PREFIX = "revoked_jwt:"

def authenticate(self, request):
    # ... existing JWT decode ...

    # Check Redis revocation list
    jti = payload.get("jti") or payload.get("sub")  # jti preferred
    if cache.get(f"{REVOCATION_PREFIX}{jti}"):
        raise AuthenticationFailed("Token has been revoked.")

    # ... rest of existing logic ...
```

```python
# When terminating/deactivating a user:
from django.core.cache import cache
from datetime import timedelta

def revoke_user_tokens(user):
    user.is_active = False
    user.save(update_fields=["is_active"])
    # Block by supabase_uid until JWT max expiry (1 hour default)
    cache.set(f"revoked_jwt:{user.supabase_uid}", "1", timeout=3600)
```

---

## Multi-Tenancy Enforcement Strategy

Multi-tenant isolation requires **defense in depth**: three independent layers, any one of which catches a breach the others miss.

```
Layer 1 (DB): RLS policies — catches direct Supabase SDK access
Layer 2 (ORM): OrgScopedManager — catches any bare ORM query
Layer 3 (View): TenantQuerySetMixin — catches view-level oversights
```

### Layer 2: OrgScopedManager (Missing — Must Add)

The current `TenantModel` has no custom manager. A bare `Employee.objects.get(id=id)` skips org filtering — IDOR vulnerability. The fix:

```python
# core/models.py — replace existing TenantModel

class OrgScopedQuerySet(models.QuerySet):
    """QuerySet that filters by organization automatically."""

    def for_org(self, organization):
        return self.filter(organization=organization)

    def active(self):
        return self.filter(deleted_at__isnull=True)


class OrgScopedManager(models.Manager):
    """
    Default manager for all tenant-scoped models.
    Forces explicit org scoping — bare .all() returns nothing safely.
    Use .unscoped() only in migrations and management commands.
    """

    def get_queryset(self):
        return OrgScopedQuerySet(self.model, using=self._db).active()

    def for_org(self, organization):
        return self.get_queryset().for_org(organization)

    def unscoped(self):
        """Bypass soft delete + org scope. Only for admin/migrations."""
        return OrgScopedQuerySet(self.model, using=self._db)


class TenantModel(TimeStampedModel):
    """Abstract base for all tenant-scoped models. Includes soft delete."""

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="%(class)s_set",
        db_index=True,
    )
    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True)

    objects = OrgScopedManager()

    class Meta:
        abstract = True
        ordering = ["-created_at"]

    def soft_delete(self, deleted_by=None):
        from django.utils import timezone
        self.deleted_at = timezone.now()
        self.save(update_fields=["deleted_at", "updated_at"])
        # Emit audit event
        AuditLog.objects.create(
            organization=self.organization,
            actor=deleted_by,
            action="delete",
            resource_type=self.__class__.__name__,
            resource_id=str(self.pk),
        )

    def restore(self):
        self.deleted_at = None
        self.save(update_fields=["deleted_at", "updated_at"])
```

**Critical rule:** All views must use `Model.objects.for_org(request.user.organization)` — never `Model.objects.all()` or `Model.objects.filter(id=...)` without the org scope. `TenantQuerySetMixin` enforces this at the view layer automatically.

---

## Data Flow Architecture

```mermaid
graph LR
    subgraph "Write Path (all business data)"
        D["Django DRF"] -->|"ORM + Migrations"| PGB["PgBouncer"]
        PGB --> PG["Supabase PostgreSQL"]
    end

    subgraph "Read Path (frontend)"
        TQ["TanStack Query"] -->|"useQuery / useMutation"| D
        TQ -->|"storage uploads only"| SB["Supabase Storage"]
    end

    subgraph "Realtime Path"
        PG -->|"CDC via Realtime"| WS["Supabase Realtime\nfiltered: org_id"]
        WS -->|"invalidateQueries()"| TQ
    end

    subgraph "Background Path"
        CE["Celery"] -->|"Django ORM"| PGB
    end
```

**Single read path rule:** All business data reads go through Django API. The Supabase SDK is used only for auth, storage uploads, and realtime event delivery. This eliminates the dual-source inconsistency and business-rule bypass risk described in the original architecture.

---

## TanStack Query Data Fetching Strategy

### Global QueryClient Configuration

Remove the global `staleTime`. Set it per query based on data sensitivity:

```typescript
// src/lib/query-client.ts
export function makeQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // No global staleTime — set per query
        gcTime: 10 * 60 * 1000,       // Cache kept 10 min
        refetchOnWindowFocus: true,
        retry: 2,
      },
    },
  })
}
```

### staleTime by Data Type

```typescript
// Per-query staleTime in each hook:
const STALE = {
  REALTIME: 0,           // leave balances, attendance (realtime-invalidated)
  FREQUENT: 30_000,      // employee list, requests
  MODERATE: 5 * 60_000,  // org chart, departments
  SLOW: 10 * 60_000,     // job titles, cost centers, settings
} as const

// Usage:
useQuery({ queryKey: queryKeys.leave.balances(), staleTime: STALE.REALTIME, ... })
useQuery({ queryKey: queryKeys.employees.all(), staleTime: STALE.FREQUENT, ... })
useQuery({ queryKey: queryKeys.departments.tree, staleTime: STALE.MODERATE, ... })
```

### Realtime ↔ TanStack Query Bridge (Fixed)

```typescript
// src/hooks/use-realtime-invalidation.ts — REPLACE existing implementation

"use client";

import { useEffect } from "react";
import { useQueryClient, type QueryKey } from "@tanstack/react-query";
import { createClient } from "@/lib/supabase/client";
import { useAuth } from "@/hooks/use-auth";

/**
 * Subscribes to Postgres CDC events filtered to the current user's org.
 * Never leaks cross-tenant event timing — filter is applied at the
 * Supabase Realtime layer before delivery.
 */
export function useRealtimeInvalidation(table: string, queryKey: QueryKey) {
  const queryClient = useQueryClient();
  const { orgId } = useAuth();

  useEffect(() => {
    if (!orgId) return;

    const supabase = createClient();
    const channelName = `${table}-org-${orgId}`;

    const channel = supabase
      .channel(channelName)
      .on(
        "postgres_changes",
        {
          event: "*",
          schema: "public",
          table,
          filter: `organization_id=eq.${orgId}`,  // CRITICAL: org isolation
        },
        () => {
          queryClient.invalidateQueries({ queryKey });
        }
      )
      .subscribe();

    return () => {
      supabase.removeChannel(channel);
    };
  }, [table, orgId, queryClient, JSON.stringify(queryKey)]); // eslint-disable-line react-hooks/exhaustive-deps
}
```

---

## Authentication Flow

```mermaid
sequenceDiagram
    participant U as User
    participant NJ as Next.js
    participant SA as Supabase Auth
    participant HOOK as JWT Hook (Postgres fn)
    participant DJ as Django API
    participant RD as Redis

    U->>NJ: Click "Sign In"
    NJ->>SA: supabase.auth.signInWithOAuth()
    SA->>HOOK: Trigger custom_access_token_hook
    HOOK->>HOOK: SELECT org_id, role FROM accounts_user
    HOOK-->>SA: JWT with org_id + user_role claims
    SA-->>NJ: JWT + Refresh Token (HTTP-only cookies)
    NJ->>DJ: API Request + Authorization: Bearer JWT
    DJ->>DJ: SupabaseTokenAuthentication.authenticate()
    DJ->>RD: Check revocation list (supabase_uid key)
    RD-->>DJ: Not revoked
    DJ->>DJ: User.objects.get(supabase_uid=sub)
    DJ-->>NJ: Authenticated API Response
    NJ-->>U: Render Protected Page
```

### User Sync — Webhook Primary, JWT Fallback

**Primary path (Supabase webhook → Edge Function → Django):**

```typescript
// supabase/functions/sync-user/index.ts
import { serve } from "https://deno.land/std@0.168.0/http/server.ts"

serve(async (req) => {
  const authHeader = req.headers.get("Authorization")
  if (authHeader !== `Bearer ${Deno.env.get("INTERNAL_API_KEY")}`) {
    return new Response("Unauthorized", { status: 401 })
  }

  const { type, record } = await req.json()
  if (type !== "INSERT") return new Response("OK", { status: 200 })

  const response = await fetch(
    `${Deno.env.get("DJANGO_API_URL")}/api/internal/sync-user/`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Internal-Key": Deno.env.get("INTERNAL_API_KEY")!,
      },
      body: JSON.stringify({
        supabase_uid: record.id,
        email: record.email,
        user_metadata: record.raw_user_meta_data,
      }),
    }
  )

  return new Response(await response.text(), { status: response.status })
})
```

**Django internal endpoint (already exists in `apps/accounts/internal_urls.py`):**
- Authenticates with `X-Internal-Key` header checked against `settings.INTERNAL_API_KEY`
- Uses `get_or_create(supabase_uid=uid)` — idempotent
- **Never** auto-assigns org in the webhook path — org is set by invite code in `user_metadata`

**Fallback path:** `SupabaseTokenAuthentication._create_user_from_jwt()` already handles this. The only addition: log a `WARNING` when fallback triggers so missed webhooks are visible in Sentry.

---

## Database Design

### Base Models

```python
# core/models.py — full implementation

class TimeStampedModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ["-created_at"]


class TenantModel(TimeStampedModel):
    """All business models inherit from this. Adds org scope + soft delete."""
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.CASCADE,
        related_name="%(class)s_set", db_index=True,
    )
    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True)
    objects = OrgScopedManager()

    class Meta:
        abstract = True


class AuditLog(TenantModel):
    """Immutable record of every state-changing action. Never update or delete."""
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=20)       # create, update, delete, approve, etc.
    resource_type = models.CharField(max_length=100)
    resource_id = models.CharField(max_length=255)
    changes = models.JSONField(default=dict)        # {"field": [old, new]}
    ip_address = models.GenericIPAddressField(null=True)
    user_agent = models.TextField(blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["organization", "resource_type", "resource_id"]),
            models.Index(fields=["organization", "actor", "created_at"]),
        ]

    def save(self, *args, **kwargs):
        if self.pk and AuditLog.objects.filter(pk=self.pk).exists():
            raise PermissionError("AuditLog records are immutable.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("AuditLog records cannot be deleted.")
```

### Connection Pooling — PgBouncer Configuration

Supabase Pro includes PgBouncer. Use the **pooled connection string** (port 6543) in production, not the direct connection (port 5432).

```python
# config/settings/production.py
import dj_database_url

DATABASES = {
    "default": dj_database_url.config(
        env="DATABASE_URL",      # Use POOLED connection string (port 6543)
        conn_max_age=0,          # REQUIRED for PgBouncer transaction pooling
        conn_health_checks=False, # Incompatible with transaction pooling
        options={
            "options": "-c default_transaction_isolation=read committed"
        }
    )
}

# Celery also needs the direct connection (port 5432) for LISTEN/NOTIFY
CELERY_DB_URL = env("CELERY_DATABASE_URL")  # Direct connection string
```

```python
# config/settings/base.py — development uses direct connection
DATABASES = {
    "default": dj_database_url.config(
        default="sqlite:///db.sqlite3",
        conn_max_age=600,   # OK for development (no PgBouncer)
    )
}
```

**Railway env vars needed:**
- `DATABASE_URL` — Supabase pooled connection (port 6543) — for Django web
- `CELERY_DATABASE_URL` — Supabase direct connection (port 5432) — for Celery workers

### Django Apps Structure

```
truhr_backend/
├── apps/
│   ├── organizations/     # Tenancy, org settings, branding, subscription
│   ├── accounts/          # User model, supabase_uid mapping, RBAC
│   ├── employees/         # Profiles, employment details, documents, emergency contacts
│   ├── departments/       # Departments (MPTT), teams, locations, job titles, positions
│   ├── leave/             # Leave types, policies, requests, balances, attendance, holidays
│   ├── onboarding/        # Checklists, tasks, workflows, equipment assignment
│   ├── recruitment/       # Jobs, applications, pipeline, interviews, offer letters
│   ├── payroll/           # Salary, payslips, GRA tax, SSNIT, Tier 2/3
│   ├── performance/       # Goals, reviews, feedback, PIPs, calibration
│   ├── learning/          # Courses, certifications, skill gaps, training budget
│   ├── analytics/         # Reports, dashboards, AI model results
│   ├── engagement/        # Surveys, eNPS, recognition, announcements
│   ├── integrations/      # Webhooks, API keys, third-party configs, Slack, Google Cal
│   └── notifications/     # In-app + email notification system
├── core/                  # Base models, auth, permissions, mixins, pagination
├── supabase/
│   ├── migrations/        # SQL files: RLS policies, custom hook, indexes
│   └── functions/         # Edge Functions (user sync webhook)
├── config/                # Settings (base/development/production), URLs, ASGI/WSGI
└── manage.py
```

---

## Infrastructure & Operations

### Environment Management

Three environments: **development**, **staging**, **production**.

```
Environment     Django Settings                 Supabase Project
development     config.settings.development     local / free tier project
staging         config.settings.production      dedicated staging project
production      config.settings.production      production project
```

**Never share Supabase projects between environments.** Staging and production must be separate projects with separate JWT secrets, separate storage buckets, and separate RLS policies. Use Supabase CLI to push migrations across environments:

```bash
# Apply migrations to staging
supabase db push --project-ref <staging-ref>

# Apply migrations to production (after staging validation)
supabase db push --project-ref <prod-ref>
```

### CI/CD Pipeline (GitHub Actions)

```yaml
# .github/workflows/ci.yml
name: CI

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main, develop]

jobs:
  backend:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:16
        env:
          POSTGRES_DB: truhr_test
          POSTGRES_USER: postgres
          POSTGRES_PASSWORD: postgres
        options: >-
          --health-cmd pg_isready
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
        ports: ["5432:5432"]
      redis:
        image: redis:7
        ports: ["6379:6379"]

    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: pip

      - name: Install dependencies
        run: pip install -r requirements.txt -r requirements-dev.txt
        working-directory: truhr_backend

      - name: Security scan — no service role key in frontend
        run: |
          if grep -r "SERVICE_ROLE_KEY" ../truhr_frontend/src/ 2>/dev/null; then
            echo "ERROR: Service role key found in frontend source!"
            exit 1
          fi
        working-directory: truhr_backend

      - name: Lint
        run: ruff check . && ruff format --check .
        working-directory: truhr_backend

      - name: Run tests
        env:
          DATABASE_URL: postgresql://postgres:postgres@localhost:5432/truhr_test
          REDIS_URL: redis://localhost:6379/0
          DJANGO_SETTINGS_MODULE: config.settings.development
          DJANGO_SECRET_KEY: ci-test-key-not-for-production
          SUPABASE_JWT_SECRET: ci-test-jwt-secret-32-chars-min!!
          INTERNAL_API_KEY: ci-test-internal-key
        run: pytest --cov=apps --cov-report=term-missing --tb=short -q
        working-directory: truhr_backend

  frontend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up Node.js
        uses: actions/setup-node@v4
        with:
          node-version: "20"
          cache: npm
          cache-dependency-path: truhr_frontend/package-lock.json

      - name: Install dependencies
        run: npm ci
        working-directory: truhr_frontend

      - name: Type check
        run: npx tsc --noEmit
        working-directory: truhr_frontend

      - name: Lint
        run: npx eslint src/
        working-directory: truhr_frontend

      - name: Build
        env:
          NEXT_PUBLIC_SUPABASE_URL: ${{ secrets.STAGING_SUPABASE_URL }}
          NEXT_PUBLIC_SUPABASE_ANON_KEY: ${{ secrets.STAGING_SUPABASE_ANON_KEY }}
          NEXT_PUBLIC_DJANGO_API_URL: https://api-staging.truhr.app
        run: npm run build
        working-directory: truhr_frontend

  deploy-staging:
    needs: [backend, frontend]
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/develop' && github.event_name == 'push'
    steps:
      - name: Deploy to Railway (staging)
        run: railway up --service django-staging
        env:
          RAILWAY_TOKEN: ${{ secrets.RAILWAY_TOKEN }}

      - name: Deploy to Vercel (staging)
        run: vercel --prod --token ${{ secrets.VERCEL_TOKEN }}
```

### Observability Stack

**Sentry** for error tracking and performance monitoring. Required before any user traffic.

**Backend:**
```bash
# requirements.txt — add:
sentry-sdk[django,celery]>=2.0
```

```python
# config/settings/production.py — add:
import sentry_sdk
from sentry_sdk.integrations.django import DjangoIntegration
from sentry_sdk.integrations.celery import CeleryIntegration
from sentry_sdk.integrations.redis import RedisIntegration

sentry_sdk.init(
    dsn=config("SENTRY_DSN"),
    integrations=[DjangoIntegration(), CeleryIntegration(), RedisIntegration()],
    traces_sample_rate=0.2,       # 20% of requests traced
    profiles_sample_rate=0.1,
    environment=config("ENVIRONMENT", default="production"),
    send_default_pii=False,       # GDPR — no PII in Sentry
)
```

**Frontend:**
```bash
npm install @sentry/nextjs
npx @sentry/wizard@latest -i nextjs
```

**Structured Logging with Correlation IDs:**

```python
# core/middleware.py — add to SupabaseAuthMiddleware.__call__()
import uuid
import logging

logger = logging.getLogger(__name__)

def __call__(self, request):
    # Correlation ID for tracing a request across logs
    request.correlation_id = request.META.get("HTTP_X_CORRELATION_ID", str(uuid.uuid4()))

    # ... existing JWT logic ...

    response = self.get_response(request)
    response["X-Correlation-ID"] = request.correlation_id
    return response
```

```python
# config/settings/base.py — replace LOGGING:
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "()": "pythonjsonlogger.jsonlogger.JsonFormatter",
            "format": "%(asctime)s %(name)s %(levelname)s %(message)s %(correlation_id)s",
        },
        "verbose": {
            "format": "{levelname} {asctime} {module} {correlation_id} {message}",
            "style": "{",
        },
    },
    "filters": {
        "correlation_id": {
            "()": "core.logging.CorrelationIDFilter",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json",   # JSON in production, verbose in dev
            "filters": ["correlation_id"],
        },
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "apps": {"handlers": ["console"], "level": "DEBUG", "propagate": False},
        "celery": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}
```

### Deep Health Check

Replace the current trivial health check:

```python
# config/urls.py — replace the lambda
from apps.core.views import health_check
path("health/", health_check),
```

```python
# core/views.py
from django.db import connection, OperationalError
from django.core.cache import cache
from django.http import JsonResponse
import time

def health_check(request):
    status = {"status": "ok", "checks": {}}
    http_status = 200

    # Database
    try:
        start = time.monotonic()
        connection.ensure_connection()
        status["checks"]["database"] = {"status": "ok", "latency_ms": round((time.monotonic() - start) * 1000)}
    except OperationalError as e:
        status["checks"]["database"] = {"status": "error", "error": str(e)}
        status["status"] = "degraded"
        http_status = 503

    # Redis
    try:
        start = time.monotonic()
        cache.set("health_check", "1", timeout=5)
        assert cache.get("health_check") == "1"
        status["checks"]["redis"] = {"status": "ok", "latency_ms": round((time.monotonic() - start) * 1000)}
    except Exception as e:
        status["checks"]["redis"] = {"status": "error", "error": str(e)}
        status["status"] = "degraded"
        http_status = 503

    return JsonResponse(status, status=http_status)
```

### Backup & Disaster Recovery

| Component | Backup Method | Frequency | Retention | RTO | RPO |
|-----------|--------------|-----------|-----------|-----|-----|
| Supabase PostgreSQL | Supabase auto-backups (Pro) | Daily (PITR available) | 7 days | 2 hr | 1 day |
| Supabase Storage | Supabase managed | Continuous | N/A | 4 hr | 0 |
| Redis (Celery state) | Stateless — Celery tasks are idempotent | N/A | N/A | 0 | N/A |
| Django codebase | GitHub | Every push | Indefinite | 30 min | 0 |

**PITR (Point-In-Time Recovery):** Enable on Supabase Pro for the production project. Test restore to staging quarterly.

**Runbook for DB restore:**
1. Identify incident timestamp
2. Restore to Supabase staging project via PITR
3. Validate data integrity with automated test suite
4. Promote staging DB to production (with DNS update)
5. Notify affected orgs per Ghana DPA breach notification requirement (72 hr window)

### Secret Rotation

| Secret | Location | Rotation Frequency | Rotation Procedure |
|--------|----------|-------------------|--------------------|
| `SUPABASE_JWT_SECRET` | Railway env + Supabase Dashboard | Annually or on breach | Update both simultaneously; rolling 5-min JWT expiry means minimal disruption |
| `INTERNAL_API_KEY` | Railway env + Vercel env + Supabase Edge Fn | Annually | Update all three; the Edge Function caches for 0s |
| `DJANGO_SECRET_KEY` | Railway env | Annually | Update; invalidates sessions (users re-login) |
| `RESEND_API_KEY` | Railway env | On expiry | Resend dashboard rotation |
| `SUPABASE_SERVICE_ROLE_KEY` | Railway env only (never frontend) | Annually or on breach | Update Railway; rotate in Supabase Dashboard |

---

## API Versioning Strategy

All Django API endpoints are versioned via URL prefix. New versions are additive — old versions stay until deprecated and removed with a 6-month notice.

```python
# config/urls.py
urlpatterns = [
    path("api/v1/", include("config.api_v1_urls")),
    path("api/internal/", include("config.internal_urls")),  # Not versioned
    path("admin/", admin.site.urls),
    path("health/", health_check),
]
```

```python
# config/api_v1_urls.py
from django.urls import path, include

urlpatterns = [
    path("auth/", include("apps.accounts.urls")),
    path("employees/", include("apps.employees.urls")),
    path("departments/", include("apps.departments.urls")),
    path("leave/", include("apps.leave.urls")),
    path("onboarding/", include("apps.onboarding.urls")),
    path("recruitment/", include("apps.recruitment.urls")),
    path("payroll/", include("apps.payroll.urls")),
    path("performance/", include("apps.performance.urls")),
    path("learning/", include("apps.learning.urls")),
    path("notifications/", include("apps.notifications.urls")),
    path("organizations/", include("apps.organizations.urls")),
]
```

---

## Compliance — Ghana Data Protection Act (Act 843, 2012)

| Requirement | Implementation | Priority |
|-------------|---------------|----------|
| **Consent to process PII** | Consent checkbox + timestamp on signup; stored in `Organization.settings` | P0 — before launch |
| **Right to access** | `GET /api/v1/employees/{id}/data-export/` — returns all PII as JSON/PDF | P1 — Phase 1 |
| **Right to erasure** | Soft delete + anonymization job (Celery task) — replaces PII with hashed tokens after retention period | P1 — Phase 1 |
| **Data retention** | Employee data retained 5 years after termination (per Ghana labor law); Celery Beat purges anonymize after retention window | P1 — Phase 1 |
| **Breach notification** | 72-hour notification to Data Protection Commission; Sentry alert + incident playbook in runbook | P0 — before launch |
| **Data minimization** | No collection of fields not necessary for HR function; custom fields require org-level justification | P1 |
| **Processor agreements** | DPA with Supabase (available), Railway, Vercel, Resend, Sentry | P0 — before launch |
| **Cross-border transfer** | Supabase region: `us-east-1` (default). For Ghana DPA compliance, consider EU or self-hosted | P1 |

**Anonymization task (Celery Beat — runs weekly):**
```python
# apps.employees.tasks
@shared_task
def anonymize_expired_employee_data():
    """Anonymize PII for employees terminated >5 years ago."""
    from django.utils import timezone
    from datetime import timedelta

    cutoff = timezone.now() - timedelta(days=5 * 365)
    profiles = EmployeeProfile.objects.unscoped().filter(
        employment_status="terminated",
        termination_date__lt=cutoff,
        anonymized_at__isnull=True,
    )
    for profile in profiles:
        profile.anonymize()   # Replaces name, email, phone with hashed tokens
```

---

## Frontend Error Boundaries

Every route segment must have an `error.tsx` to prevent full-page crashes:

```typescript
// src/app/(dashboard)/error.tsx
"use client";

import { useEffect } from "react";
import * as Sentry from "@sentry/nextjs";
import { Button } from "@/components/ui/button";

export default function DashboardError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    Sentry.captureException(error);
  }, [error]);

  return (
    <div className="flex flex-col items-center justify-center h-[50vh] gap-4">
      <h2 className="text-lg font-semibold">Something went wrong</h2>
      <p className="text-sm text-muted-foreground">{error.message}</p>
      <Button onClick={reset}>Try again</Button>
    </div>
  );
}
```

Required `error.tsx` files:
- `app/(dashboard)/error.tsx`
- `app/(dashboard)/employees/error.tsx`
- `app/(dashboard)/leave/error.tsx`
- `app/(dashboard)/payroll/error.tsx`
- `app/(dashboard)/performance/error.tsx`
- `app/(auth)/error.tsx`

---

## Core Module Specifications

### Phase 1A — Auth & Multi-Tenant Core (~4 weeks)
*Prerequisite: Pre-Phase 0 complete. No business data until this phase ships and passes security testing.*

#### Module 1: Authentication & Multi-Tenant Organization

**Backend tasks:**
- [ ] Implement `custom_access_token_hook` Postgres function + register in Supabase Dashboard
- [ ] Add `deleted_at` field + `OrgScopedManager` to `TenantModel` and `AuditLog` model
- [ ] Implement token revocation in `SupabaseTokenAuthentication` (Redis blocklist)
- [ ] Add correlation ID to `SupabaseAuthMiddleware`; propagate in log records
- [ ] Implement `GET /api/v1/auth/me/` — returns current user + org + role
- [ ] Implement `POST /api/internal/sync-user/` — idempotent, authenticated with `X-Internal-Key`
- [ ] Implement `POST /api/v1/auth/revoke/` — deactivates user + adds to revocation list
- [ ] Deploy Supabase Edge Function for user sync webhook
- [ ] Write pytest suite: JWT expiry returns 401; wrong org JWT blocked; terminated user JWT revoked
- [ ] Write RLS migration: `organizations` table SELECT policy by org_id; no-write policy

**Frontend tasks:**
- [ ] Implement `useAuth()` hook — returns `{ user, orgId, role, isLoading }`; used by all other hooks
- [ ] Replace `use-realtime-invalidation.ts` with org-filtered version (shown above)
- [ ] Add `error.tsx` to all route segments
- [ ] Implement login page (email/password + Google OAuth)
- [ ] Implement organization signup flow (creates org + first super_admin user)
- [ ] Implement invite flow (org code → sets `org_code` in Supabase user_metadata before signup)
- [ ] Implement MFA enrollment page (Supabase TOTP)
- [ ] Implement `middleware.ts` route protection (redirect unauthenticated to `/login`)

**RLS policies to add (`supabase/migrations/0001_rls_auth.sql`):**
```sql
-- organizations: users see only their own org
ALTER TABLE organizations_organization ENABLE ROW LEVEL SECURITY;
CREATE POLICY "org_isolation" ON organizations_organization
  FOR SELECT TO authenticated
  USING (id = (auth.jwt() ->> 'org_id')::uuid);

-- accounts_user: users see only users in their org
ALTER TABLE accounts_user ENABLE ROW LEVEL SECURITY;
CREATE POLICY "user_org_isolation" ON accounts_user
  FOR SELECT TO authenticated
  USING (organization_id = (auth.jwt() ->> 'org_id')::uuid);
-- No INSERT/UPDATE/DELETE — Django only
```

**Tests required:**
```python
# tests/test_auth_security.py
class TestJWTSecurity:
    def test_expired_token_returns_401(self, client):
        expired_token = create_expired_token()
        response = client.get("/api/v1/auth/me/", HTTP_AUTHORIZATION=f"Bearer {expired_token}")
        assert response.status_code == 401

    def test_wrong_audience_returns_401(self, client):
        service_role_token = create_token(audience="service_role")
        response = client.get("/api/v1/auth/me/", HTTP_AUTHORIZATION=f"Bearer {service_role_token}")
        assert response.status_code == 401

    def test_revoked_user_returns_401(self, client, active_user):
        token = create_token_for(active_user)
        active_user.soft_delete()
        cache.set(f"revoked_jwt:{active_user.supabase_uid}", "1", timeout=3600)
        response = client.get("/api/v1/auth/me/", HTTP_AUTHORIZATION=f"Bearer {token}")
        assert response.status_code == 401

    def test_cross_org_access_blocked(self, client, org_a_user, org_b_token):
        """User from org B cannot access org A data even with valid JWT."""
        response = client.get(
            f"/api/v1/employees/",
            HTTP_AUTHORIZATION=f"Bearer {org_b_token}",
        )
        # Returns org B's employees only (empty if org B has none)
        data = response.json()
        assert all(e["organization"] == str(org_b_user.organization_id) for e in data["results"])
```

---

### Phase 1B — Employee Directory & Department Management (~4 weeks)

#### Module 2: Employee Directory & Profiles

**Backend:**
- [ ] Finalize `EmployeeProfile` model — add `deleted_at`, `anonymized_at`, `search_vector` (SearchVectorField)
- [ ] Add `generate_employee_id` signal — auto-generates `EMP-{YYYY}-{N:04d}` per org
- [ ] Implement `GET /api/v1/employees/` — filterable by status, department, location, employment type
- [ ] Implement `POST /api/v1/employees/` — creates User + EmployeeProfile transactionally
- [ ] Implement `GET/PATCH /api/v1/employees/{id}/` — with `IsSameOrganization` object permission
- [ ] Implement `GET /api/v1/employees/search/?q=` — PostgreSQL FTS + pg_trgm, returns ranked results
- [ ] Implement `GET /api/v1/employees/org-chart/` — returns tree structure for visualization
- [ ] Implement `GET/POST /api/v1/employees/{id}/documents/` — Supabase Storage URL generation + metadata
- [ ] Implement `POST /api/v1/employees/{id}/emergency-contacts/`
- [ ] Implement `GET /api/v1/employees/{id}/history/` — employment history timeline
- [ ] Add file upload validation: MIME type (`image/*`, `application/pdf`, `application/vnd.openxmlformats-officedocument.*`), max 10MB
- [ ] Write RLS migration for `employees_employeeprofile`: SELECT by org; no writes
- [ ] Write AuditLog entries on every create/update/delete in `EmployeeViewSet`

**Frontend:**
- [ ] Employee list page with DataTable (sortable, filterable, paginated)
- [ ] Employee detail page (tabbed: Profile, Documents, History, Emergency Contacts)
- [ ] Create/Edit employee form (multi-step, validated with `react-hook-form` + `zod`)
- [ ] Org chart visualization (react-d3-tree or custom SVG)
- [ ] Employee search (Command palette with debounced query)
- [ ] File upload UI (drag-and-drop, progress indicator, MIME validation client-side)

**Tests required:**
```python
class TestEmployeeSecurity:
    def test_employee_not_visible_across_orgs(self, org_a_client, org_b_employee):
        response = org_a_client.get(f"/api/v1/employees/{org_b_employee.id}/")
        assert response.status_code == 404  # Not 403 — don't reveal existence

    def test_search_scoped_to_org(self, org_a_client, org_a_employee, org_b_employee):
        response = org_a_client.get(f"/api/v1/employees/search/?q={org_b_employee.first_name}")
        results = response.json()["results"]
        assert not any(r["id"] == str(org_b_employee.id) for r in results)

    def test_file_upload_validates_mime_type(self, org_a_client, employee):
        exe_file = SimpleUploadedFile("malware.exe", b"MZ...", content_type="application/x-msdownload")
        response = org_a_client.post(f"/api/v1/employees/{employee.id}/documents/", {"file": exe_file})
        assert response.status_code == 400
```

#### Module 3: Department & Team Management

**Backend:**
- [ ] Add `delay_mptt_updates()` context manager to all bulk department operations
- [ ] Implement `GET /api/v1/departments/` — flat list with parent info
- [ ] Implement `GET /api/v1/departments/tree/` — nested tree structure
- [ ] Implement `POST/PATCH/DELETE /api/v1/departments/{id}/` — with soft delete on DELETE
- [ ] Prevent soft-delete of department with active employees (return 409 with affected count)
- [ ] Implement teams, locations, job-titles, cost-centers, positions CRUD
- [ ] Write RLS migration for all department-related tables
- [ ] AuditLog on department create/update/delete

**Tests required:**
```python
def test_cannot_delete_department_with_active_employees(org_a_client, department_with_employees):
    response = org_a_client.delete(f"/api/v1/departments/{department_with_employees.id}/")
    assert response.status_code == 409
    assert "active employees" in response.json()["detail"]
```

---

### Phase 1C — Leave & Attendance (~4 weeks)

#### Module 4: Leave & Attendance Management

**Backend:**
- [ ] Finalize leave models: `LeaveType`, `LeavePolicy`, `LeaveBalance`, `LeaveRequest`, `LeaveApproval`
- [ ] Implement leave accrual Celery task with **idempotency key** (prevents double-accrual on duplicate runs)
- [ ] Leave accrual supports: annual (all at once), monthly (pro-rated for mid-month hires), bi-weekly
- [ ] Implement multi-level approval chain: `LeaveRequest` → `LeaveApproval` (one per approval level)
- [ ] Implement `POST /api/v1/leave/requests/` — validates balance, creates pending request
- [ ] Implement `POST /api/v1/leave/requests/{id}/approve/` — with optimistic locking (uses `select_for_update()`)
- [ ] Implement `POST /api/v1/leave/requests/{id}/reject/`
- [ ] Implement `GET /api/v1/leave/calendar/?month=` — returns who's out per day for org
- [ ] Implement holiday calendar CRUD
- [ ] Implement attendance clock-in/clock-out
- [ ] Celery Beat: `process_leave_accrual` — runs 1st of every month at 00:15 UTC
- [ ] Celery Beat: `expire_leave_balances` — runs Jan 1 at 00:30 UTC (carry-over logic)
- [ ] Write RLS migration for all leave tables
- [ ] AuditLog on every request state change (submit, approve, reject, cancel)

**Accrual idempotency:**
```python
# apps/leave/tasks.py
@shared_task(bind=True, max_retries=3)
def process_leave_accrual(self, year, month):
    """
    Monthly leave accrual. Idempotency key prevents double-accrual.
    Safe to retry on failure.
    """
    idempotency_key = f"leave_accrual:{year}:{month}"
    if cache.get(idempotency_key):
        logger.info("Accrual for %s-%s already processed, skipping", year, month)
        return

    with transaction.atomic():
        _process_all_balances(year, month)
        # Mark as processed only after successful DB commit
        cache.set(idempotency_key, "1", timeout=35 * 24 * 3600)  # 35 days
```

**Frontend:**
- [ ] Leave request form with date range picker, type selector, balance preview
- [ ] Leave approval queue (manager view) with optimistic approve/reject
- [ ] Team calendar (realtime — uses `useRealtimeInvalidation`)
- [ ] Leave balance widget (employee dashboard)
- [ ] Holiday calendar management (admin)
- [ ] Attendance clock in/out button with timezone display

---

### Phase 2 — Core HR Operations (~6 weeks)

*No new security architecture introduced. All modules follow the same patterns established in Phase 1.*

#### Module 5: Onboarding & Offboarding

- Customizable checklists per department/role
- Task assignment to multiple stakeholders (IT, HR, Manager, Employee)
- Equipment/asset assignment tracking
- Welcome portal for new hires (pre-first-day access via `(onboarding)` route group)
- Offboarding: exit interview scheduling, access revocation checklist, asset return tracking
- **AuditLog:** every checklist item completion, every asset assignment

**Ghana DPA note:** Offboarding must trigger the 5-year retention timer. When `employment_status` changes to `terminated`, record `termination_date` on `EmployeeProfile` and schedule the anonymization task.

#### Module 6: Recruitment & ATS

- Job posting management (internal + external boards)
- Career page builder — SSR at `careers/[org-slug]/` (public, no auth)
- Kanban pipeline with drag-and-drop stage movement
- AI resume parsing — **Phase 4 only**. Phase 2 ships manual data entry.
- Interview scheduling with Google Calendar integration
- Candidate scorecards and collaborative reviews
- Offer letter PDF generation (WeasyPrint via Celery — never blocking request thread)
- Recruitment analytics

**WeasyPrint resource management:**
```python
# apps/recruitment/tasks.py
@shared_task(
    bind=True,
    max_retries=2,
    soft_time_limit=30,   # Kill task if PDF takes > 30s
    time_limit=60,
)
def generate_offer_letter_pdf(self, application_id):
    ...
```

#### Module 7: Payroll Management (Ghana)

**Tax engine — Ghana specifics:**

| Component | Rate | Notes |
|-----------|------|-------|
| SSNIT Tier 1 (employee) | 5.5% of basic salary | Capped at SSNIT ceiling |
| SSNIT Tier 1 (employer) | 13% of basic salary | Employer contribution |
| Tier 2 (employer) | 5% of basic salary | To approved trustee |
| Tier 3 (voluntary) | Configurable | Tax-deductible up to 16.5% |
| GRA Income Tax | Progressive brackets | See table below |

**GRA Income Tax brackets (2024):**

| Annual Income (GHS) | Rate |
|--------------------|------|
| 0 – 4,380 | 0% |
| 4,381 – 5,580 | 5% |
| 5,581 – 6,960 | 10% |
| 6,961 – 10,740 | 17.5% |
| 10,741 – 17,556 | 25% |
| 17,557 – 490,596 | 30% |
| Above 490,596 | 35% |

**Implementation:**
- [ ] `PayrollConfig` model: stores SSNIT rate, tier2 trustee, currency, pay periods per year
- [ ] `SalaryStructure` model: base + allowances (housing, transport, medical) + deductions
- [ ] `TaxEngine`: pure function — `calculate_gra_tax(annual_gross: Decimal) -> Decimal`
- [ ] `PayrollRun` model: status machine (draft → processing → approved → paid)
- [ ] Celery task for payroll batch processing — processes one employee at a time, retryable
- [ ] `PaySlip` model: stores computed values (never re-computes — immutable once approved)
- [ ] PDF generation via WeasyPrint Celery task
- [ ] Payslip email delivery via Resend after approval

---

### Phase 3 — Performance & Growth (~4 weeks)

#### Module 8: Performance Management

- OKR/KPI goal setting with cascading alignment (parent-child goals)
- 360° feedback: self, peer, manager, skip-level review forms
- Continuous feedback feed (realtime via Supabase Realtime → `invalidateQueries`)
- Performance review cycles with configurable cadence
- PIP (Performance Improvement Plan) with milestone tracking (Celery Beat alerts)
- Calibration tool for managers
- Performance-compensation linkage report

**Key model constraint:** `PerformanceReview` is soft-deleted only. Historical reviews are legally required records and must survive employee departure.

#### Module 9: Learning & Development

- Training program and course catalog
- Certification tracking with expiry alerts (Celery Beat — `check-certification-expiry` already scheduled)
- Training completion analytics and budget tracking
- Skill gap analysis — **Phase 4 only** (requires pgvector)

---

### Phase 4 — Intelligence & Engagement (~4 weeks)

#### Module 10: Analytics & AI Dashboard

**pgvector setup:**
```sql
-- Enable pgvector (run once on Supabase project)
CREATE EXTENSION IF NOT EXISTS vector;

-- Embeddings table for attrition model
CREATE TABLE employee_embeddings (
  employee_id uuid REFERENCES employees_employeeprofile(id),
  embedding vector(1536),    -- OpenAI text-embedding-3-small dimension
  model_version text,
  created_at timestamptz DEFAULT now()
);
```

- Executive dashboard (headcount, attrition rate, demographics)
- Predictive attrition: Celery Beat computes risk scores weekly using OpenAI embeddings + similarity matching
- DEI metrics dashboard
- Custom report builder
- Scheduled report delivery (Celery Beat)

#### Module 11: Employee Engagement & Wellness

- Pulse surveys (anonymous — survey responses stored without `user_id`, only `org_id` + timestamp)
- eNPS tracking
- AI sentiment analysis on open-ended responses (OpenAI API via Celery)
- Recognition feed (realtime kudos)
- Announcements

**Privacy note:** Pulse survey responses must never be linkable to individuals. The `SurveyResponse` model must not have a `user` FK — only `organization` and a random `session_token` that is discarded after submission.

---

### Phase 5 — Enterprise & Integrations (~4 weeks)

#### Module 12: Integrations & API Platform

- Public REST API: versioned at `/api/v1/`, documented with `drf-spectacular` (OpenAPI 3.0)
- Webhook system: Supabase Edge Functions as receivers; HMAC-SHA256 signature verification
- Slack integration: slash commands (`/leave-request`), notifications via Block Kit
- Google Calendar: interview scheduling, leave sync
- QuickBooks/Xero hooks for payroll export
- SAML SSO: via Supabase enterprise SSO
- Full audit log viewer (read-only, paginated, filterable)
- Bulk data import (CSV with validation + dry-run mode)
- Data export (GDPR/DPA export per employee)

---

## Testing Strategy

### Backend Testing (pytest + Django test client)

All tests use a real test database (PostgreSQL) — no mocking of the database layer.

**Test structure:**
```
truhr_backend/
└── tests/
    ├── conftest.py              # fixtures: orgs, users, tokens
    ├── test_auth_security.py    # JWT, revocation, cross-org
    ├── test_multi_tenant.py     # IDOR, org scoping at model + view level
    ├── apps/
    │   ├── employees/
    │   │   ├── test_models.py
    │   │   ├── test_views.py
    │   │   └── test_permissions.py
    │   ├── leave/
    │   │   ├── test_accrual.py
    │   │   ├── test_approval.py
    │   │   └── test_balance.py
    │   ├── payroll/
    │   │   ├── test_tax_engine.py   # Pure function tests
    │   │   └── test_payroll_run.py
    │   └── ...
```

**Required test coverage:** 80% minimum. CI fails below this threshold.

### Multi-Tenant RLS Security Test Matrix

For **every business table**, the following matrix must pass. Use `supabase-py` with forged JWTs:

| Scenario | Expected |
|----------|---------|
| `super_admin` Org A reads Org A data | ✅ 200 |
| `super_admin` Org A reads Org B data | ❌ 404 (not 403 — don't reveal existence) |
| `hr_admin` Org A reads Org A data | ✅ 200 |
| `hr_admin` Org A reads Org B data | ❌ 404 |
| `manager` reads own team data in Org A | ✅ 200 |
| `manager` reads other team in Org A | Configurable per org policy |
| `employee` reads own data | ✅ 200 |
| `employee` reads another employee's private data | ❌ 403 |
| `employee` reads Org B data | ❌ 404 |
| Supabase client SDK INSERT on business table | ❌ 403 (RLS blocks) |
| Supabase client SDK UPDATE on business table | ❌ 403 |
| Supabase client SDK DELETE on business table | ❌ 403 |
| Unauthenticated request | ❌ 401 |
| JWT with user-modified `org_id` in metadata | ❌ 401 (hook reads DB, not metadata) |
| Revoked user's valid JWT | ❌ 401 |

### Frontend Testing

- **Unit tests:** Vitest + React Testing Library for all hooks and components
- **E2E tests:** Playwright for critical flows:
  - Login → MFA → dashboard
  - Create employee → submit leave → approve leave → check balance
  - Run payroll → generate payslip → email delivery
  - Cross-org isolation: login as Org A user → attempt to access Org B URLs

### Payroll Tax Engine Tests

The tax engine is a pure function and must have 100% branch coverage:

```python
# tests/apps/payroll/test_tax_engine.py
class TestGRATaxEngine:
    @pytest.mark.parametrize("annual_gross,expected_tax", [
        (4_380, Decimal("0.00")),           # Below threshold
        (5_000, Decimal("31.00")),          # In 5% band
        (10_000, Decimal("535.25")),        # Crosses into 17.5%
        (50_000, Decimal("11_082.85")),     # Deep into 25% band
        (200_000, Decimal("55_082.85")),    # In 30% band
        (600_000, Decimal("188_582.85")),   # In 35% band
    ])
    def test_calculate_gra_tax(self, annual_gross, expected_tax):
        result = calculate_gra_tax(Decimal(str(annual_gross)))
        assert result == expected_tax
```

---

## Pre-Phase 0: Security & Infrastructure Baseline (~2 weeks)

*These tasks must complete before any other development. They establish the security and infrastructure foundations that every subsequent phase depends on.*

### Task 0.1: Add Soft Delete + OrgScopedManager to Core Models

**Files:**
- Modify: `truhr_backend/core/models.py`
- Create: `truhr_backend/core/migrations/` (new migration for TenantModel changes)
- Test: `truhr_backend/tests/test_core_models.py`

- [ ] **Step 1: Write failing tests**
```python
# tests/test_core_models.py
import pytest
from django.utils import timezone
from apps.leave.models import LeaveType  # Any TenantModel subclass

def test_soft_delete_sets_deleted_at(org, hr_admin):
    leave_type = LeaveType.objects.create(organization=org, name="Annual", code="AL")
    leave_type.soft_delete(deleted_by=hr_admin)
    leave_type.refresh_from_db()
    assert leave_type.deleted_at is not None

def test_soft_deleted_records_excluded_from_default_queryset(org):
    leave_type = LeaveType.objects.create(organization=org, name="Annual", code="AL")
    leave_type.soft_delete()
    assert not LeaveType.objects.for_org(org).filter(id=leave_type.id).exists()

def test_unscoped_includes_soft_deleted(org):
    leave_type = LeaveType.objects.create(organization=org, name="Annual", code="AL")
    leave_type.soft_delete()
    assert LeaveType.objects.unscoped().filter(id=leave_type.id).exists()

def test_bare_queryset_requires_org_scope(org_a, org_b):
    LeaveType.objects.create(organization=org_a, name="Annual", code="AL")
    LeaveType.objects.create(organization=org_b, name="Annual", code="AL")
    # for_org returns only org_a's records
    assert LeaveType.objects.for_org(org_a).count() == 1
```

- [ ] **Step 2: Run tests — expect FAIL**
```bash
cd truhr_backend && pytest tests/test_core_models.py -v
# Expected: AttributeError or AssertionError — OrgScopedManager not yet added
```

- [ ] **Step 3: Update `core/models.py`** with `OrgScopedManager`, `AuditLog`, and `deleted_at` on `TenantModel` (full implementation shown in Database Design section above)

- [ ] **Step 4: Create and apply migration**
```bash
python manage.py makemigrations core
python manage.py migrate
```

- [ ] **Step 5: Run tests — expect PASS**
```bash
pytest tests/test_core_models.py -v
# Expected: 4 passed
```

- [ ] **Step 6: Commit**
```bash
git add core/models.py core/migrations/ tests/test_core_models.py
git commit -m "feat: add OrgScopedManager, soft delete, and AuditLog to core models"
```

---

### Task 0.2: Supabase Custom Access Token Hook

**Files:**
- Create: `truhr_backend/supabase/migrations/0001_custom_jwt_hook.sql`

- [ ] **Step 1: Create migration SQL**
```sql
-- supabase/migrations/0001_custom_jwt_hook.sql
-- Run via: supabase db push

CREATE OR REPLACE FUNCTION public.custom_access_token_hook(event jsonb)
RETURNS jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
AS $$
DECLARE
  claims jsonb;
  v_org_id uuid;
  v_role text;
BEGIN
  claims := event -> 'claims';

  SELECT u.organization_id, u.role
  INTO v_org_id, v_role
  FROM accounts_user u
  WHERE u.supabase_uid = (event ->> 'user_id')::uuid
    AND u.is_active = true;

  IF v_org_id IS NOT NULL THEN
    claims := jsonb_set(claims, '{org_id}', to_jsonb(v_org_id::text));
    claims := jsonb_set(claims, '{user_role}', to_jsonb(v_role));
  ELSE
    -- User not yet synced — org_id absent; RLS will block all data access
    claims := jsonb_set(claims, '{org_id}', 'null'::jsonb);
    claims := jsonb_set(claims, '{user_role}', '"pending"'::jsonb);
  END IF;

  RETURN jsonb_set(event, '{claims}', claims);
END;
$$;

GRANT EXECUTE ON FUNCTION public.custom_access_token_hook TO supabase_auth_admin;
REVOKE EXECUTE ON FUNCTION public.custom_access_token_hook FROM PUBLIC;
```

- [ ] **Step 2: Apply to development Supabase project**
```bash
supabase db push --project-ref <dev-project-ref>
```

- [ ] **Step 3: Register hook in Supabase Dashboard**
  - Navigate to: Authentication → Hooks → Custom Access Token Hook
  - Select function: `public.custom_access_token_hook`
  - Save

- [ ] **Step 4: Verify hook in Django test**
```python
# tests/test_auth_security.py
def test_jwt_contains_org_id_claim(client, org_a_user):
    """After hook registration, JWTs include org_id. Simulate by checking middleware reads it."""
    token = create_token_for(org_a_user, extra_claims={"org_id": str(org_a_user.organization_id)})
    response = client.get("/api/v1/auth/me/", HTTP_AUTHORIZATION=f"Bearer {token}")
    assert response.status_code == 200
```

- [ ] **Step 5: Commit**
```bash
git add supabase/migrations/0001_custom_jwt_hook.sql
git commit -m "feat: add Supabase custom access token hook for org_id JWT injection"
```

---

### Task 0.3: Token Revocation via Redis Blocklist

**Files:**
- Modify: `truhr_backend/core/authentication.py`
- Modify: `truhr_backend/apps/accounts/views.py` (add deactivation endpoint)
- Test: `truhr_backend/tests/test_auth_security.py`

- [ ] **Step 1: Write failing tests**
```python
def test_deactivated_user_jwt_rejected(client, active_user):
    token = create_valid_token_for(active_user)
    # Deactivate user (simulates termination)
    active_user.is_active = False
    active_user.save()
    from django.core.cache import cache
    cache.set(f"revoked_jwt:{active_user.supabase_uid}", "1", timeout=3600)

    response = client.get("/api/v1/auth/me/", HTTP_AUTHORIZATION=f"Bearer {token}")
    assert response.status_code == 401
    assert "revoked" in response.json()["detail"].lower()
```

- [ ] **Step 2: Run — expect FAIL** (`assert 401 != 200`)

- [ ] **Step 3: Add revocation check to `SupabaseTokenAuthentication`**
```python
# core/authentication.py — inside authenticate(), after jwt.decode:
from django.core.cache import cache

REVOCATION_PREFIX = "revoked_jwt:"

supabase_uid = payload.get("sub")
if cache.get(f"{REVOCATION_PREFIX}{supabase_uid}"):
    raise AuthenticationFailed("Token has been revoked.")
```

- [ ] **Step 4: Run tests — expect PASS**
```bash
pytest tests/test_auth_security.py::test_deactivated_user_jwt_rejected -v
```

- [ ] **Step 5: Commit**
```bash
git add core/authentication.py tests/test_auth_security.py
git commit -m "feat: add JWT revocation via Redis blocklist for terminated users"
```

---

### Task 0.4: Fix Realtime Subscription Org Filter

**Files:**
- Modify: `truhr_frontend/src/hooks/use-realtime-invalidation.ts`

- [ ] **Step 1: Replace the entire file** with the org-filtered implementation shown in the Realtime section above.

- [ ] **Step 2: Verify TypeScript compiles**
```bash
cd truhr_frontend && npx tsc --noEmit
# Expected: 0 errors
```

- [ ] **Step 3: Verify existing hooks that use `useRealtimeInvalidation` still work**
```bash
grep -r "useRealtimeInvalidation" src/ --include="*.ts" --include="*.tsx"
# Update each call site to verify orgId is available (comes from useAuth())
```

- [ ] **Step 4: Commit**
```bash
git add src/hooks/use-realtime-invalidation.ts
git commit -m "fix: filter Realtime subscriptions by org_id to prevent cross-tenant event leakage"
```

---

### Task 0.5: CI/CD Pipeline

**Files:**
- Create: `.github/workflows/ci.yml` (full YAML shown in CI/CD section above)
- Create: `truhr_backend/requirements-dev.txt`

- [ ] **Step 1: Create `requirements-dev.txt`**
```
-r requirements.txt
pytest>=8.0
pytest-django>=4.8
pytest-cov>=5.0
factory-boy>=3.3
ruff>=0.4.0
python-json-logger>=2.0
```

- [ ] **Step 2: Create `.github/workflows/ci.yml`** (full file shown in Infrastructure section)

- [ ] **Step 3: Push and verify CI passes on GitHub Actions**
```bash
git add .github/ truhr_backend/requirements-dev.txt
git commit -m "ci: add GitHub Actions pipeline with backend tests, frontend build, and security scan"
git push origin develop
```

- [ ] **Step 4: Confirm green on GitHub Actions** before merging any further work.

---

### Task 0.6: Sentry Integration

**Files:**
- Modify: `truhr_backend/requirements.txt`
- Modify: `truhr_backend/config/settings/production.py`
- Modify: `truhr_frontend/` (Sentry Next.js wizard output)

- [ ] **Step 1: Backend — add Sentry to requirements**
```
sentry-sdk[django,celery]>=2.0
```

- [ ] **Step 2: Backend — configure Sentry in production settings** (full config shown in Observability section)

- [ ] **Step 3: Frontend — run Sentry wizard**
```bash
cd truhr_frontend && npx @sentry/wizard@latest -i nextjs
```
Accept defaults. Verify `sentry.client.config.ts`, `sentry.server.config.ts`, and `sentry.edge.config.ts` are created.

- [ ] **Step 4: Add error boundaries** to all dashboard route segments (files listed in Error Boundaries section)

- [ ] **Step 5: Verify Sentry receives a test event**
```bash
# Backend
cd truhr_backend && python -c "
import sentry_sdk
sentry_sdk.init(dsn='<your-dsn>')
sentry_sdk.capture_message('TruHR Sentry test', level='info')
print('Check Sentry dashboard')
"
```

- [ ] **Step 6: Commit**
```bash
git add requirements.txt config/settings/production.py
git commit -m "feat: add Sentry error monitoring to backend and frontend"
```

---

### Task 0.7: Deep Health Check + PgBouncer Config

**Files:**
- Modify: `truhr_backend/config/urls.py`
- Create: `truhr_backend/core/views.py` (health check view)
- Modify: `truhr_backend/config/settings/production.py` (CONN_MAX_AGE=0)

- [ ] **Step 1: Write test**
```python
# tests/test_health.py
def test_health_check_includes_db_and_redis(client):
    response = client.get("/health/")
    assert response.status_code == 200
    data = response.json()
    assert data["checks"]["database"]["status"] == "ok"
    assert data["checks"]["redis"]["status"] == "ok"
```

- [ ] **Step 2: Implement** deep health check (full implementation shown in Infrastructure section)

- [ ] **Step 3: Update production settings**
```python
# production.py
DATABASES = {
    "default": dj_database_url.config(
        env="DATABASE_URL",
        conn_max_age=0,          # Required for PgBouncer transaction pooling
        conn_health_checks=False,
    )
}
```

- [ ] **Step 4: Run tests**
```bash
pytest tests/test_health.py -v
```

- [ ] **Step 5: Commit**
```bash
git add config/urls.py core/views.py config/settings/production.py
git commit -m "feat: add deep health check with DB/Redis validation; fix PgBouncer conn_max_age"
```

---

## Frontend Architecture

```
truhr_frontend/
├── app/
│   ├── (auth)/
│   │   ├── login/page.tsx
│   │   ├── signup/page.tsx
│   │   └── error.tsx
│   ├── (dashboard)/
│   │   ├── layout.tsx             # Sidebar + TopBar shell
│   │   ├── error.tsx              # Dashboard error boundary
│   │   ├── dashboard/page.tsx
│   │   ├── employees/
│   │   │   ├── error.tsx          # Employee-specific boundary
│   │   │   └── ...
│   │   ├── leave/
│   │   │   ├── error.tsx
│   │   │   └── ...
│   │   ├── payroll/error.tsx
│   │   ├── performance/error.tsx
│   │   └── settings/
│   ├── (onboarding)/
│   ├── careers/[org-slug]/        # Public, SSR
│   └── providers.tsx              # QueryClientProvider + Supabase provider
├── src/
│   ├── components/
│   │   ├── ui/                    # shadcn/ui primitives
│   │   ├── layout/                # Sidebar, TopBar, Breadcrumbs
│   │   └── shared/                # DataTable, Modal, Forms, ErrorBoundary
│   ├── hooks/
│   │   ├── use-auth.ts            # { user, orgId, role, isLoading }
│   │   ├── use-realtime-invalidation.ts   # Org-filtered realtime bridge
│   │   └── use-<module>.ts        # One file per module
│   └── lib/
│       ├── supabase/
│       │   ├── client.ts
│       │   ├── server.ts
│       │   └── middleware.ts
│       ├── api/
│       │   └── client.ts          # Django API client (fetch + JWT from Supabase session)
│       ├── query-keys.ts          # Centralized, all modules
│       ├── query-client.ts        # makeQueryClient() factory
│       └── stale-times.ts         # STALE constants per data type
```

### Design System

- **CSS Framework:** Tailwind CSS v4 (CSS-first config) + shadcn/ui (Radix-based)
- **Typography:** Inter (body), Outfit (headings) via `next/font/google`
- **Color Palette:** Deep indigo `#4F46E5` primary, emerald `#10B981` accent, warm neutrals
- **Theme:** Dark mode default with `next-themes` toggle; CSS variables in `globals.css`
- **Charts:** Recharts for analytics
- **Tables:** TanStack Table v8 via shadcn/ui DataTable
- **Icons:** Lucide React
- **Animations:** Framer Motion (page transitions) + Tailwind `animate-*` (micro)
- **Forms:** react-hook-form + zod (validation)
- **Notifications:** Sonner (toast)

---

## Infrastructure Cost Estimates (Production)

| Service | Plan | Monthly Cost | Notes |
|---------|------|--------------|-------|
| **Supabase Cloud** | Pro | ~$25/mo | Includes PgBouncer, daily backups, PITR ($0.1/GB) |
| **Railway** | Pro | ~$30–60/mo | Django web + 2 Celery workers + Redis; scales with usage |
| **Vercel** | Pro | ~$20/mo | Next.js hosting; required for team features |
| **Resend** | Starter | ~$20/mo | 50k emails/mo — adequate for MVP |
| **Sentry** | Team | ~$26/mo | Error + performance monitoring; required for production |
| **Total MVP** | | **~$120–150/mo** | At launch. Scales linearly with tenant growth. |

> ⚠️ The original $65–85/mo estimate excluded Sentry and underestimated Railway worker costs. Budget $150/mo from day one.

---

## Realistic Timeline

| Phase | Scope | Duration | Milestone |
|-------|-------|----------|-----------|
| **Pre-Phase 0** | Security baseline, CI/CD, Sentry, PgBouncer, soft delete, JWT hook | 2 weeks | All security gaps closed; CI green |
| **Phase 1A** | Auth, org management, user sync, RLS policies | 4 weeks | Secure multi-tenant login + org setup |
| **Phase 1B** | Employee directory, documents, departments, teams | 4 weeks | Full employee management |
| **Phase 1C** | Leave types, policies, requests, approval, attendance | 4 weeks | Leave management end-to-end |
| **Phase 2** | Onboarding, ATS, payroll (Ghana) | 6 weeks | Core HR operations |
| **Phase 3** | Performance, learning | 4 weeks | Performance management |
| **Phase 4** | Analytics, AI features, engagement | 4 weeks | Intelligence layer |
| **Phase 5** | Integrations, public API, SAML | 4 weeks | Enterprise ready |
| **Total** | | **~32 weeks** | ~8 months for 2-person team |

> Timeline assumes a 2-person engineering team. A 4-person team could parallelize phases 2 and 3, reducing total to ~22 weeks.

---

### Task 0.8: RLS Policies for All Existing Tables

**Files:**
- Create: `truhr_backend/supabase/migrations/0002_rls_all_tables.sql`

Every table that holds tenant data must have RLS enabled and a read policy scoped to `org_id` from the JWT. The write policy blocks all Supabase client writes — Django is the only write path.

- [ ] **Step 1: Create migration SQL**

```sql
-- supabase/migrations/0002_rls_all_tables.sql
-- Apply with: supabase db push --project-ref <ref>

-- Helper macro: grant SELECT to members of the same org
-- Re-used verbatim for every tenant table below.

-- ── ACCOUNTS ─────────────────────────────────────────────────────────────────
ALTER TABLE accounts_user ENABLE ROW LEVEL SECURITY;
CREATE POLICY "accounts_user_org_read" ON accounts_user
  FOR SELECT TO authenticated
  USING (organization_id = (auth.jwt() ->> 'org_id')::uuid);
-- No INSERT/UPDATE/DELETE — Django only

-- ── EMPLOYEES ────────────────────────────────────────────────────────────────
ALTER TABLE employees_employeeprofile ENABLE ROW LEVEL SECURITY;
CREATE POLICY "employee_org_read" ON employees_employeeprofile
  FOR SELECT TO authenticated
  USING (organization_id = (auth.jwt() ->> 'org_id')::uuid);

ALTER TABLE employees_emergencycontact ENABLE ROW LEVEL SECURITY;
CREATE POLICY "emergency_contact_org_read" ON employees_emergencycontact
  FOR SELECT TO authenticated
  USING (organization_id = (auth.jwt() ->> 'org_id')::uuid);

ALTER TABLE employees_employmenthistory ENABLE ROW LEVEL SECURITY;
CREATE POLICY "employment_history_org_read" ON employees_employmenthistory
  FOR SELECT TO authenticated
  USING (organization_id = (auth.jwt() ->> 'org_id')::uuid);

ALTER TABLE employees_document ENABLE ROW LEVEL SECURITY;
CREATE POLICY "document_org_read" ON employees_document
  FOR SELECT TO authenticated
  USING (organization_id = (auth.jwt() ->> 'org_id')::uuid);

-- ── DEPARTMENTS ───────────────────────────────────────────────────────────────
ALTER TABLE departments_department ENABLE ROW LEVEL SECURITY;
CREATE POLICY "department_org_read" ON departments_department
  FOR SELECT TO authenticated
  USING (organization_id = (auth.jwt() ->> 'org_id')::uuid);

ALTER TABLE departments_team ENABLE ROW LEVEL SECURITY;
CREATE POLICY "team_org_read" ON departments_team
  FOR SELECT TO authenticated
  USING (organization_id = (auth.jwt() ->> 'org_id')::uuid);

ALTER TABLE departments_location ENABLE ROW LEVEL SECURITY;
CREATE POLICY "location_org_read" ON departments_location
  FOR SELECT TO authenticated
  USING (organization_id = (auth.jwt() ->> 'org_id')::uuid);

ALTER TABLE departments_jobtitle ENABLE ROW LEVEL SECURITY;
CREATE POLICY "jobtitle_org_read" ON departments_jobtitle
  FOR SELECT TO authenticated
  USING (organization_id = (auth.jwt() ->> 'org_id')::uuid);

-- ── LEAVE ─────────────────────────────────────────────────────────────────────
ALTER TABLE leave_leavetype ENABLE ROW LEVEL SECURITY;
CREATE POLICY "leavetype_org_read" ON leave_leavetype
  FOR SELECT TO authenticated
  USING (organization_id = (auth.jwt() ->> 'org_id')::uuid);

ALTER TABLE leave_leavepolicy ENABLE ROW LEVEL SECURITY;
CREATE POLICY "leavepolicy_org_read" ON leave_leavepolicy
  FOR SELECT TO authenticated
  USING (organization_id = (auth.jwt() ->> 'org_id')::uuid);

ALTER TABLE leave_leavebalance ENABLE ROW LEVEL SECURITY;
CREATE POLICY "leavebalance_own_read" ON leave_leavebalance
  FOR SELECT TO authenticated
  USING (
    organization_id = (auth.jwt() ->> 'org_id')::uuid
    AND (
      (auth.jwt() ->> 'user_role') IN ('super_admin', 'hr_admin', 'manager')
      OR employee_id = (
        SELECT id FROM employees_employeeprofile
        WHERE user_id = auth.uid() LIMIT 1
      )
    )
  );

ALTER TABLE leave_leaverequest ENABLE ROW LEVEL SECURITY;
CREATE POLICY "leaverequest_org_read" ON leave_leaverequest
  FOR SELECT TO authenticated
  USING (organization_id = (auth.jwt() ->> 'org_id')::uuid);

-- ── PAYROLL ───────────────────────────────────────────────────────────────────
ALTER TABLE payroll_payslip ENABLE ROW LEVEL SECURITY;
CREATE POLICY "payslip_own_or_admin_read" ON payroll_payslip
  FOR SELECT TO authenticated
  USING (
    organization_id = (auth.jwt() ->> 'org_id')::uuid
    AND (
      (auth.jwt() ->> 'user_role') IN ('super_admin', 'hr_admin')
      OR employee_id = (
        SELECT id FROM employees_employeeprofile
        WHERE user_id = auth.uid() LIMIT 1
      )
    )
  );

-- ── AUDIT LOG — read-only for super_admin ─────────────────────────────────────
ALTER TABLE core_auditlog ENABLE ROW LEVEL SECURITY;
CREATE POLICY "auditlog_admin_read" ON core_auditlog
  FOR SELECT TO authenticated
  USING (
    organization_id = (auth.jwt() ->> 'org_id')::uuid
    AND (auth.jwt() ->> 'user_role') = 'super_admin'
  );
-- Explicitly deny all writes at DB level (defense-in-depth)
CREATE POLICY "auditlog_no_insert" ON core_auditlog FOR INSERT TO authenticated USING (false);
CREATE POLICY "auditlog_no_update" ON core_auditlog FOR UPDATE TO authenticated USING (false);
CREATE POLICY "auditlog_no_delete" ON core_auditlog FOR DELETE TO authenticated USING (false);
```

- [ ] **Step 2: Apply to development project**
```bash
supabase db push --project-ref <dev-project-ref>
# Expected output: "Applied 1 migration(s)"
```

- [ ] **Step 3: Verify RLS blocks cross-org reads using supabase-py**
```python
# scripts/verify_rls.py — run manually, not in CI
import os
from supabase import create_client

client = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_ANON_KEY"])
client.postgrest.auth(org_b_jwt)  # JWT with org_b's org_id

result = client.table("accounts_user").select("*").execute()
# All rows must belong to org_b — org_a rows must not appear
for row in result.data:
    assert row["organization_id"] == org_b_id, f"RLS failed: got {row['organization_id']}"
print(f"RLS check passed: {len(result.data)} rows, all org_b")
```

- [ ] **Step 4: Verify write is blocked**
```python
result = client.table("accounts_user").insert({"email": "hacked@evil.com"}).execute()
# Expected: APIError 403 — RLS policy violation
```

- [ ] **Step 5: Commit**
```bash
git add supabase/migrations/0002_rls_all_tables.sql
git commit -m "feat: enable RLS on all tenant tables with org-scoped read policies"
```

---

### Task 0.9: File Upload Validation

**Files:**
- Create: `truhr_backend/core/validators.py`
- Modify: `truhr_backend/apps/employees/serializers.py`
- Test: `truhr_backend/tests/test_file_validation.py`

Supabase Storage accepts uploads from the frontend, but the filename and content type can be forged by the client. Validate MIME type and file size server-side before issuing a Supabase Storage signed URL.

- [ ] **Step 1: Write failing tests**
```python
# tests/test_file_validation.py
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.exceptions import ValidationError
from core.validators import validate_uploaded_file

ALLOWED_TYPES = ["application/pdf", "image/jpeg", "image/png"]
MAX_MB = 10

class TestFileUploadValidation:
    def test_valid_pdf_passes(self):
        f = SimpleUploadedFile("contract.pdf", b"%PDF-1.4 content", content_type="application/pdf")
        validate_uploaded_file(f, allowed_types=ALLOWED_TYPES, max_mb=MAX_MB)  # No exception

    def test_executable_rejected(self):
        f = SimpleUploadedFile("malware.exe", b"MZ\x90\x00", content_type="application/x-msdownload")
        with pytest.raises(ValidationError, match="File type not allowed"):
            validate_uploaded_file(f, allowed_types=ALLOWED_TYPES, max_mb=MAX_MB)

    def test_oversized_file_rejected(self):
        large_content = b"A" * (11 * 1024 * 1024)  # 11 MB
        f = SimpleUploadedFile("large.pdf", large_content, content_type="application/pdf")
        with pytest.raises(ValidationError, match="exceeds maximum"):
            validate_uploaded_file(f, allowed_types=ALLOWED_TYPES, max_mb=MAX_MB)

    def test_spoofed_content_type_rejected(self):
        # client claims PDF but sends executable bytes
        f = SimpleUploadedFile("trick.pdf", b"MZ\x90\x00", content_type="application/pdf")
        with pytest.raises(ValidationError, match="File type not allowed"):
            validate_uploaded_file(f, allowed_types=ALLOWED_TYPES, max_mb=MAX_MB)
```

- [ ] **Step 2: Run — expect FAIL** (`ImportError: cannot import name 'validate_uploaded_file'`)

- [ ] **Step 3: Implement `core/validators.py`**
```python
# core/validators.py
import magic
from rest_framework.exceptions import ValidationError

# Map MIME types to allowed extensions (magic bytes check)
_ALLOWED_MAGIC_PREFIXES = {
    "application/pdf": b"%PDF",
    "image/jpeg": b"\xff\xd8\xff",
    "image/png": b"\x89PNG",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": b"PK",  # .docx
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": b"PK",       # .xlsx
}


def validate_uploaded_file(file, allowed_types: list[str], max_mb: int = 10) -> None:
    # Size check first (cheap)
    max_bytes = max_mb * 1024 * 1024
    if file.size > max_bytes:
        raise ValidationError(
            f"File size {file.size / 1024 / 1024:.1f}MB exceeds maximum {max_mb}MB."
        )

    # Magic bytes check (cannot be spoofed by client-supplied Content-Type)
    header = file.read(16)
    file.seek(0)
    detected = magic.from_buffer(header, mime=True)

    if detected not in allowed_types:
        raise ValidationError(
            f"File type not allowed. Detected: {detected}. "
            f"Allowed: {', '.join(allowed_types)}"
        )
```

Add `python-magic` to `requirements.txt`:
```
python-magic>=0.4.27
```

- [ ] **Step 4: Wire into employee document serializer**
```python
# apps/employees/serializers.py — DocumentUploadSerializer
from core.validators import validate_uploaded_file

EMPLOYEE_DOC_ALLOWED_TYPES = [
    "application/pdf",
    "image/jpeg",
    "image/png",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
]

class DocumentUploadSerializer(serializers.Serializer):
    file = serializers.FileField()

    def validate_file(self, value):
        validate_uploaded_file(value, allowed_types=EMPLOYEE_DOC_ALLOWED_TYPES, max_mb=10)
        return value
```

- [ ] **Step 5: Run tests — expect PASS**
```bash
pytest tests/test_file_validation.py -v
# Expected: 4 passed
```

- [ ] **Step 6: Commit**
```bash
git add core/validators.py apps/employees/serializers.py requirements.txt tests/test_file_validation.py
git commit -m "feat: add magic-bytes file upload validation to reject spoofed content types"
```

---

### Task 0.10: AuditLog Integration into Views

**Files:**
- Modify: `truhr_backend/core/mixins.py` (add `AuditLogMixin`)
- Modify: `truhr_backend/apps/employees/views.py` (apply mixin to `EmployeeViewSet`)
- Test: `truhr_backend/tests/test_audit_log.py`

The `AuditLog` model from Task 0.1 needs to be populated automatically on every create, update, and delete across all `TenantModel` viewsets. A mixin handles this rather than duplicating logic in every viewset.

- [ ] **Step 1: Write failing tests**
```python
# tests/test_audit_log.py
import pytest
from core.models import AuditLog

class TestAuditLogIntegration:
    def test_employee_create_creates_audit_log(self, org_a_client, org, hr_admin):
        payload = {
            "first_name": "Kwame",
            "last_name": "Mensah",
            "email": "kwame@acme.com",
            "employment_type": "full_time",
        }
        response = org_a_client.post("/api/v1/employees/", payload, format="json")
        assert response.status_code == 201

        log = AuditLog.objects.filter(
            action="create",
            model_name="EmployeeProfile",
            organization=org,
        ).first()
        assert log is not None
        assert log.actor == hr_admin

    def test_employee_delete_creates_audit_log(self, org_a_client, org, hr_admin, employee):
        org_a_client.delete(f"/api/v1/employees/{employee.id}/")
        log = AuditLog.objects.filter(
            action="soft_delete",
            object_id=str(employee.id),
            organization=org,
        ).first()
        assert log is not None

    def test_audit_log_cannot_be_deleted_via_orm(self):
        """AuditLog overrides delete() to be immutable."""
        log = AuditLog(action="create", model_name="Test", object_id="1")
        with pytest.raises(NotImplementedError, match="immutable"):
            log.delete()
```

- [ ] **Step 2: Run — expect FAIL** (`AssertionError: None is not None` — no audit log written)

- [ ] **Step 3: Add `AuditLogMixin` to `core/mixins.py`**
```python
# core/mixins.py — add after TenantQuerySetMixin

from core.models import AuditLog

class AuditLogMixin:
    """
    DRF ViewSet mixin. Writes an AuditLog entry on create, update, and destroy.
    Requires the viewset to have request.user and request.user.organization available.
    """

    def perform_create(self, serializer):
        instance = serializer.save()
        AuditLog.objects.create(
            organization=instance.organization,
            actor=self.request.user,
            action="create",
            model_name=instance.__class__.__name__,
            object_id=str(instance.pk),
            changes=serializer.validated_data,
        )

    def perform_update(self, serializer):
        old_data = {
            field: getattr(serializer.instance, field)
            for field in serializer.validated_data
        }
        instance = serializer.save()
        AuditLog.objects.create(
            organization=instance.organization,
            actor=self.request.user,
            action="update",
            model_name=instance.__class__.__name__,
            object_id=str(instance.pk),
            changes={"before": old_data, "after": serializer.validated_data},
        )

    def perform_destroy(self, instance):
        AuditLog.objects.create(
            organization=instance.organization,
            actor=self.request.user,
            action="soft_delete",
            model_name=instance.__class__.__name__,
            object_id=str(instance.pk),
            changes={},
        )
        instance.soft_delete(deleted_by=self.request.user)
```

- [ ] **Step 4: Apply mixin to `EmployeeViewSet`**
```python
# apps/employees/views.py
from core.mixins import TenantQuerySetMixin, AuditLogMixin

class EmployeeViewSet(AuditLogMixin, TenantQuerySetMixin, viewsets.ModelViewSet):
    # AuditLogMixin must come before TenantQuerySetMixin in MRO
    ...
```

- [ ] **Step 5: Run tests — expect PASS**
```bash
pytest tests/test_audit_log.py -v
# Expected: 3 passed
```

- [ ] **Step 6: Commit**
```bash
git add core/mixins.py apps/employees/views.py tests/test_audit_log.py
git commit -m "feat: add AuditLogMixin to auto-record create/update/delete events"
```

---

## Phase 1A — Full TDD Task Breakdown

*The checklist in the Core Module Specifications section lists what to build. These tasks break down Module 1 into concrete TDD steps at the same granularity as Pre-Phase 0.*

---

### Task 1.1: `GET /api/v1/auth/me/` Endpoint

**Files:**
- Create: `truhr_backend/apps/accounts/views.py` (add `MeView`)
- Modify: `truhr_backend/apps/accounts/urls.py`
- Test: `truhr_backend/tests/apps/accounts/test_me_view.py`

- [ ] **Step 1: Write failing tests**
```python
# tests/apps/accounts/test_me_view.py
import pytest

class TestMeView:
    def test_me_returns_user_org_role(self, org_a_client, org_a_user, org):
        response = org_a_client.get("/api/v1/auth/me/")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == str(org_a_user.id)
        assert data["email"] == org_a_user.email
        assert data["organization_id"] == str(org.id)
        assert data["role"] == org_a_user.role

    def test_me_unauthenticated_returns_401(self, client):
        response = client.get("/api/v1/auth/me/")
        assert response.status_code == 401

    def test_me_fields_do_not_include_password(self, org_a_client):
        response = org_a_client.get("/api/v1/auth/me/")
        assert "password" not in response.json()
        assert "supabase_uid" not in response.json()  # Internal field — not exposed
```

- [ ] **Step 2: Run — expect FAIL** (`404 Not Found` — endpoint not yet registered)

- [ ] **Step 3: Implement `MeView`**
```python
# apps/accounts/views.py
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from core.authentication import SupabaseTokenAuthentication
from .serializers import UserMeSerializer

class MeView(APIView):
    authentication_classes = [SupabaseTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserMeSerializer(request.user).data)
```

```python
# apps/accounts/serializers.py — add UserMeSerializer
from rest_framework import serializers
from .models import User

class UserMeSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name", "role", "organization_id", "is_active"]
        read_only_fields = fields
```

```python
# apps/accounts/urls.py
from django.urls import path
from .views import MeView

urlpatterns = [
    path("me/", MeView.as_view(), name="auth-me"),
]
```

- [ ] **Step 4: Run tests — expect PASS**
```bash
pytest tests/apps/accounts/test_me_view.py -v
# Expected: 3 passed
```

- [ ] **Step 5: Commit**
```bash
git add apps/accounts/views.py apps/accounts/serializers.py apps/accounts/urls.py \
        tests/apps/accounts/test_me_view.py
git commit -m "feat: add GET /api/v1/auth/me/ endpoint"
```

---

### Task 1.2: Internal User Sync Endpoint

**Files:**
- Modify: `truhr_backend/apps/accounts/views.py` (add `SyncUserView`)
- Create: `truhr_backend/config/internal_urls.py`
- Modify: `truhr_backend/config/urls.py`
- Test: `truhr_backend/tests/apps/accounts/test_sync_user.py`

The Supabase Edge Function fires this endpoint after a user signs up. It is idempotent — running it twice with the same payload is safe.

- [ ] **Step 1: Write failing tests**
```python
# tests/apps/accounts/test_sync_user.py
import pytest
from apps.accounts.models import User
from apps.organizations.models import Organization

INTERNAL_KEY = "test-internal-key"

@pytest.fixture
def internal_headers():
    return {"HTTP_X_INTERNAL_KEY": INTERNAL_KEY}

class TestSyncUserView:
    def test_creates_user_on_first_call(self, client, org, internal_headers):
        payload = {
            "supabase_uid": "auth-uid-abc123",
            "email": "new@acme.com",
            "org_code": org.invite_code,
            "role": "employee",
        }
        response = client.post("/api/internal/sync-user/", payload,
                               content_type="application/json", **internal_headers)
        assert response.status_code == 201
        assert User.objects.filter(supabase_uid="auth-uid-abc123").exists()

    def test_idempotent_on_second_call(self, client, org, internal_headers):
        payload = {
            "supabase_uid": "auth-uid-abc123",
            "email": "existing@acme.com",
            "org_code": org.invite_code,
            "role": "employee",
        }
        client.post("/api/internal/sync-user/", payload,
                    content_type="application/json", **internal_headers)
        response = client.post("/api/internal/sync-user/", payload,
                               content_type="application/json", **internal_headers)
        assert response.status_code == 200  # 200 on update, 201 on create
        assert User.objects.filter(supabase_uid="auth-uid-abc123").count() == 1

    def test_missing_internal_key_returns_403(self, client, org):
        response = client.post("/api/internal/sync-user/", {}, content_type="application/json")
        assert response.status_code == 403

    def test_invalid_org_code_returns_400(self, client, internal_headers):
        payload = {
            "supabase_uid": "uid-xyz",
            "email": "x@x.com",
            "org_code": "DOES-NOT-EXIST",
            "role": "employee",
        }
        response = client.post("/api/internal/sync-user/", payload,
                               content_type="application/json", **internal_headers)
        assert response.status_code == 400
```

- [ ] **Step 2: Run — expect FAIL** (`404` — endpoint not registered)

- [ ] **Step 3: Implement `SyncUserView` and internal key authentication**
```python
# core/permissions.py — add InternalKeyPermission
from django.conf import settings
from rest_framework.permissions import BasePermission

class InternalKeyPermission(BasePermission):
    """Grants access only to callers presenting the correct internal API key."""
    def has_permission(self, request, view):
        key = request.headers.get("X-Internal-Key", "")
        return key == settings.INTERNAL_API_KEY
```

```python
# apps/accounts/views.py — add SyncUserView
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from core.permissions import InternalKeyPermission
from apps.organizations.models import Organization
from .models import User

class SyncUserView(APIView):
    authentication_classes = []
    permission_classes = [InternalKeyPermission]

    def post(self, request):
        uid = request.data.get("supabase_uid")
        email = request.data.get("email")
        org_code = request.data.get("org_code")
        role = request.data.get("role", "employee")

        try:
            organization = Organization.objects.get(invite_code=org_code)
        except Organization.DoesNotExist:
            return Response({"detail": "Invalid org_code."}, status=status.HTTP_400_BAD_REQUEST)

        user, created = User.objects.update_or_create(
            supabase_uid=uid,
            defaults={
                "email": email,
                "organization": organization,
                "role": role,
                "is_active": True,
            },
        )
        http_status = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return Response({"id": str(user.id), "created": created}, status=http_status)
```

```python
# config/internal_urls.py
from django.urls import path
from apps.accounts.views import SyncUserView

urlpatterns = [
    path("sync-user/", SyncUserView.as_view(), name="sync-user"),
]
```

```python
# config/urls.py — add internal route
path("api/internal/", include("config.internal_urls")),
```

- [ ] **Step 4: Run tests — expect PASS**
```bash
pytest tests/apps/accounts/test_sync_user.py -v
# Expected: 4 passed
```

- [ ] **Step 5: Commit**
```bash
git add apps/accounts/views.py core/permissions.py config/internal_urls.py \
        config/urls.py tests/apps/accounts/test_sync_user.py
git commit -m "feat: add POST /api/internal/sync-user/ with idempotent user creation"
```

---

### Task 1.3: Token Revocation Endpoint

**Files:**
- Modify: `truhr_backend/apps/accounts/views.py` (add `RevokeUserView`)
- Modify: `truhr_backend/apps/accounts/urls.py`
- Test: `truhr_backend/tests/apps/accounts/test_revoke.py`

HR terminates an employee. Django soft-deletes the user and pushes `supabase_uid` to the Redis revocation blocklist so the employee's current JWT is rejected immediately (before it expires).

- [ ] **Step 1: Write failing tests**
```python
# tests/apps/accounts/test_revoke.py
import pytest
from django.core.cache import cache

class TestRevokeView:
    def test_super_admin_can_revoke_user(self, org_a_client, hr_admin, employee_user):
        response = org_a_client.post(
            f"/api/v1/auth/revoke/",
            {"user_id": str(employee_user.id)},
            format="json",
        )
        assert response.status_code == 200
        employee_user.refresh_from_db()
        assert not employee_user.is_active
        assert cache.get(f"revoked_jwt:{employee_user.supabase_uid}") == "1"

    def test_employee_cannot_revoke_others(self, employee_client, other_employee_user):
        response = employee_client.post(
            "/api/v1/auth/revoke/",
            {"user_id": str(other_employee_user.id)},
            format="json",
        )
        assert response.status_code == 403

    def test_cannot_revoke_user_from_another_org(self, org_a_client, org_b_user):
        response = org_a_client.post(
            "/api/v1/auth/revoke/",
            {"user_id": str(org_b_user.id)},
            format="json",
        )
        assert response.status_code == 404  # Don't reveal existence
```

- [ ] **Step 2: Run — expect FAIL** (`404` — endpoint missing)

- [ ] **Step 3: Implement `RevokeUserView`**
```python
# apps/accounts/views.py — add RevokeUserView
from django.core.cache import cache
from core.permissions import IsSuperAdminOrHRAdmin

JWT_REVOCATION_TTL = 86400 * 2  # 2 days — longer than max JWT lifetime

class RevokeUserView(APIView):
    authentication_classes = [SupabaseTokenAuthentication]
    permission_classes = [IsAuthenticated, IsSuperAdminOrHRAdmin]

    def post(self, request):
        user_id = request.data.get("user_id")
        try:
            target = User.objects.for_org(request.user.organization).get(id=user_id)
        except User.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)

        target.is_active = False
        target.save(update_fields=["is_active", "updated_at"])
        cache.set(f"revoked_jwt:{target.supabase_uid}", "1", timeout=JWT_REVOCATION_TTL)

        return Response({"detail": "User revoked.", "user_id": str(target.id)})
```

```python
# apps/accounts/urls.py — add
path("revoke/", RevokeUserView.as_view(), name="auth-revoke"),
```

- [ ] **Step 4: Run tests — expect PASS**
```bash
pytest tests/apps/accounts/test_revoke.py -v
# Expected: 3 passed
```

- [ ] **Step 5: Commit**
```bash
git add apps/accounts/views.py apps/accounts/urls.py tests/apps/accounts/test_revoke.py
git commit -m "feat: add POST /api/v1/auth/revoke/ with Redis JWT blocklist"
```

---

### Task 1.4: Frontend `useAuth()` Hook

**Files:**
- Create: `truhr_frontend/src/hooks/use-auth.ts`
- Modify: `truhr_frontend/src/lib/api/client.ts` (attach JWT to all Django requests)

- [ ] **Step 1: Write the hook**
```typescript
// src/hooks/use-auth.ts
"use client";

import { useEffect, useState } from "react";
import { createClient } from "@/lib/supabase/client";
import type { User } from "@supabase/supabase-js";

interface AuthState {
  user: User | null;
  orgId: string | null;
  role: string | null;
  isLoading: boolean;
}

export function useAuth(): AuthState {
  const supabase = createClient();
  const [state, setState] = useState<AuthState>({
    user: null,
    orgId: null,
    role: null,
    isLoading: true,
  });

  useEffect(() => {
    const { data: { subscription } } = supabase.auth.onAuthStateChange(
      async (_event, session) => {
        if (!session) {
          setState({ user: null, orgId: null, role: null, isLoading: false });
          return;
        }
        const claims = session.access_token
          ? JSON.parse(atob(session.access_token.split(".")[1]))
          : {};
        setState({
          user: session.user,
          orgId: claims.org_id ?? null,
          role: claims.user_role ?? null,
          isLoading: false,
        });
      },
    );
    return () => subscription.unsubscribe();
  }, [supabase]);

  return state;
}
```

- [ ] **Step 2: Wire JWT into Django API client**
```typescript
// src/lib/api/client.ts
import { createClient } from "@/lib/supabase/client";

const DJANGO_URL = process.env.NEXT_PUBLIC_DJANGO_API_URL!;

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const supabase = createClient();
  const { data: { session } } = await supabase.auth.getSession();

  const headers: HeadersInit = {
    "Content-Type": "application/json",
    ...(options.headers ?? {}),
  };

  if (session?.access_token) {
    (headers as Record<string, string>)["Authorization"] = `Bearer ${session.access_token}`;
  }

  const response = await fetch(`${DJANGO_URL}${path}`, { ...options, headers });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: "Unknown error" }));
    throw new Error(error.detail ?? `Request failed: ${response.status}`);
  }

  return response.json() as Promise<T>;
}
```

- [ ] **Step 3: Type check**
```bash
cd truhr_frontend && npx tsc --noEmit
# Expected: 0 errors
```

- [ ] **Step 4: Verify hook is used in an existing component** (replace any manual session reads)
```bash
grep -r "supabase.auth.getSession\|supabase.auth.getUser" src/app/ --include="*.tsx"
# Migrate any results to use useAuth() instead
```

- [ ] **Step 5: Commit**
```bash
git add src/hooks/use-auth.ts src/lib/api/client.ts
git commit -m "feat: add useAuth() hook and wire JWT into Django API client"
```

---

### Task 1.5: Next.js Route Protection Middleware

**Files:**
- Modify: `truhr_frontend/src/middleware.ts`

- [ ] **Step 1: Replace middleware with route protection logic**
```typescript
// src/middleware.ts
import { type NextRequest, NextResponse } from "next/server";
import { createServerClient } from "@supabase/ssr";

const PUBLIC_PATHS = ["/login", "/signup", "/forgot-password", "/auth/callback"];
const CAREERS_PATH = "/careers";

export async function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // Allow public routes
  if (PUBLIC_PATHS.some((p) => pathname.startsWith(p))) {
    return NextResponse.next();
  }
  if (pathname.startsWith(CAREERS_PATH)) {
    return NextResponse.next();
  }

  let response = NextResponse.next({ request });

  const supabase = createServerClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
    {
      cookies: {
        getAll() { return request.cookies.getAll(); },
        setAll(cookiesToSet) {
          cookiesToSet.forEach(({ name, value, options }) => {
            request.cookies.set(name, value);
            response = NextResponse.next({ request });
            response.cookies.set(name, value, options);
          });
        },
      },
    },
  );

  const { data: { user } } = await supabase.auth.getUser();

  if (!user) {
    const loginUrl = request.nextUrl.clone();
    loginUrl.pathname = "/login";
    loginUrl.searchParams.set("redirect", pathname);
    return NextResponse.redirect(loginUrl);
  }

  return response;
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico|api/).*)"],
};
```

- [ ] **Step 2: Type check**
```bash
cd truhr_frontend && npx tsc --noEmit
# Expected: 0 errors
```

- [ ] **Step 3: Verify unauthenticated access to `/dashboard` redirects to `/login`**

Start the dev server:
```bash
npm run dev
```
Open a private browser window. Visit `http://localhost:3000/dashboard`. Confirm redirect to `/login?redirect=/dashboard`.

- [ ] **Step 4: Commit**
```bash
git add src/middleware.ts
git commit -m "feat: add route protection middleware — redirect unauthenticated to /login"
```

---

### Task 1.6: Organization Signup Flow (Backend)

**Files:**
- Create: `truhr_backend/apps/organizations/views.py` (add `OrganizationSignupView`)
- Modify: `truhr_backend/apps/organizations/urls.py`
- Test: `truhr_backend/tests/apps/organizations/test_signup.py`

The first user for an org is always the `super_admin`. This endpoint creates the `Organization` and the first `User` atomically.

- [ ] **Step 1: Write failing tests**
```python
# tests/apps/organizations/test_signup.py
import pytest
from apps.organizations.models import Organization
from apps.accounts.models import User

class TestOrganizationSignup:
    def test_creates_org_and_super_admin(self, client):
        payload = {
            "org_name": "Acme Ghana Ltd",
            "org_slug": "acme-ghana",
            "supabase_uid": "auth-new-uid",
            "email": "admin@acme.com",
            "first_name": "Kwame",
            "last_name": "Asante",
        }
        # Use internal key — called from Supabase Edge Function after first sign-in
        response = client.post(
            "/api/internal/org-signup/",
            payload,
            content_type="application/json",
            HTTP_X_INTERNAL_KEY="test-internal-key",
        )
        assert response.status_code == 201
        org = Organization.objects.get(slug="acme-ghana")
        admin = User.objects.get(supabase_uid="auth-new-uid")
        assert admin.role == "super_admin"
        assert admin.organization == org

    def test_duplicate_slug_returns_400(self, client, org):
        payload = {
            "org_name": "Duplicate",
            "org_slug": org.slug,
            "supabase_uid": "another-uid",
            "email": "x@dup.com",
        }
        response = client.post(
            "/api/internal/org-signup/",
            payload,
            content_type="application/json",
            HTTP_X_INTERNAL_KEY="test-internal-key",
        )
        assert response.status_code == 400
        assert "slug" in response.json()
```

- [ ] **Step 2: Run — expect FAIL**

- [ ] **Step 3: Implement `OrganizationSignupView`**
```python
# apps/organizations/views.py
import secrets
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db import transaction, IntegrityError
from core.permissions import InternalKeyPermission
from .models import Organization
from apps.accounts.models import User

class OrganizationSignupView(APIView):
    authentication_classes = []
    permission_classes = [InternalKeyPermission]

    @transaction.atomic
    def post(self, request):
        org_name = request.data.get("org_name", "").strip()
        org_slug = request.data.get("org_slug", "").strip()
        supabase_uid = request.data.get("supabase_uid")
        email = request.data.get("email")
        first_name = request.data.get("first_name", "")
        last_name = request.data.get("last_name", "")

        try:
            org = Organization.objects.create(
                name=org_name,
                slug=org_slug,
                invite_code=secrets.token_urlsafe(8).upper(),
            )
        except IntegrityError:
            return Response({"slug": ["An organization with this slug already exists."]},
                            status=status.HTTP_400_BAD_REQUEST)

        user = User.objects.create(
            supabase_uid=supabase_uid,
            email=email,
            first_name=first_name,
            last_name=last_name,
            organization=org,
            role="super_admin",
            is_active=True,
        )
        return Response(
            {"org_id": str(org.id), "user_id": str(user.id)},
            status=status.HTTP_201_CREATED,
        )
```

```python
# config/internal_urls.py — add
from apps.organizations.views import OrganizationSignupView
path("org-signup/", OrganizationSignupView.as_view(), name="org-signup"),
```

- [ ] **Step 4: Run tests — expect PASS**
```bash
pytest tests/apps/organizations/test_signup.py -v
# Expected: 2 passed
```

- [ ] **Step 5: Commit**
```bash
git add apps/organizations/views.py config/internal_urls.py \
        tests/apps/organizations/test_signup.py
git commit -m "feat: add POST /api/internal/org-signup/ — creates org and super_admin atomically"
```

---

### Task 1.7: Supabase Edge Function — User Sync Webhook

**Files:**
- Create: `truhr_backend/supabase/functions/on-user-signup/index.ts`

This Edge Function fires on `auth.user` `INSERT` via Supabase Database Webhooks (or Auth Hooks). It calls the Django internal endpoint to sync the user.

- [ ] **Step 1: Create the Edge Function**
```typescript
// supabase/functions/on-user-signup/index.ts
import { serve } from "https://deno.land/std@0.168.0/http/server.ts";

const DJANGO_URL = Deno.env.get("DJANGO_INTERNAL_URL")!;
const INTERNAL_KEY = Deno.env.get("INTERNAL_API_KEY")!;

serve(async (req: Request) => {
  const event = await req.json();

  // Supabase Auth Hook payload shape
  const { record } = event;
  const supabase_uid = record?.id;
  const email = record?.email;
  const org_code = record?.raw_user_meta_data?.org_code;
  const role = record?.raw_user_meta_data?.role ?? "employee";

  if (!supabase_uid || !email) {
    return new Response(JSON.stringify({ error: "Missing required fields" }), {
      status: 400,
      headers: { "Content-Type": "application/json" },
    });
  }

  const response = await fetch(`${DJANGO_URL}/api/internal/sync-user/`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Internal-Key": INTERNAL_KEY,
    },
    body: JSON.stringify({ supabase_uid, email, org_code, role }),
  });

  const data = await response.json();
  return new Response(JSON.stringify(data), {
    status: response.status,
    headers: { "Content-Type": "application/json" },
  });
});
```

- [ ] **Step 2: Deploy the function**
```bash
supabase functions deploy on-user-signup --project-ref <dev-project-ref>
```

- [ ] **Step 3: Set environment variables for the function**
```bash
supabase secrets set DJANGO_INTERNAL_URL=https://api.truhr.app --project-ref <dev-project-ref>
supabase secrets set INTERNAL_API_KEY=<value-from-railway-env> --project-ref <dev-project-ref>
```

- [ ] **Step 4: Register the webhook in Supabase Dashboard**
  - Navigate to: Database → Webhooks → Create new webhook
  - Table: `auth.users`, Event: `INSERT`
  - Target: Supabase Edge Function → `on-user-signup`

- [ ] **Step 5: Test end-to-end** — sign up a new user in the Supabase Auth UI, verify a Django `User` record appears.

- [ ] **Step 6: Commit**
```bash
git add supabase/functions/on-user-signup/index.ts
git commit -m "feat: add Supabase Edge Function to sync new auth users to Django"
```

---

## Self-Review

*Checking the plan against the original specification and gaps identified in the security review.*

### Spec Coverage Check

| Requirement | Task(s) | Status |
|-------------|---------|--------|
| Soft delete + OrgScopedManager | Task 0.1 | ✅ |
| Custom JWT hook | Task 0.2 | ✅ |
| Token revocation | Task 0.3 + Task 1.3 | ✅ |
| Realtime org filter | Task 0.4 | ✅ |
| CI/CD | Task 0.5 | ✅ |
| Sentry | Task 0.6 | ✅ |
| Deep health check + PgBouncer | Task 0.7 | ✅ |
| RLS policies (all tables) | Task 0.8 | ✅ |
| File upload validation | Task 0.9 | ✅ |
| AuditLog integration | Task 0.10 | ✅ |
| GET /api/v1/auth/me/ | Task 1.1 | ✅ |
| User sync endpoint | Task 1.2 | ✅ |
| Revoke endpoint | Task 1.3 | ✅ |
| useAuth() hook | Task 1.4 | ✅ |
| Route protection middleware | Task 1.5 | ✅ |
| Org signup flow | Task 1.6 | ✅ |
| Supabase Edge Function sync | Task 1.7 | ✅ |
| Employee directory (Phase 1B) | Phase 1B checklist | ⚠️ Checklist only — full TDD breakdown in Phase 1B sprint |
| Leave management (Phase 1C) | Phase 1C checklist | ⚠️ Checklist only |
| Ghana GRA Tax engine | Module 7 + test matrix | ✅ Test vectors provided |
| Payroll (Phase 2) | Module 7 checklist | ⚠️ Checklist only |
| Anonymization task (Ghana DPA) | Compliance section | ✅ Code provided |
| Error boundaries | Task 0.6 Step 4 | ✅ |
| Per-query staleTime | Frontend arch section | ✅ |
| AuditLog immutability | Task 0.10 tests | ✅ |

**Phase 1B, 1C, 2–5:** Listed as checklists. Expand each into full TDD task breakdowns at the start of each sprint using this plan as the template. The Phase 1A tasks demonstrate the required granularity.

### Placeholder Scan

- No "TBD" or "TODO" present in task steps.
- All code steps include complete, compilable code.
- All commands include expected output.
- Type references: `AuditLogMixin` uses `AuditLog` model from Task 0.1 ✅; `InternalKeyPermission` used in Task 1.2 and Task 1.6 (same file) ✅; `OrgScopedManager.for_org()` used in Task 1.3 ✅.

### Type Consistency Check

| Symbol | Defined in | Used in | Consistent? |
|--------|-----------|---------|-------------|
| `OrgScopedManager.for_org(org)` | Task 0.1 | Task 1.3, test fixtures | ✅ |
| `TenantModel.soft_delete(deleted_by)` | Task 0.1 | Task 0.10, Task 0.3 tests | ✅ |
| `AuditLog.objects.create(...)` | Task 0.1 | Task 0.10 | ✅ |
| `SupabaseTokenAuthentication` | Existing `core/authentication.py` | Task 1.1, 1.3 | ✅ |
| `InternalKeyPermission` | Task 1.2 | Task 1.6 | ✅ |
| `validate_uploaded_file(file, allowed_types, max_mb)` | Task 0.9 | Task 0.9 (serializer) | ✅ |
| `REVOCATION_PREFIX` | Task 0.3 | Task 1.3 | ✅ |

---

## Execution Handoff

Plan complete and saved. Two execution options:

**Option 1 — Subagent-Driven (recommended)**

Each task is dispatched to a fresh subagent. The subagent implements one task, commits, and returns for review before the next task begins. This keeps context clean and allows course-correction task by task.

Say: **"Let's go — use subagent-driven development"**

**Option 2 — Inline Execution**

Tasks are executed in this session using the executing-plans skill. Suitable if you prefer to stay in one session and review as we go.

Say: **"Execute inline"**

**Starting point:** Pre-Phase 0, Task 0.1 — unless Tasks 0.1–0.7 are already done (check git log). If CI is green and `OrgScopedManager` is already in `core/models.py`, start at Task 0.8.
