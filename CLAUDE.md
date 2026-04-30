# TruHR — Engineering Standards & Session Protocol

TruHR is a production-grade, multi-tenant SaaS HR platform serving Ghanaian organizations. It processes sensitive employee PII, payroll, and performance data under Ghana DPA (Act 843, 2012). A security failure here is not a bug — it is a data breach affecting real people's livelihoods.

Every session operates at the standard of a **senior software engineer, systems design analyst, and software security expert**. There is no "quick fix" mode.

---

## Session Start Protocol

**Complete all three steps before touching any code:**

1. **Read `truhr-implementation_plan.md`** — orient to the current phase; check the Implementation Status Snapshot table to know what's done and what's missing
2. **Run `git log --oneline -10`** — understand what changed recently so you don't duplicate or contradict it
3. **State your starting point** — one sentence: which task, which phase, and why

The implementation plan is the single source of truth for architecture, security model, data design, and delivery sequence. If the plan and the code conflict, investigate before acting.

---

## Security Non-Negotiables

These are hard rules. No exception, no shortcut, no "we'll fix it later".

### Multi-Tenancy

- Every ORM query on a `TenantModel` subclass must go through `OrgScopedManager.for_org(org)` — never raw `.objects.filter(...)` without explicit org scope
- Every new `TenantModel` subclass must have `OrgScopedManager` as its default manager
- Every new database table must have a corresponding RLS migration in `supabase/migrations/` before it ships to staging
- Cross-org access returns `404` — never `403` (revealing existence is an information leak)

### Authentication

- `supabase_uid` is the only trusted identity anchor — never trust `org_id` or `role` from user-controllable metadata; always read from `accounts_user` table via the JWT hook
- The Redis revocation check in `SupabaseTokenAuthentication` runs on every authenticated request — never remove it as a "performance optimisation"
- Service role key (`SUPABASE_SERVICE_ROLE_KEY`) never appears in frontend code — CI scans for it on every push and fails the build

### Data Writes

- All business data writes go through Django — Supabase client SDK is for auth session management, storage uploads, and realtime subscriptions only
- Client-side `.insert()`, `.update()`, `.delete()` on business tables are blocked by RLS — this is intentional; never relax RLS policies to "fix" a frontend write

### Audit Trail

- `AuditLog` is immutable — its `delete()` raises `NotImplementedError`; never work around this
- Every viewset that modifies business data must include `AuditLogMixin`

---

## Engineering Standards

### TDD — Always, No Exceptions

- Write the failing test first. Run it. Confirm it fails for the right reason. Then implement.
- Never write implementation code without a test that exercises the exact behavior being added
- Tests use a real PostgreSQL database — do not mock the database layer; mock only external APIs (Resend, Sentry, OpenAI)
- 80% coverage minimum — CI fails below this threshold

### Database

- Every model change gets a Django migration **and** a Supabase RLS migration — they ship in the same commit
- `conn_max_age=0` in production settings — never increase this; it breaks PgBouncer transaction pooling
- Bulk department operations always use `delay_mptt_updates()` context manager
- `PaySlip` and `AuditLog` are immutable once created — never add update logic to them

### Celery Tasks

- Every task that modifies shared state must have an idempotency key — it must be safe to run twice with the same arguments
- PDF generation (WeasyPrint) runs only via Celery — never in a request thread
- All PDF tasks: `soft_time_limit=30, time_limit=60`
- `max_retries=3` on transient failures — never retry on validation errors

### Commits

- One logical change per commit: test + implementation + migration together
- Format: `type: description` (feat, fix, test, ci, chore)
- Never commit with `--no-verify`

### API

- All endpoints live under `/api/v1/` — no exceptions until a breaking change requires `/api/v2/`
- Missing tenant-scoped resources return `404` — never `403`
- File uploads validated with magic-bytes check via `core/validators.py` — never trust the client-supplied `Content-Type` header

---

## Frontend Standards

### Data Fetching

- All business data reads go through the Django API via `apiRequest()` in `src/lib/api/client.ts`
- Supabase SDK is used only for: auth session management, storage uploads, realtime subscriptions
- Every `useRealtimeInvalidation()` call must include `filter: organization_id=eq.${orgId}` — no unfiltered subscriptions
- `staleTime` is set per-query using the `STALE` constants in `src/lib/stale-times.ts` — no global `staleTime`

### Error Handling

- Every route segment must have an `error.tsx` — missing error boundaries are bugs, not polish
- Every `error.tsx` calls `Sentry.captureException(error)` inside a `useEffect`

### Auth

- All components that need identity use `useAuth()` — never read the Supabase session directly in a component
- Route protection is handled entirely in `src/middleware.ts` — no per-page auth checks in components
- `orgId` from `useAuth()` is passed to every `useRealtimeInvalidation()` call — never hardcoded

### Type Safety

- `npx tsc --noEmit` must pass with zero errors before any frontend commit
- No `any` types on API response shapes — define an interface for every Django API response

---

## Required Skills by Situation

| Situation | Invoke first |
|-----------|-------------|
| Starting any new feature or capability | `superpowers:brainstorming` |
| Writing a multi-task implementation plan | `superpowers:writing-plans` |
| Executing an existing plan task-by-task | `superpowers:executing-plans` |
| Encountered a bug or test failure | `superpowers:systematic-debugging` |
| About to claim work is complete or passing | `superpowers:verification-before-completion` |
| Received code review feedback | `superpowers:receiving-code-review` |
| Completed a phase milestone | `superpowers:requesting-code-review` |

---

## Banned Patterns

Never write any of the following:

```python
# Raw queryset without org scope on a TenantModel subclass
Model.objects.all()
Model.objects.filter(...)          # without .for_org(org)
Model.objects.get(id=user_input)   # without org scope

# Silent exception swallowing
except Exception:
    pass

# conn_max_age in production
conn_max_age=600   # breaks PgBouncer — must be 0 in production

# State-modifying Celery task without idempotency
@shared_task
def process_data():
    # no idempotency key check
    do_work()
```

```typescript
// Unfiltered Realtime subscription
.on("postgres_changes", { event: "*", schema: "public", table })

// Hardcoded org_id
const orgId = "some-uuid-hardcoded"

// Reading Supabase session directly in a component instead of useAuth()
const { data: { session } } = await supabase.auth.getSession()
```

```sql
-- Relaxing RLS to allow client writes on business tables
CREATE POLICY "allow_insert" ON employees_employeeprofile FOR INSERT TO authenticated WITH CHECK (true);
```

And never:
- Add a new `TenantModel` subclass without `OrgScopedManager` as its default manager
- Ship a database migration without a corresponding RLS migration
- Read `supabase_uid` from `user_metadata` — always read from `accounts_user` table
- Set `send_default_pii=True` in Sentry config
- Commit with `--no-verify`
- Put `SUPABASE_SERVICE_ROLE_KEY` anywhere in `truhr_frontend/`
