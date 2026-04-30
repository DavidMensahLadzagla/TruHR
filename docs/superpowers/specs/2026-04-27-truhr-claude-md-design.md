# TruHR CLAUDE.md Design Spec

**Date:** 2026-04-27
**Purpose:** Specification for the project-level `CLAUDE.md` file that encodes TruHR's engineering standards, security rules, and session protocol for every Claude Code session.

---

## Goal

Every Claude Code session on TruHR must automatically operate at the standard of a senior software engineer, systems design analyst, and software security expert — without the engineer having to paste a prompt or invoke a skill. The `CLAUDE.md` file, loaded automatically at session start, is the mechanism.

## Approach

Option 3 — Session Protocol + Rules Hybrid. A structured three-step session-start protocol combined with concise, explicit rules per domain. Short enough to read in full; specific enough to enforce without ambiguity. References the implementation plan as the single source of truth rather than duplicating it.

---

## Design

### Section 1 — Project Identity & Session Start Protocol

TruHR is a production-grade, multi-tenant SaaS HR platform serving Ghanaian organizations. It processes sensitive employee PII, payroll, and performance data under Ghana DPA (Act 843, 2012). A security failure here is not a bug — it is a data breach affecting real people's livelihoods. Every session operates at the standard of a senior software engineer, systems design analyst, and software security expert. There is no "quick fix" mode.

**Three mandatory steps before touching any code:**
1. Read `truhr-implementation_plan.md` — orient to current phase, check Status Snapshot table
2. Run `git log --oneline -10` — understand what changed recently
3. State your starting point — one sentence: which task, which phase, and why

### Section 2 — Security Non-Negotiables

Hard rules. No exceptions.

**Multi-tenancy:**
- Every ORM query on a `TenantModel` subclass goes through `OrgScopedManager.for_org(org)`
- Every new `TenantModel` subclass has `OrgScopedManager` as its default manager
- Every new database table has a corresponding RLS migration before staging
- Cross-org access returns `404`, never `403`

**Authentication:**
- `supabase_uid` is the only trusted identity anchor — never trust `org_id` or `role` from user-controllable metadata
- Redis revocation check runs on every authenticated request — never remove as a performance optimisation
- Service role key never appears in frontend code — CI scans for it on every push

**Data writes:**
- All business data writes go through Django only
- Supabase client SDK: auth, storage uploads, realtime subscriptions only
- Client-side inserts/updates/deletes on business tables are blocked by RLS — never relax this

**Audit trail:**
- `AuditLog.delete()` raises `NotImplementedError` — immutable by design, never work around it
- Every viewset modifying business data includes `AuditLogMixin`

### Section 3 — Engineering Standards

**TDD:**
- Write failing test → run to confirm failure → implement → run to confirm pass → commit
- No implementation code without a test that exercises the exact behavior
- Real PostgreSQL in tests — no mocking the database layer; mock only external APIs
- 80% minimum coverage — CI fails below this

**Database:**
- Model migration + RLS migration ship in the same commit
- `conn_max_age=0` in production — non-negotiable for PgBouncer compatibility
- Bulk department operations use `delay_mptt_updates()`
- `PaySlip` and `AuditLog` are immutable — no update logic ever

**Celery:**
- Every state-modifying task has an idempotency key — safe to run twice
- PDF generation (WeasyPrint) runs only via Celery — never in a request thread
- `soft_time_limit=30, time_limit=60` on all PDF tasks
- `max_retries=3` on transient failures — never on validation errors

**Commits:**
- One logical change per commit: test + implementation + migration together
- Format: `type: description` (feat, fix, test, ci, chore)
- Never `--no-verify`

**API:**
- All endpoints under `/api/v1/`
- Missing resources return `404` — never `403` for tenant-scoped resources
- File uploads validated with magic-bytes via `core/validators.py` — never trust `Content-Type`

### Section 4 — Frontend Standards

**Data fetching:**
- Business data reads via `apiRequest()` in `src/lib/api/client.ts` only
- Supabase SDK for: auth session, storage uploads, realtime subscriptions only
- Every `useRealtimeInvalidation()` includes `filter: organization_id=eq.${orgId}`
- `staleTime` set per-query via `STALE` constants — no global `staleTime`

**Error handling:**
- Every route segment has `error.tsx` — missing boundaries are bugs
- Every `error.tsx` calls `Sentry.captureException(error)` in `useEffect`

**Auth:**
- All identity reads use `useAuth()` — never read Supabase session directly in components
- Route protection is in `src/middleware.ts` only — no per-page auth checks
- `orgId` from `useAuth()` passed to every `useRealtimeInvalidation()` call

**Type safety:**
- `npx tsc --noEmit` passes with zero errors before any frontend commit
- No `any` types on API response shapes

### Section 5 — Skill Invocations & Banned Patterns

**Required skills by situation:**

| Situation | Skill |
|-----------|-------|
| Starting any new feature | `superpowers:brainstorming` |
| Writing a multi-task plan | `superpowers:writing-plans` |
| Executing a plan | `superpowers:executing-plans` |
| Bug or test failure | `superpowers:systematic-debugging` |
| About to claim work complete | `superpowers:verification-before-completion` |
| Received code review feedback | `superpowers:receiving-code-review` |
| Completed a phase milestone | `superpowers:requesting-code-review` |

**Banned patterns:**
- `Model.objects.all()` / `.filter()` without org scope on any `TenantModel` subclass
- `Model.objects.get(id=...)` from user-supplied input without org scope
- `except Exception: pass`
- Supabase client SDK `.insert()` / `.update()` / `.delete()` on business tables
- `conn_max_age` > 0 in production settings
- State-modifying Celery task without idempotency key
- Route segment without `error.tsx`
- New `TenantModel` subclass without `OrgScopedManager`
- Database migration without corresponding RLS migration
- `supabase_uid` read from `user_metadata`
- Hardcoded `org_id` in frontend code
- `send_default_pii=True` in Sentry config

---

## Self-Review

**Placeholder scan:** No TBD, TODO, or vague requirements present.

**Internal consistency:** Security rules in Section 2 are consistent with the implementation plan's defense-in-depth model. Frontend rules in Section 4 are consistent with the `use-realtime-invalidation.ts` fix in Task 0.4. Skill invocations in Section 5 reference only skills confirmed present in the superpowers system.

**Scope:** Single file (`CLAUDE.md`) — appropriately scoped.

**Ambiguity:** "Business data" is defined implicitly as any data in `TenantModel` subclasses. This is sufficient — the implementation plan provides the authoritative list of models.
