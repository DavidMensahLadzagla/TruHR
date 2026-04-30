# TruHR — Phase 3 Implementation Plan

## Modules 8 & 9: Performance Management + Learning & Development

> Estimated duration: **~4 weeks** (as stated in the master plan)
> Estimated lines of new code: ~8,000 backend / ~6,000 frontend

---

## Table of Contents

1. [Phase 3 Overview](#phase-3-overview)
2. [Pre-Work & Integration Points](#pre-work--integration-points)
3. [Module 8 — Performance Management](#module-8--performance-management)
   - [8.1 Django App Structure](#81-django-app-structure)
   - [8.2 Data Models](#82-data-models)
   - [8.3 Business Logic & Utilities](#83-business-logic--utilities)
   - [8.4 Serializers](#84-serializers)
   - [8.5 API Endpoints](#85-api-endpoints)
   - [8.6 Celery Tasks](#86-celery-tasks)
   - [8.7 Supabase Realtime Integration](#87-supabase-realtime-integration)
   - [8.8 Frontend Pages & Components](#88-frontend-pages--components)
   - [8.9 TanStack Query Hooks](#89-tanstack-query-hooks)
4. [Module 9 — Learning & Development](#module-9--learning--development)
   - [9.1 Django App Structure](#91-django-app-structure)
   - [9.2 Data Models](#92-data-models)
   - [9.3 Business Logic & Utilities](#93-business-logic--utilities)
   - [9.4 Serializers](#94-serializers)
   - [9.5 API Endpoints](#95-api-endpoints)
   - [9.6 Celery Tasks](#96-celery-tasks)
   - [9.7 Frontend Pages & Components](#97-frontend-pages--components)
   - [9.8 TanStack Query Hooks](#98-tanstack-query-hooks)
5. [Cross-Cutting Concerns](#cross-cutting-concerns)
   - [Notification Types to Add](#notification-types-to-add)
   - [TypeScript Types](#typescript-types)
   - [Query Key Extensions](#query-key-extensions)
   - [Navigation & Layout Updates](#navigation--layout-updates)
6. [Database Migration Strategy](#database-migration-strategy)
7. [Testing Plan](#testing-plan)
8. [Implementation Week-by-Week Schedule](#implementation-week-by-week-schedule)

---

## Phase 3 Overview

Phase 3 transforms TruHR from a transactional HR tool into a full **talent development platform**. The two modules are interdependent — skills defined in Learning & Development power the competency assessments in Performance Management, and performance gaps drive personalized learning recommendations.

**Key architectural constraints inherited from Phases 1 & 2:**

- Every tenant-scoped model must extend `TenantModel` (which extends `TimeStampedModel` with UUID `id`, `created_at`, `updated_at`, `organization` FK)
- All queryset filtering must scope to `request.user.organization` — no exceptions
- Write operations go through Django DRF only; Supabase client SDK is read + storage only
- Celery Beat handles all scheduled automation (no cron jobs, no periodic views)
- JWT verification uses `SupabaseTokenAuthentication` from `core/authentication.py`
- Permission classes live in `core/permissions.py` — reuse `IsHRAdmin`, `IsManager`, `IsOwnerOrHRAdmin`
- Notification system already exists in `apps/notifications/` — extend the `type` choices enum
- PDF generation already uses WeasyPrint (used in payroll payslips) — reuse for performance reports
- Full-text search already implemented on `Employee` and `Job` with `SearchVectorField` — replicate the pattern for courses

---

## Pre-Work & Integration Points

Before writing any new code, complete these integration checkpoints:

### 1. Extend Notification Types

The `Notification.type` field in `apps/notifications/models.py` uses a `CharField` with choices. Add the following new choices:

```python
# Performance
'review_cycle_started'       # Employee: your review cycle has begun
'review_submitted'           # Manager: an employee submitted their self-review
'review_request_received'    # Peer: you have been asked to review X
'review_completed'           # Employee: your performance review is complete
'goal_update_due'            # Employee: a goal update is due
'pip_milestone_due'          # Employee: PIP milestone due
'pip_milestone_overdue'      # Manager: employee missed PIP milestone
'kudos_received'             # Employee: you received a kudos
'calibration_session_ready'  # Manager: calibration session is open

# Learning
'course_enrollment_confirmed'  # Employee: you are enrolled in a course
'course_completed'             # Employee: you completed a course
'certification_expiring'       # Employee: certification expires in 30 days
'certification_expired'        # Employee + Manager: certification has expired
'learning_path_completed'      # Employee: learning path complete
'learning_budget_low'          # Employee: <20% budget remaining
```

### 2. Extend `query-keys.ts` (Frontend)

Add `performance` and `learning` key namespaces before writing any hook.

### 3. Extend `api/types.ts` (Frontend)

Add all TypeScript interfaces for Phase 3 models before writing any component.

### 4. Register Django Apps in Settings

```python
# config/settings/base.py
INSTALLED_APPS = [
    ...
    'apps.performance',  # Module 8
    'apps.learning',     # Module 9
]
```

### 5. Register App URLs

```python
# config/urls.py
urlpatterns = [
    ...
    path('api/performance/', include('apps.performance.urls')),
    path('api/learning/', include('apps.learning.urls')),
]
```

### 6. Register Celery Tasks

```python
# config/celery.py (beat schedule additions)
CELERY_BEAT_SCHEDULE = {
    ...
    'send-review-reminders': {
        'task': 'apps.performance.tasks.send_review_reminders',
        'schedule': crontab(hour=8, minute=0),  # Daily at 8am
    },
    'auto-close-review-cycles': {
        'task': 'apps.performance.tasks.auto_close_review_cycles',
        'schedule': crontab(hour=0, minute=30),  # Daily at 00:30
    },
    'check-pip-milestones': {
        'task': 'apps.performance.tasks.check_pip_milestones',
        'schedule': crontab(hour=9, minute=0),  # Daily at 9am
    },
    'check-certification-expiry': {
        'task': 'apps.learning.tasks.check_certification_expiry',
        'schedule': crontab(hour=7, minute=0, day_of_week=1),  # Weekly Monday
    },
    'send-learning-budget-alerts': {
        'task': 'apps.learning.tasks.send_learning_budget_alerts',
        'schedule': crontab(hour=9, minute=0, day_of_month=1),  # Monthly
    },
}
```

---

## Module 8 — Performance Management

### 8.1 Django App Structure

```
apps/performance/
├ __init__.py
├ apps.py
├ models.py          # All ORM models
├ serializers.py     # DRF serializers (list, detail, write)
├ views.py           # ViewSets
├ urls.py            # Router registration
├ permissions.py     # Performance-specific permission helpers
├ utils.py           # Business logic (score calculation, progress, alerts)
├ tasks.py           # Celery tasks
├ signals.py         # Post-save hooks for notifications
├ admin.py           # Django admin registration
├ filters.py         # django-filter FilterSets
└ migrations/
    └ 0001_initial.py
```

---

### 8.2 Data Models

All models extend `TenantModel` unless noted. Fields that already exist on `TenantModel` (`id`, `organization`, `created_at`, `updated_at`) are not repeated.

---

#### Model: `CompetencyFramework`

Represents a reusable set of competencies (e.g., "Engineering Ladder", "Leadership Framework") that can be applied to specific review cycles or job families.

```python
class CompetencyFramework(TenantModel):
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    # Scope: if null, applies to all employees in the org
    applicable_job_families = models.JSONField(
        default=list,
        help_text="List of job family strings this framework applies to. Empty = all."
    )
    is_default = models.BooleanField(
        default=False,
        help_text="Default framework used when no specific framework is assigned to a cycle."
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = [('organization', 'name')]
        ordering = ['-is_default', 'name']

    def __str__(self):
        return f"{self.name} ({self.organization.name})"
```

**Business rule:** Only one `CompetencyFramework` per org may have `is_default=True`. Enforce via `clean()` and in the serializer's `validate()`.

---

#### Model: `Competency`

A single competency within a framework. Has 1–5 level descriptors so reviewers know exactly what each rating means.

```python
class Competency(TenantModel):
    framework = models.ForeignKey(
        CompetencyFramework, on_delete=models.CASCADE, related_name='competencies'
    )
    name = models.CharField(max_length=200)
    description = models.TextField(
        help_text="What this competency broadly covers."
    )
    # level_descriptors is a JSON array of exactly 5 objects:
    # [{"level": 1, "label": "Developing", "description": "..."},
    #  {"level": 2, "label": "Proficient", "description": "..."},
    #  ...]
    level_descriptors = models.JSONField(
        default=list,
        help_text="5-level behavioral descriptors. Index 0 = Level 1."
    )
    weight = models.DecimalField(
        max_digits=5, decimal_places=2, default=1.0,
        help_text="Relative weight of this competency in overall score calculation."
    )
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = [('framework', 'name')]
        ordering = ['order', 'name']
```

**Validation:** `level_descriptors` must be a list of 5 dicts, each with `level` (int 1–5), `label` (str), and `description` (str). Validate in `clean()`.

---

#### Model: `ReviewCycle`

Defines a performance review campaign. Controls phases, deadlines, and which employees are included.

```python
CYCLE_TYPE_CHOICES = [
    ('annual', 'Annual'),
    ('semi_annual', 'Semi-Annual'),
    ('quarterly', 'Quarterly'),
    ('custom', 'Custom'),
]

CYCLE_STATUS_CHOICES = [
    ('draft', 'Draft'),
    ('self_review', 'Self Review Phase'),
    ('manager_review', 'Manager Review Phase'),
    ('peer_review', 'Peer Review Phase'),
    ('calibration', 'Calibration Phase'),
    ('results_shared', 'Results Shared'),
    ('completed', 'Completed'),
    ('cancelled', 'Cancelled'),
]

class ReviewCycle(TenantModel):
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    cycle_type = models.CharField(max_length=20, choices=CYCLE_TYPE_CHOICES)
    status = models.CharField(
        max_length=20, choices=CYCLE_STATUS_CHOICES, default='draft'
    )
    framework = models.ForeignKey(
        CompetencyFramework, on_delete=models.PROTECT,
        related_name='review_cycles', null=True, blank=True,
        help_text="If null, uses the organization's default framework."
    )

    # Phase dates — each phase opens on its start date automatically (via Celery)
    cycle_start = models.DateField()
    cycle_end = models.DateField()
    self_review_deadline = models.DateTimeField()
    manager_review_deadline = models.DateTimeField()
    peer_review_deadline = models.DateTimeField(null=True, blank=True)
    calibration_deadline = models.DateTimeField(null=True, blank=True)

    # Feature toggles per cycle
    include_self_review = models.BooleanField(default=True)
    include_peer_review = models.BooleanField(default=True)
    include_skip_level_review = models.BooleanField(default=False)
    peer_review_count = models.PositiveIntegerField(
        default=3, help_text="Number of peers each employee must review."
    )
    include_goals = models.BooleanField(
        default=True, help_text="Whether goal achievement is rated in this cycle."
    )
    include_competencies = models.BooleanField(
        default=True, help_text="Whether competency ratings are included."
    )

    # Visibility — when results become visible to employees
    share_manager_ratings = models.BooleanField(
        default=True, help_text="Show manager ratings to employee after results phase."
    )
    share_peer_ratings = models.BooleanField(
        default=False, help_text="Show anonymous peer ratings to employee."
    )

    # Audit
    created_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL,
        null=True, related_name='created_review_cycles'
    )

    class Meta:
        ordering = ['-cycle_start']
        indexes = [
            models.Index(fields=['organization', 'status']),
            models.Index(fields=['cycle_start', 'cycle_end']),
        ]

    @property
    def is_active(self):
        return self.status not in ('completed', 'cancelled')

    def get_framework(self):
        """Returns the assigned framework or org default."""
        if self.framework:
            return self.framework
        return CompetencyFramework.objects.filter(
            organization=self.organization, is_default=True, is_active=True
        ).first()
```

---

#### Model: `ReviewParticipant`

Defines which employees are included in a review cycle and their peer reviewer pool.

```python
class ReviewParticipant(TenantModel):
    cycle = models.ForeignKey(
        ReviewCycle, on_delete=models.CASCADE, related_name='participants'
    )
    employee = models.ForeignKey(
        'accounts.User', on_delete=models.CASCADE, related_name='review_participations'
    )
    # Peers selected to review this employee. Populated during peer review phase.
    peer_reviewers = models.ManyToManyField(
        'accounts.User', blank=True, related_name='assigned_peer_reviews'
    )
    # Skip-level reviewer (usually employee's manager's manager)
    skip_level_reviewer = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='skip_level_reviews'
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = [('cycle', 'employee')]
```

---

#### Model: `PerformanceReview`

One complete review record per employee per cycle. Aggregates all review sections.

```python
REVIEW_STATUS_CHOICES = [
    ('not_started', 'Not Started'),
    ('self_in_progress', 'Self Review In Progress'),
    ('self_submitted', 'Self Review Submitted'),
    ('manager_in_progress', 'Manager Review In Progress'),
    ('manager_submitted', 'Manager Review Submitted'),
    ('peer_pending', 'Peer Reviews Pending'),
    ('calibrated', 'Calibrated'),
    ('results_shared', 'Results Shared'),
    ('acknowledged', 'Acknowledged by Employee'),
]

OVERALL_RATING_CHOICES = [
    (1, 'Needs Improvement'),
    (2, 'Developing'),
    (3, 'Meets Expectations'),
    (4, 'Exceeds Expectations'),
    (5, 'Outstanding'),
]

class PerformanceReview(TenantModel):
    cycle = models.ForeignKey(
        ReviewCycle, on_delete=models.CASCADE, related_name='reviews'
    )
    employee = models.ForeignKey(
        'accounts.User', on_delete=models.CASCADE, related_name='performance_reviews'
    )
    manager = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL,
        null=True, related_name='managed_reviews',
        help_text="Captured at cycle start in case reporting structure changes."
    )
    status = models.CharField(
        max_length=30, choices=REVIEW_STATUS_CHOICES, default='not_started'
    )

    # Computed scores (written by utils.calculate_review_scores())
    self_overall_rating = models.PositiveSmallIntegerField(
        null=True, blank=True, choices=OVERALL_RATING_CHOICES
    )
    manager_overall_rating = models.PositiveSmallIntegerField(
        null=True, blank=True, choices=OVERALL_RATING_CHOICES
    )
    calibrated_rating = models.PositiveSmallIntegerField(
        null=True, blank=True, choices=OVERALL_RATING_CHOICES,
        help_text="Final rating set during calibration phase, overrides manager rating."
    )
    calibration_notes = models.TextField(blank=True)

    # Compensation linkage
    recommended_salary_change_pct = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        help_text="% salary increase recommended based on performance."
    )
    recommended_bonus_pct = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        help_text="Bonus % recommendation."
    )
    promotion_recommended = models.BooleanField(default=False)

    # Acknowledgement
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    employee_comments = models.TextField(
        blank=True,
        help_text="Employee's comments after seeing their review results."
    )

    class Meta:
        unique_together = [('cycle', 'employee')]
        indexes = [
            models.Index(fields=['organization', 'status']),
            models.Index(fields=['cycle', 'manager']),
        ]

    @property
    def final_rating(self):
        """calibrated_rating takes precedence, then manager, then self."""
        return self.calibrated_rating or self.manager_overall_rating or self.self_overall_rating
```

---

#### Model: `ReviewSection`

A single reviewer's written assessment within a review. One `PerformanceReview` may have multiple sections (self, manager, multiple peers).

```python
SECTION_TYPE_CHOICES = [
    ('self', 'Self Assessment'),
    ('manager', 'Manager Assessment'),
    ('peer', 'Peer Assessment'),
    ('skip_level', 'Skip-Level Assessment'),
]

class ReviewSection(TenantModel):
    review = models.ForeignKey(
        PerformanceReview, on_delete=models.CASCADE, related_name='sections'
    )
    section_type = models.CharField(max_length=20, choices=SECTION_TYPE_CHOICES)
    reviewer = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL,
        null=True, related_name='review_sections_authored'
    )
    is_submitted = models.BooleanField(default=False)
    submitted_at = models.DateTimeField(null=True, blank=True)

    # Qualitative written feedback
    strengths = models.TextField(blank=True)
    development_areas = models.TextField(blank=True)
    overall_comments = models.TextField(blank=True)
    career_aspirations = models.TextField(
        blank=True, help_text="Only populated in self-review sections."
    )

    class Meta:
        unique_together = [('review', 'section_type', 'reviewer')]
        indexes = [
            models.Index(fields=['review', 'section_type']),
            models.Index(fields=['reviewer', 'is_submitted']),
        ]
```

**Important:** Peer and skip-level sections are anonymous by default (`share_peer_ratings` on the cycle controls visibility). The reviewer FK is stored but not exposed to the reviewee in serializers unless the reviewer is the manager.

---

#### Model: `CompetencyRating`

A numeric rating (1–5) on a specific competency within a review section.

```python
class CompetencyRating(TenantModel):
    section = models.ForeignKey(
        ReviewSection, on_delete=models.CASCADE, related_name='competency_ratings'
    )
    competency = models.ForeignKey(
        Competency, on_delete=models.CASCADE, related_name='ratings'
    )
    rating = models.PositiveSmallIntegerField(
        help_text="1–5 numeric rating matching the competency's level descriptors."
    )
    evidence = models.TextField(
        blank=True,
        help_text="Specific examples/evidence supporting the rating."
    )

    class Meta:
        unique_together = [('section', 'competency')]

    def clean(self):
        if not (1 <= self.rating <= 5):
            raise ValidationError("Rating must be between 1 and 5.")
```

---

#### Model: `Goal`

An employee's goal for a period. Supports both SMART goals and OKR format (key results). Goals can cascade from org → dept → individual.

```python
GOAL_TYPE_CHOICES = [
    ('individual', 'Individual'),
    ('department', 'Department'),
    ('organization', 'Organization'),
]

GOAL_STATUS_CHOICES = [
    ('draft', 'Draft'),
    ('active', 'Active'),
    ('on_track', 'On Track'),
    ('at_risk', 'At Risk'),
    ('behind', 'Behind'),
    ('completed', 'Completed'),
    ('cancelled', 'Cancelled'),
]

GOAL_VISIBILITY_CHOICES = [
    ('private', 'Private (only employee + manager)'),
    ('team', 'Team'),
    ('organization', 'Organization-wide'),
]

class Goal(TenantModel):
    employee = models.ForeignKey(
        'accounts.User', on_delete=models.CASCADE, related_name='goals'
    )
    # Review cycle linkage (optional — standalone goals are also valid)
    cycle = models.ForeignKey(
        ReviewCycle, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='goals'
    )
    # Cascading: this goal is a child of a parent dept/org goal
    parent_goal = models.ForeignKey(
        'self', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='aligned_goals',
        help_text="Parent goal this is aligned to (for cascading OKRs)."
    )
    goal_type = models.CharField(max_length=20, choices=GOAL_TYPE_CHOICES, default='individual')
    title = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=GOAL_STATUS_CHOICES, default='draft')
    visibility = models.CharField(max_length=20, choices=GOAL_VISIBILITY_CHOICES, default='team')

    # Dates
    start_date = models.DateField()
    due_date = models.DateField()
    completed_date = models.DateField(null=True, blank=True)

    # Progress (0–100%). Aggregated from key results if they exist.
    progress = models.DecimalField(
        max_digits=5, decimal_places=2, default=0,
        help_text="Overall progress %. Auto-calculated from KeyResults if they exist."
    )
    weight = models.DecimalField(
        max_digits=5, decimal_places=2, default=1.0,
        help_text="Relative weight in final performance score."
    )

    class Meta:
        indexes = [
            models.Index(fields=['organization', 'employee', 'status']),
            models.Index(fields=['cycle', 'employee']),
            models.Index(fields=['due_date', 'status']),
        ]
        ordering = ['-start_date', 'title']

    def recalculate_progress(self):
        """Recalculates progress from key results. Called by GoalUpdate signal."""
        key_results = self.key_results.filter(is_active=True)
        if not key_results.exists():
            return  # Manual progress for SMART goals
        total_weight = sum(kr.weight for kr in key_results)
        if total_weight == 0:
            return
        weighted_progress = sum(
            (kr.progress * kr.weight) for kr in key_results
        )
        self.progress = weighted_progress / total_weight
        self.save(update_fields=['progress', 'updated_at'])
```

---

#### Model: `KeyResult`

A measurable key result within an OKR-style goal. Each key result has its own progress tracking.

```python
KEY_RESULT_TYPE_CHOICES = [
    ('percentage', 'Percentage (0–100%)'),
    ('numeric', 'Numeric (e.g., # of customers)'),
    ('binary', 'Binary (Done / Not Done)'),
    ('currency', 'Currency (e.g., revenue)'),
]

class KeyResult(TenantModel):
    goal = models.ForeignKey(
        Goal, on_delete=models.CASCADE, related_name='key_results'
    )
    title = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    kr_type = models.CharField(max_length=20, choices=KEY_RESULT_TYPE_CHOICES, default='percentage')
    target_value = models.DecimalField(max_digits=15, decimal_places=2)
    current_value = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    unit = models.CharField(max_length=50, blank=True, help_text="e.g., %, users, GHS")
    weight = models.DecimalField(max_digits=5, decimal_places=2, default=1.0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['created_at']

    @property
    def progress(self):
        """Returns progress as a percentage (0–100)."""
        if self.kr_type == 'binary':
            return 100 if self.current_value >= self.target_value else 0
        if self.target_value == 0:
            return 0
        return min(100, (self.current_value / self.target_value) * 100)
```

---

#### Model: `GoalUpdate`

A point-in-time progress update on a goal or key result. Creates an audit trail.

```python
class GoalUpdate(TenantModel):
    goal = models.ForeignKey(
        Goal, on_delete=models.CASCADE, related_name='updates'
    )
    key_result = models.ForeignKey(
        KeyResult, on_delete=models.CASCADE,
        null=True, blank=True, related_name='updates',
        help_text="Which key result this update is for (null = goal-level update)."
    )
    author = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL, null=True
    )
    previous_value = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)
    new_value = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)
    previous_status = models.CharField(max_length=20, blank=True)
    new_status = models.CharField(max_length=20, blank=True)
    comment = models.TextField(blank=True)
    update_date = models.DateField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
```

**Signal:** After `GoalUpdate` is saved, trigger `goal.recalculate_progress()` if the update targets a `KeyResult`.

---

#### Model: `ContinuousFeedback`

Point-in-time feedback between any two users. Not tied to a review cycle. Powers the kudos feed.

```python
FEEDBACK_TYPE_CHOICES = [
    ('recognition', 'Recognition / Kudos'),
    ('developmental', 'Developmental Feedback'),
    ('coaching', 'Coaching Note (Manager-only visible)'),
]

class ContinuousFeedback(TenantModel):
    giver = models.ForeignKey(
        'accounts.User', on_delete=models.CASCADE, related_name='feedback_given'
    )
    receiver = models.ForeignKey(
        'accounts.User', on_delete=models.CASCADE, related_name='feedback_received'
    )
    feedback_type = models.CharField(max_length=20, choices=FEEDBACK_TYPE_CHOICES)
    message = models.TextField()
    # For kudos: which company value was demonstrated
    related_value = models.CharField(
        max_length=100, blank=True,
        help_text="Company value demonstrated (e.g., 'Customer First', 'Integrity')."
    )
    # Visibility: coaching notes are never shown to the receiver, only managers
    is_public = models.BooleanField(
        default=True,
        help_text="If False, only the giver, receiver, and their managers can see this."
    )
    # Receiver can optionally link this to a specific goal
    linked_goal = models.ForeignKey(
        Goal, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='linked_feedback'
    )

    class Meta:
        indexes = [
            models.Index(fields=['organization', 'receiver', 'feedback_type']),
            models.Index(fields=['organization', 'feedback_type', 'created_at']),
            models.Index(fields=['giver', 'receiver']),
        ]
        ordering = ['-created_at']
```

**Realtime:** `ContinuousFeedback` (type=recognition) is the table that Supabase Realtime watches for the kudos feed.

---

#### Model: `PIP` (Performance Improvement Plan)

Formal improvement plan for employees not meeting performance standards.

```python
PIP_STATUS_CHOICES = [
    ('draft', 'Draft'),
    ('active', 'Active'),
    ('extended', 'Extended'),
    ('completed_successfully', 'Completed Successfully'),
    ('completed_unsuccessfully', 'Completed — Unsuccessful'),
    ('cancelled', 'Cancelled'),
]

class PIP(TenantModel):
    employee = models.ForeignKey(
        'accounts.User', on_delete=models.CASCADE, related_name='pips'
    )
    manager = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL,
        null=True, related_name='managed_pips'
    )
    hr_contact = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='hr_pips'
    )
    # Optionally linked to a review if triggered by a poor review
    linked_review = models.ForeignKey(
        PerformanceReview, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='pips'
    )
    title = models.CharField(max_length=300, default="Performance Improvement Plan")
    status = models.CharField(max_length=30, choices=PIP_STATUS_CHOICES, default='draft')
    reason = models.TextField(help_text="Description of the performance issue being addressed.")
    improvement_objectives = models.TextField(help_text="Specific, measurable objectives.")
    support_provided = models.TextField(
        blank=True, help_text="Training, coaching, resources provided."
    )
    consequence_statement = models.TextField(
        blank=True,
        help_text="Consequences if objectives are not met."
    )

    start_date = models.DateField()
    end_date = models.DateField()
    check_in_frequency_days = models.PositiveIntegerField(
        default=14,
        help_text="How often check-ins are scheduled (in days)."
    )

    # Outcome
    outcome_notes = models.TextField(blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='closed_pips'
    )

    class Meta:
        indexes = [
            models.Index(fields=['organization', 'status']),
            models.Index(fields=['employee', 'status']),
            models.Index(fields=['end_date', 'status']),
        ]
        ordering = ['-start_date']

    @property
    def is_overdue(self):
        from django.utils import timezone
        return self.status == 'active' and self.end_date < timezone.now().date()
```

---

#### Model: `PIPMilestone`

Individual milestones within a PIP. Provides granular tracking of progress.

```python
MILESTONE_STATUS_CHOICES = [
    ('pending', 'Pending'),
    ('in_progress', 'In Progress'),
    ('met', 'Met'),
    ('not_met', 'Not Met'),
    ('waived', 'Waived'),
]

class PIPMilestone(TenantModel):
    pip = models.ForeignKey(PIP, on_delete=models.CASCADE, related_name='milestones')
    title = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    due_date = models.DateField()
    status = models.CharField(max_length=20, choices=MILESTONE_STATUS_CHOICES, default='pending')
    success_criteria = models.TextField(
        help_text="How we will know this milestone is met."
    )
    manager_notes = models.TextField(blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'due_date']

    @property
    def is_overdue(self):
        from django.utils import timezone
        return self.status == 'pending' and self.due_date < timezone.now().date()
```

---

#### Model: `CalibrationSession`

A calibration meeting where managers align ratings across their teams to reduce bias.

```python
class CalibrationSession(TenantModel):
    cycle = models.ForeignKey(
        ReviewCycle, on_delete=models.CASCADE, related_name='calibration_sessions'
    )
    name = models.CharField(
        max_length=200, help_text="e.g., 'Engineering Q4 2025 Calibration'"
    )
    facilitator = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL,
        null=True, related_name='facilitated_calibrations'
    )
    participants = models.ManyToManyField(
        'accounts.User', blank=True, related_name='calibration_sessions'
    )
    # Scope: which departments are being calibrated in this session
    departments = models.ManyToManyField(
        'departments.Department', blank=True, related_name='calibration_sessions'
    )
    scheduled_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True, help_text="Meeting notes and decisions.")
    is_completed = models.BooleanField(default=False)

    class Meta:
        ordering = ['-scheduled_at']
```

---

### 8.3 Business Logic & Utilities

File: `apps/performance/utils.py`

```python
# Key functions to implement:

def calculate_weighted_competency_score(review_section: ReviewSection) -> float:
    """
    Computes a weighted average score from all CompetencyRatings in a section.
    Weight per competency is defined on the Competency.weight field.
    Returns a float between 1.0 and 5.0, or None if no ratings exist.
    """

def aggregate_review_scores(review: PerformanceReview) -> dict:
    """
    Aggregates all sections into composite scores:
    {
        'self_competency_score': float,
        'manager_competency_score': float,
        'peer_competency_score': float (averaged across all peer sections),
        'goal_achievement_score': float (avg progress of linked goals),
        'composite_score': float (weighted combination per cycle config),
    }
    Writes results back to PerformanceReview fields.
    """

def suggest_overall_rating(composite_score: float) -> int:
    """
    Maps a composite score to the OVERALL_RATING_CHOICES int (1–5):
    < 2.0 → 1 (Needs Improvement)
    2.0–2.9 → 2 (Developing)
    3.0–3.7 → 3 (Meets Expectations)
    3.8–4.5 → 4 (Exceeds Expectations)
    > 4.5 → 5 (Outstanding)
    """

def advance_cycle_phase(cycle: ReviewCycle) -> None:
    """
    Moves a ReviewCycle to its next logical phase and triggers notifications
    for all participants. Called by Celery tasks.
    Valid transitions:
      draft → self_review (on cycle_start)
      self_review → manager_review (after self_review_deadline)
      manager_review → peer_review (if enabled) or calibration or results_shared
      peer_review → calibration (if enabled) or results_shared
      calibration → results_shared
      results_shared → completed (after 30 days or manual)
    """

def get_review_progress_summary(cycle: ReviewCycle, organization) -> dict:
    """
    Returns aggregate statistics for a cycle:
    - Total participants
    - Self-reviews submitted / pending
    - Manager reviews submitted / pending
    - Overall rating distribution (bell curve)
    Used by the HR dashboard.
    """

def compute_pip_risk_score(employee_user) -> float:
    """
    Returns a risk score 0.0–1.0 based on:
    - Last review rating (lower = higher risk)
    - Number of active PIPs
    - Leave patterns from apps.leave
    - Tenure
    Used by Phase 4 analytics (stub it now, implement fully in Phase 4).
    """
```

---

### 8.4 Serializers

File: `apps/performance/serializers.py`

Follow the exact pattern from existing apps: separate List, Detail, and Write serializers.

```python
#  CompetencyFramework
class CompetencyFrameworkListSerializer(serializers.ModelSerializer):
    competency_count = serializers.IntegerField(source='competencies.count', read_only=True)
    class Meta:
        model = CompetencyFramework
        fields = ['id', 'name', 'description', 'is_default', 'is_active', 'competency_count']

class CompetencyFrameworkDetailSerializer(serializers.ModelSerializer):
    competencies = CompetencySerializer(many=True, read_only=True)
    class Meta:
        model = CompetencyFramework
        fields = '__all__'

class CompetencyFrameworkWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompetencyFramework
        fields = ['name', 'description', 'applicable_job_families', 'is_default', 'is_active']

    def validate(self, attrs):
        # Enforce only one default framework per org
        if attrs.get('is_default'):
            org = self.context['request'].user.organization
            existing = CompetencyFramework.objects.filter(
                organization=org, is_default=True, is_active=True
            )
            if self.instance:
                existing = existing.exclude(pk=self.instance.pk)
            if existing.exists():
                raise serializers.ValidationError(
                    "An organization can only have one default competency framework. "
                    "Unset the current default before setting a new one."
                )
        return attrs

#  Competency
class CompetencySerializer(serializers.ModelSerializer):
    class Meta:
        model = Competency
        fields = ['id', 'name', 'description', 'level_descriptors', 'weight', 'order', 'is_active']

    def validate_level_descriptors(self, value):
        if len(value) != 5:
            raise serializers.ValidationError("Exactly 5 level descriptors are required.")
        for i, descriptor in enumerate(value):
            for key in ('level', 'label', 'description'):
                if key not in descriptor:
                    raise serializers.ValidationError(
                        f"Level descriptor at index {i} is missing the '{key}' field."
                    )
            if descriptor['level'] != i + 1:
                raise serializers.ValidationError(
                    f"Level descriptor at index {i} must have level={i+1}."
                )
        return value

#  ReviewCycle
class ReviewCycleListSerializer(serializers.ModelSerializer):
    participant_count = serializers.IntegerField(
        source='participants.count', read_only=True
    )
    framework_name = serializers.CharField(source='framework.name', read_only=True)
    class Meta:
        model = ReviewCycle
        fields = [
            'id', 'name', 'cycle_type', 'status', 'cycle_start', 'cycle_end',
            'self_review_deadline', 'manager_review_deadline', 'participant_count',
            'framework_name', 'created_at',
        ]

class ReviewCycleDetailSerializer(serializers.ModelSerializer):
    framework_detail = CompetencyFrameworkListSerializer(source='framework', read_only=True)
    progress_summary = serializers.SerializerMethodField()

    class Meta:
        model = ReviewCycle
        fields = '__all__'

    def get_progress_summary(self, obj):
        from .utils import get_review_progress_summary
        return get_review_progress_summary(obj, obj.organization)

class ReviewCycleWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReviewCycle
        exclude = ['organization', 'status']  # status managed by advance_cycle_phase()

    def validate(self, attrs):
        if attrs.get('manager_review_deadline') and attrs.get('self_review_deadline'):
            if attrs['manager_review_deadline'] <= attrs['self_review_deadline']:
                raise serializers.ValidationError(
                    "Manager review deadline must be after the self-review deadline."
                )
        return attrs

#  PerformanceReview
class PerformanceReviewListSerializer(serializers.ModelSerializer):
    employee_detail = UserListSerializer(source='employee', read_only=True)
    cycle_name = serializers.CharField(source='cycle.name', read_only=True)
    final_rating = serializers.IntegerField(read_only=True)

    class Meta:
        model = PerformanceReview
        fields = [
            'id', 'cycle_name', 'employee_detail', 'status',
            'self_overall_rating', 'manager_overall_rating',
            'calibrated_rating', 'final_rating', 'promotion_recommended', 'created_at',
        ]

class PerformanceReviewDetailSerializer(serializers.ModelSerializer):
    employee_detail = UserListSerializer(source='employee', read_only=True)
    manager_detail = UserListSerializer(source='manager', read_only=True)
    sections = ReviewSectionSerializer(many=True, read_only=True)
    linked_goals = GoalListSerializer(many=True, read_only=True, source='employee.goals')
    final_rating = serializers.IntegerField(read_only=True)

    class Meta:
        model = PerformanceReview
        fields = '__all__'

#  ReviewSection
class ReviewSectionSerializer(serializers.ModelSerializer):
    competency_ratings = CompetencyRatingSerializer(many=True, read_only=True)
    # Anonymize reviewer for peer sections when cycle doesn't share peer ratings
    reviewer_name = serializers.SerializerMethodField()

    class Meta:
        model = ReviewSection
        fields = [
            'id', 'section_type', 'reviewer_name', 'is_submitted', 'submitted_at',
            'strengths', 'development_areas', 'overall_comments',
            'career_aspirations', 'competency_ratings',
        ]

    def get_reviewer_name(self, obj):
        request = self.context.get('request')
        if obj.section_type == 'peer' and not obj.review.cycle.share_peer_ratings:
            return "Anonymous Peer"
        if obj.reviewer:
            return obj.reviewer.get_full_name()
        return None

class ReviewSectionWriteSerializer(serializers.ModelSerializer):
    competency_ratings = CompetencyRatingWriteSerializer(many=True, required=False)

    class Meta:
        model = ReviewSection
        fields = [
            'strengths', 'development_areas', 'overall_comments',
            'career_aspirations', 'competency_ratings',
        ]

    def update(self, instance, validated_data):
        ratings_data = validated_data.pop('competency_ratings', [])
        instance = super().update(instance, validated_data)
        for rating_data in ratings_data:
            CompetencyRating.objects.update_or_create(
                section=instance,
                competency=rating_data['competency'],
                defaults={'rating': rating_data['rating'], 'evidence': rating_data.get('evidence', '')}
            )
        return instance

#  Goal
class KeyResultSerializer(serializers.ModelSerializer):
    progress = serializers.DecimalField(max_digits=5, decimal_places=2, read_only=True)
    class Meta:
        model = KeyResult
        fields = ['id', 'title', 'description', 'kr_type', 'target_value',
                  'current_value', 'unit', 'weight', 'progress', 'is_active']

class GoalListSerializer(serializers.ModelSerializer):
    employee_detail = UserListSerializer(source='employee', read_only=True)
    key_result_count = serializers.IntegerField(source='key_results.count', read_only=True)
    class Meta:
        model = Goal
        fields = [
            'id', 'title', 'goal_type', 'status', 'progress', 'due_date',
            'employee_detail', 'key_result_count', 'weight', 'visibility',
        ]

class GoalDetailSerializer(serializers.ModelSerializer):
    key_results = KeyResultSerializer(many=True, read_only=True)
    updates = GoalUpdateSerializer(many=True, read_only=True)
    aligned_goals = GoalListSerializer(many=True, read_only=True)
    employee_detail = UserListSerializer(source='employee', read_only=True)
    class Meta:
        model = Goal
        fields = '__all__'

class GoalWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Goal
        exclude = ['organization', 'progress']

    def validate(self, attrs):
        if attrs.get('due_date') and attrs.get('start_date'):
            if attrs['due_date'] <= attrs['start_date']:
                raise serializers.ValidationError("Due date must be after start date.")
        return attrs

#  ContinuousFeedback
class ContinuousFeedbackSerializer(serializers.ModelSerializer):
    giver_detail = UserListSerializer(source='giver', read_only=True)
    receiver_detail = UserListSerializer(source='receiver', read_only=True)
    class Meta:
        model = ContinuousFeedback
        fields = '__all__'
        read_only_fields = ['giver']

class ContinuousFeedbackWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContinuousFeedback
        fields = ['receiver', 'feedback_type', 'message', 'related_value',
                  'is_public', 'linked_goal']

    def validate_receiver(self, value):
        request = self.context['request']
        if value == request.user:
            raise serializers.ValidationError("You cannot give feedback to yourself.")
        if value.organization != request.user.organization:
            raise serializers.ValidationError("Receiver must be in the same organization.")
        return value

#   PIP
class PIPMilestoneSerializer(serializers.ModelSerializer):
    is_overdue = serializers.BooleanField(read_only=True)
    class Meta:
        model = PIPMilestone
        fields = '__all__'

class PIPListSerializer(serializers.ModelSerializer):
    employee_detail = UserListSerializer(source='employee', read_only=True)
    milestone_count = serializers.IntegerField(source='milestones.count', read_only=True)
    met_milestones = serializers.SerializerMethodField()
    is_overdue = serializers.BooleanField(read_only=True)
    class Meta:
        model = PIP
        fields = ['id', 'title', 'status', 'start_date', 'end_date',
                  'employee_detail', 'milestone_count', 'met_milestones', 'is_overdue']

    def get_met_milestones(self, obj):
        return obj.milestones.filter(status='met').count()

class PIPDetailSerializer(serializers.ModelSerializer):
    employee_detail = UserListSerializer(source='employee', read_only=True)
    manager_detail = UserListSerializer(source='manager', read_only=True)
    milestones = PIPMilestoneSerializer(many=True, read_only=True)
    class Meta:
        model = PIP
        fields = '__all__'
```

---

### 8.5 API Endpoints

File: `apps/performance/urls.py`

```python
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register('frameworks', views.CompetencyFrameworkViewSet, basename='framework')
router.register('competencies', views.CompetencyViewSet, basename='competency')
router.register('cycles', views.ReviewCycleViewSet, basename='cycle')
router.register('reviews', views.PerformanceReviewViewSet, basename='review')
router.register('sections', views.ReviewSectionViewSet, basename='section')
router.register('goals', views.GoalViewSet, basename='goal')
router.register('key-results', views.KeyResultViewSet, basename='keyresult')
router.register('feedback', views.ContinuousFeedbackViewSet, basename='feedback')
router.register('pips', views.PIPViewSet, basename='pip')
router.register('pip-milestones', views.PIPMilestoneViewSet, basename='pipmilestone')
router.register('calibration-sessions', views.CalibrationSessionViewSet, basename='calibration')
```

#### Full Endpoint Reference

| Method           | URL                                                          | Permission         | Description                                             |
| ---------------- | ------------------------------------------------------------ | ------------------ | ------------------------------------------------------- |
| `GET`            | `/api/performance/frameworks/`                               | IsHRAdmin          | List competency frameworks                              |
| `POST`           | `/api/performance/frameworks/`                               | IsHRAdmin          | Create framework                                        |
| `GET`            | `/api/performance/frameworks/{id}/`                          | IsHRAdmin          | Framework detail                                        |
| `PUT/PATCH`      | `/api/performance/frameworks/{id}/`                          | IsHRAdmin          | Update framework                                        |
| `DELETE`         | `/api/performance/frameworks/{id}/`                          | IsHRAdmin          | Soft delete (set is_active=False)                       |
| `GET`            | `/api/performance/frameworks/{id}/competencies/`             | IsAuthenticated    | List competencies                                       |
| `POST`           | `/api/performance/frameworks/{id}/competencies/`             | IsHRAdmin          | Add competency                                          |
| `GET/PUT/DELETE` | `/api/performance/competencies/{id}/`                        | IsHRAdmin          | Competency CRUD                                         |
| `GET`            | `/api/performance/cycles/`                                   | IsHRAdmin          | List review cycles                                      |
| `POST`           | `/api/performance/cycles/`                                   | IsHRAdmin          | Create review cycle                                     |
| `GET`            | `/api/performance/cycles/{id}/`                              | IsHRAdmin          | Cycle detail with progress summary                      |
| `PUT/PATCH`      | `/api/performance/cycles/{id}/`                              | IsHRAdmin          | Update (only in draft status)                           |
| `POST`           | `/api/performance/cycles/{id}/launch/`                       | IsHRAdmin          | Move draft → self_review phase, notify all participants |
| `POST`           | `/api/performance/cycles/{id}/advance-phase/`                | IsHRAdmin          | Advance to next phase manually                          |
| `POST`           | `/api/performance/cycles/{id}/cancel/`                       | IsHRAdmin          | Cancel a cycle                                          |
| `GET`            | `/api/performance/cycles/{id}/participants/`                 | IsHRAdmin          | List participants                                       |
| `POST`           | `/api/performance/cycles/{id}/add-participants/`             | IsHRAdmin          | Add employees to cycle                                  |
| `DELETE`         | `/api/performance/cycles/{id}/remove-participant/{user_id}/` | IsHRAdmin          | Remove participant                                      |
| `GET`            | `/api/performance/cycles/{id}/select-peers/`                 | IsManager          | List eligible peer reviewers for employee               |
| `POST`           | `/api/performance/cycles/{id}/assign-peers/`                 | IsManager          | Assign peer reviewers                                   |
| `GET`            | `/api/performance/reviews/`                                  | IsHRAdmin          | All reviews across org (for HR view)                    |
| `GET`            | `/api/performance/reviews/mine/`                             | IsAuthenticated    | Current user's review for active cycle                  |
| `GET`            | `/api/performance/reviews/my-team/`                          | IsManager          | Reviews for direct reports                              |
| `GET`            | `/api/performance/reviews/{id}/`                             | IsOwnerOrManager   | Review detail                                           |
| `POST`           | `/api/performance/reviews/{id}/submit-self/`                 | IsOwner            | Submit self-review section                              |
| `POST`           | `/api/performance/reviews/{id}/submit-manager/`              | IsManager          | Submit manager review                                   |
| `POST`           | `/api/performance/reviews/{id}/acknowledge/`                 | IsOwner            | Employee acknowledges results                           |
| `GET`            | `/api/performance/sections/{id}/`                            | IsOwnerOrManager   | Section detail                                          |
| `PUT`            | `/api/performance/sections/{id}/`                            | IsReviewer         | Update (save draft)                                     |
| `GET`            | `/api/performance/goals/`                                    | IsAuthenticated    | My goals (filtered by employee=request.user)            |
| `GET`            | `/api/performance/goals/my-team/`                            | IsManager          | Direct reports' goals                                   |
| `GET`            | `/api/performance/goals/org/`                                | IsAuthenticated    | Org/dept-level goals (visibility=organization)          |
| `POST`           | `/api/performance/goals/`                                    | IsAuthenticated    | Create goal                                             |
| `GET/PUT/PATCH`  | `/api/performance/goals/{id}/`                               | IsOwnerOrManager   | Goal detail & update                                    |
| `DELETE`         | `/api/performance/goals/{id}/`                               | IsOwnerOrHRAdmin   | Delete goal                                             |
| `POST`           | `/api/performance/goals/{id}/updates/`                       | IsOwnerOrManager   | Post a progress update                                  |
| `GET`            | `/api/performance/goals/{id}/updates/`                       | IsOwnerOrManager   | List updates                                            |
| `GET`            | `/api/performance/key-results/{id}/`                         | IsOwnerOrManager   | Key result detail                                       |
| `PUT/PATCH`      | `/api/performance/key-results/{id}/`                         | IsOwnerOrManager   | Update key result (current_value)                       |
| `GET`            | `/api/performance/feedback/`                                 | IsAuthenticated    | Feedback I gave + received                              |
| `GET`            | `/api/performance/feedback/kudos-feed/`                      | IsAuthenticated    | Public recognition feed (org-wide)                      |
| `POST`           | `/api/performance/feedback/`                                 | IsAuthenticated    | Give feedback                                           |
| `GET`            | `/api/performance/feedback/{id}/`                            | IsOwnerOrManager   | Feedback detail                                         |
| `DELETE`         | `/api/performance/feedback/{id}/`                            | IsOwner            | Delete (giver only, within 24h)                         |
| `GET`            | `/api/performance/pips/`                                     | IsHRAdmin          | All PIPs                                                |
| `GET`            | `/api/performance/pips/mine/`                                | IsEmployee         | My PIPs                                                 |
| `GET`            | `/api/performance/pips/my-team/`                             | IsManager          | Team PIPs                                               |
| `POST`           | `/api/performance/pips/`                                     | IsHRAdmin          | Create PIP                                              |
| `GET/PUT/PATCH`  | `/api/performance/pips/{id}/`                                | IsHRAdminOrManager | PIP detail & update                                     |
| `POST`           | `/api/performance/pips/{id}/activate/`                       | IsHRAdmin          | Activate draft PIP                                      |
| `POST`           | `/api/performance/pips/{id}/close/`                          | IsHRAdmin          | Close PIP with outcome                                  |
| `GET/POST`       | `/api/performance/pips/{pip_pk}/milestones/`                 | IsHRAdminOrManager | Milestone CRUD                                          |
| `PUT/PATCH`      | `/api/performance/pip-milestones/{id}/`                      | IsHRAdminOrManager | Update milestone                                        |
| `POST`           | `/api/performance/pip-milestones/{id}/update-status/`        | IsHRAdminOrManager | Update milestone status                                 |
| `GET`            | `/api/performance/calibration-sessions/`                     | IsHRAdmin          | List sessions                                           |
| `POST`           | `/api/performance/calibration-sessions/`                     | IsHRAdmin          | Create session                                          |
| `GET/PUT`        | `/api/performance/calibration-sessions/{id}/`                | IsHRAdmin          | Session detail & update                                 |
| `POST`           | `/api/performance/calibration-sessions/{id}/complete/`       | IsHRAdmin          | Mark complete                                           |
| `GET`            | `/api/performance/analytics/`                                | IsHRAdmin          | Org-wide performance analytics                          |
| `GET`            | `/api/performance/analytics/team/`                           | IsManager          | My team's performance analytics                         |

#### View Implementation Notes

**`ReviewCycleViewSet.launch()`** — This is the most complex action:

1. Validate cycle is in `draft` status
2. For each participant, create a `PerformanceReview` record with `employee` set and `manager` captured from `employee.employee_profile.reports_to`
3. Create a `ReviewSection` of type `self` for each participant
4. If `include_peer_review=True`, set status to `not_started` (peer selection happens separately)
5. Send `review_cycle_started` notification to all participants
6. Set cycle status to `self_review`
7. Return cycle detail

**`ReviewCycleViewSet.advance_phase()`** — Calls `utils.advance_cycle_phase()`. Guards against skipping phases or going backward.

**`PerformanceReviewViewSet.submit_self()`**:

1. Get or validate the `self` ReviewSection for this review + request.user
2. Call `section.is_submitted = True`, set `submitted_at`
3. Update review status to `self_submitted`
4. Send `review_submitted` notification to manager

**`GoalViewSet`** — Filter on queryset by org. For `my-team/` action, filter `employee__in=request.user.direct_reports`.

**`ContinuousFeedbackViewSet.kudos_feed()`** — Returns `ContinuousFeedback.objects.filter(organization=org, feedback_type='recognition', is_public=True).order_by('-created_at')[:50]`

---

### 8.6 Celery Tasks

File: `apps/performance/tasks.py`

```python
@shared_task
def send_review_reminders():
    """
    Runs daily at 8am. Sends reminder notifications for:
    1. Self-reviews not submitted within 3 days of deadline
    2. Manager reviews not submitted within 3 days of deadline
    3. Peer reviews not submitted within 3 days of deadline

    Implementation:
    - Query active ReviewCycles in self_review/manager_review/peer_review phase
    - For each cycle, find PerformanceReview records with is_submitted=False
      and deadline within 3 days
    - Create Notification of appropriate type for each employee/manager
    - Also send email via Resend (reuse existing email task pattern from payroll)
    """

@shared_task
def auto_advance_review_cycle_phases():
    """
    Runs daily at 00:30. Checks if any active review cycles have passed
    a phase deadline and should auto-advance.

    Implementation:
    - Query ReviewCycles with status not in (completed, cancelled, draft)
    - For each: check if the deadline for current phase has passed
    - Call advance_cycle_phase() if yes
    - Use get_or_create pattern to avoid double-advancing
    """

@shared_task
def check_pip_milestones():
    """
    Runs daily at 9am. Checks for:
    1. Milestones due in 2 days (warn employee and manager)
    2. Milestones past due date with status=pending (notify manager as overdue)

    Implementation:
    - Query PIPMilestone with status=pending
    - For due-soon: due_date == today + 2 days
    - For overdue: due_date < today
    - Create Notification records; do not send duplicate notifications
      (check if notification for same milestone already sent today via
      Notification.objects.filter(related_object_id=milestone.id, created_at__date=today))
    """

@shared_task
def generate_cycle_summary_report(cycle_id: str):
    """
    Async task triggered after a cycle is marked results_shared.
    Generates a PDF report summarizing:
    - Rating distribution (bell curve)
    - Top competency strengths and gaps
    - Goals achievement rate
    - Promotion/compensation recommendations

    Stores report in Supabase Storage at:
    performance-reports/{org_id}/cycle-{cycle_id}/summary.pdf

    Notifies HR admins when ready via Notification.
    Uses WeasyPrint (already in requirements.txt from payroll).
    """

@shared_task
def send_goal_update_reminders():
    """
    Runs weekly on Monday. Finds Goals that are active but have had
    no GoalUpdate in the last 14 days, and reminds employees to post an update.
    """
```

---

### 8.7 Supabase Realtime Integration

The kudos feed is the primary real-time feature in Module 8.

**Backend (RLS policy):**

```sql
-- continuous_feedback table: employees see public recognition feed
CREATE POLICY "kudos_feed_read" ON continuous_feedback
  FOR SELECT TO authenticated
  USING (
    organization_id = (auth.jwt() ->> 'organization_id')::uuid
    AND (
      is_public = true
      OR giver_id = auth.uid()::uuid
      OR receiver_id = auth.uid()::uuid
    )
  );
-- No INSERT/UPDATE/DELETE for authenticated role (all writes via Django)
```

**Frontend hook:**

```typescript
// hooks/use-realtime-invalidation.ts (existing hook — reuse as-is)
useRealtimeInvalidation(
  "continuous_feedback",
  queryKeys.performance.kudosFeed(orgId),
);
// → Kudos feed auto-refreshes when anyone posts recognition
```

Also set up realtime on `performance_reviews` table for the review status dashboard:

```typescript
useRealtimeInvalidation(
  "performance_reviews",
  queryKeys.performance.myReview(cycleId),
);
```

---

### 8.8 Frontend Pages & Components

#### Page Structure

```
src/app/(dashboard)/performance/
├ page.tsx                          # Performance dashboard (overview)
├ layout.tsx                        # Performance module layout with subnav
├ cycles/
│   ├ page.tsx                      # Review cycles list (HR view)
│   ├ new/page.tsx                  # Create review cycle
│   └ [cycleId]/
│       ├ page.tsx                  # Cycle detail: progress, participants
│       ├ participants/page.tsx     # Manage participants, select peers
│       └ calibration/page.tsx     # Calibration session view
├ reviews/
│   ├ page.tsx                      # My reviews (employee self-view)
│   ├ team/page.tsx                 # My team's reviews (manager view)
│   └ [reviewId]/
│       ├ page.tsx                  # Review detail
│       ├ self/page.tsx             # Self-assessment form
│       └ manager/page.tsx         # Manager assessment form
├ goals/
│   ├ page.tsx                      # My goals dashboard
│   ├ new/page.tsx                  # Create goal
│   ├ team/page.tsx                 # My team's goals (manager view)
│   └ [goalId]/
│       ├ page.tsx                  # Goal detail + key results
│       └ edit/page.tsx             # Edit goal
├ feedback/
│   ├ page.tsx                      # My feedback (given + received)
│   └ kudos/page.tsx               # Org-wide kudos feed (realtime)
└ pips/
    ├ page.tsx                      # PIP list (HR/manager view)
    ├ new/page.tsx                  # Create PIP
    └ [pipId]/
        ├ page.tsx                  # PIP detail
        └ milestones/page.tsx      # Milestone management
```

#### Key Components

```
src/components/performance/
├ CycleStatusBadge.tsx             # Status badge with color mapping
├ CyclePhaseTimeline.tsx           # Visual timeline of cycle phases
├ ReviewProgressRing.tsx           # Circular progress for review completion %
├ CompetencyRatingSlider.tsx       # 1–5 rating input with level descriptor tooltip
├ CompetencyRatingGrid.tsx         # Grid of all competencies with sliders (used in review forms)
├ GoalCard.tsx                     # Goal card for list views
├ GoalProgressBar.tsx              # Animated progress bar with status color
├ KeyResultList.tsx                # List of key results with inline update
├ GoalUpdateFeed.tsx               # Timeline of goal updates
├ GoalStatusSelect.tsx             # Status selector with transition guards
├ KudosFeed.tsx                    # Realtime kudos feed with animation
├ KudosCard.tsx                    # Individual kudos display card
├ GiveKudosDialog.tsx              # Modal to give kudos/feedback
├ RatingDistributionChart.tsx      # Bell curve visualization (Recharts)
├ PIPStatusBadge.tsx               # PIP status badge
├ PIPMilestoneChecklist.tsx        # Checklist of milestones with status
├ CalibrationRatingMatrix.tsx      # Side-by-side rating comparison grid
├ ReviewSectionForm.tsx            # Universal review form (self/manager/peer)
├ PeerReviewerSelector.tsx         # Multi-select for peer reviewer assignment
└ PerformanceSummaryCard.tsx       # Employee card with latest rating + trend
```

#### Key Page Details

**`/performance/page.tsx` (Dashboard)**

- For employees: Shows active cycle status, their current review stage, goal progress summary, recent kudos received
- For managers: Shows team review completion %, team goal achievement, PIP alerts
- For HR: Shows org-wide cycle progress, rating distribution bell curve, pending calibrations, active PIPs count
- Use `HydrationBoundary` with RSC prefetch for performance

**`/performance/reviews/[reviewId]/self/page.tsx` (Self-Assessment Form)**

- Two-panel layout: left = written responses (strengths, development areas, career aspirations), right = competency ratings
- `CompetencyRatingGrid` renders all competencies from the cycle's framework
- Auto-save draft on every field blur (PATCH to `/api/performance/sections/{id}/`)
- Submit button triggers `submit_self` action
- Show progress: "4/8 competencies rated"
- Stepper header showing all phases with current highlighted

**`/performance/goals/page.tsx` (Goals Dashboard)**

- OKR-style view: cards organized by status column (active, on_track, at_risk, completed)
- Progress rings per goal
- Inline "Post Update" button that opens `GoalUpdateDialog`
- Filter by: cycle, time period, status, goal type
- "New Goal" button opens create form

**`/performance/feedback/kudos/page.tsx` (Kudos Feed)**

- Masonry or card feed layout
- Realtime: new kudos appear with slide-in animation via `useRealtimeInvalidation`
- "Give Kudos" FAB opens `GiveKudosDialog`
- Filter by company value, team, date range
- Each card shows: giver avatar, receiver avatar, message, value badge, timestamp

---

### 8.9 TanStack Query Hooks

File: `src/hooks/use-performance.ts`

```typescript
//  Competency Frameworks
export function useCompetencyFrameworks() {
  return useQuery({
    queryKey: queryKeys.performance.frameworks(),
    queryFn: () => api.get('/performance/frameworks/'),
  })
}

export function useCompetencyFramework(id: string) {
  return useQuery({
    queryKey: queryKeys.performance.framework(id),
    queryFn: () => api.get(`/performance/frameworks/${id}/`),
    enabled: !!id,
  })
}

export function useCreateCompetencyFramework() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (data: CompetencyFrameworkWrite) =>
      api.post('/performance/frameworks/', data),
    onSuccess: () => queryClient.invalidateQueries({
      queryKey: queryKeys.performance.frameworks(),
    }),
  })
}

//  Review Cycles
export function useReviewCycles() { ... }
export function useReviewCycle(id: string) { ... }
export function useCreateReviewCycle() { ... }
export function useUpdateReviewCycle(id: string) { ... }
export function useLaunchReviewCycle() { ... }
export function useAdvanceCyclePhase() { ... }
export function useCancelReviewCycle() { ... }
export function useCycleParticipants(cycleId: string) { ... }
export function useAddParticipants() { ... }
export function useAssignPeers() { ... }

//  Performance Reviews
export function useMyReview(cycleId?: string) {
  return useQuery({
    queryKey: queryKeys.performance.myReview(cycleId),
    queryFn: () => api.get('/performance/reviews/mine/', { params: { cycle: cycleId } }),
  })
}
export function useTeamReviews(cycleId?: string) { ... }
export function useAllReviews(params?: ReviewFilters) { ... }
export function useReview(id: string) { ... }
export function useSubmitSelfReview() { ... }
export function useSubmitManagerReview() { ... }
export function useAcknowledgeReview() { ... }

//  Review Sections
export function useReviewSection(id: string) { ... }
export function useUpdateReviewSection() {
  // Implements auto-save with debounce:
  // - 500ms debounce on keystroke
  // - Immediate save on blur
  // - Optimistic update on competency rating change
}

//  Goals
export function useMyGoals(params?: GoalFilters) { ... }
export function useTeamGoals(params?: GoalFilters) { ... }
export function useOrgGoals() { ... }
export function useGoal(id: string) { ... }
export function useCreateGoal() { ... }
export function useUpdateGoal() {
  // Optimistic update for status/progress changes
}
export function useDeleteGoal() { ... }
export function useGoalUpdates(goalId: string) { ... }
export function usePostGoalUpdate() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ goalId, data }: { goalId: string; data: GoalUpdateWrite }) =>
      api.post(`/performance/goals/${goalId}/updates/`, data),
    onSuccess: (_, { goalId }) => {
      // Invalidate both the goal (for progress) and the update feed
      queryClient.invalidateQueries({ queryKey: queryKeys.performance.goal(goalId) })
      queryClient.invalidateQueries({ queryKey: queryKeys.performance.goalUpdates(goalId) })
    },
  })
}
export function useUpdateKeyResult() { ... }

//  Continuous Feedback / Kudos
export function useMyFeedback() { ... }
export function useKudosFeed() {
  return useQuery({
    queryKey: queryKeys.performance.kudosFeed(),
    queryFn: () => api.get('/performance/feedback/kudos-feed/'),
    staleTime: 30 * 1000,  // 30s — realtime keeps this fresh
  })
}
export function useGiveFeedback() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (data: FeedbackWrite) => api.post('/performance/feedback/', data),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.performance.myFeedback() })
      if (data.feedback_type === 'recognition') {
        queryClient.invalidateQueries({ queryKey: queryKeys.performance.kudosFeed() })
      }
    },
  })
}

//  PIPs
export function usePIPs(params?: PIPFilters) { ... }
export function useMyPIPs() { ... }
export function useTeamPIPs() { ... }
export function usePIP(id: string) { ... }
export function useCreatePIP() { ... }
export function useUpdatePIP() { ... }
export function useActivatePIP() { ... }
export function useClosePIP() { ... }
export function usePIPMilestones(pipId: string) { ... }
export function useUpdateMilestoneStatus() { ... }

//  Analytics
export function usePerformanceAnalytics() { ... }
export function useTeamPerformanceAnalytics() { ... }
```

**Query Key Extensions** (add to `src/lib/query-keys.ts`):

```typescript
performance: {
  frameworks: () => ['performance', 'frameworks'] as const,
  framework: (id: string) => ['performance', 'frameworks', id] as const,
  cycles: () => ['performance', 'cycles'] as const,
  cycle: (id: string) => ['performance', 'cycles', id] as const,
  cycleParticipants: (id: string) => ['performance', 'cycles', id, 'participants'] as const,
  reviews: (filters?: object) => ['performance', 'reviews', filters] as const,
  myReview: (cycleId?: string) => ['performance', 'reviews', 'mine', cycleId] as const,
  teamReviews: (cycleId?: string) => ['performance', 'reviews', 'team', cycleId] as const,
  review: (id: string) => ['performance', 'reviews', id] as const,
  section: (id: string) => ['performance', 'sections', id] as const,
  goals: (filters?: object) => ['performance', 'goals', filters] as const,
  myGoals: (filters?: object) => ['performance', 'goals', 'mine', filters] as const,
  teamGoals: (filters?: object) => ['performance', 'goals', 'team', filters] as const,
  goal: (id: string) => ['performance', 'goals', id] as const,
  goalUpdates: (goalId: string) => ['performance', 'goals', goalId, 'updates'] as const,
  myFeedback: () => ['performance', 'feedback', 'mine'] as const,
  kudosFeed: () => ['performance', 'feedback', 'kudos'] as const,
  pips: (filters?: object) => ['performance', 'pips', filters] as const,
  myPIPs: () => ['performance', 'pips', 'mine'] as const,
  pip: (id: string) => ['performance', 'pips', id] as const,
  pipMilestones: (pipId: string) => ['performance', 'pips', pipId, 'milestones'] as const,
  calibration: (id: string) => ['performance', 'calibration', id] as const,
  analytics: () => ['performance', 'analytics'] as const,
  teamAnalytics: () => ['performance', 'analytics', 'team'] as const,
},
```

---

## Module 9 — Learning & Development

### 9.1 Django App Structure

```
apps/learning/
├ __init__.py
├ apps.py
├ models.py
├ serializers.py
├ views.py
├ urls.py
├ utils.py           # Skill gap analysis, recommendation logic
├ tasks.py           # Certification expiry checks, budget alerts
├ signals.py         # Enrollment notifications, completion triggers
├ admin.py
├ filters.py
└ migrations/
    └ 0001_initial.py
```

---

### 9.2 Data Models

---

#### Model: `SkillCategory`

Top-level categorization for skills (e.g., Technical, Leadership, Communication).

```python
class SkillCategory(TenantModel):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    color = models.CharField(max_length=7, default='#6366F1', help_text="Hex color for UI display.")
    icon = models.CharField(max_length=50, blank=True, help_text="Lucide icon name.")
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = [('organization', 'name')]
        ordering = ['order', 'name']
```

---

#### Model: `Skill`

An individual skill that can be acquired, assessed, and used for gap analysis.

```python
SKILL_LEVEL_CHOICES = [
    (1, 'Beginner'),
    (2, 'Elementary'),
    (3, 'Intermediate'),
    (4, 'Advanced'),
    (5, 'Expert'),
]

class Skill(TenantModel):
    category = models.ForeignKey(
        SkillCategory, on_delete=models.SET_NULL,
        null=True, related_name='skills'
    )
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    # Level descriptors (what each level looks like for this specific skill)
    level_descriptors = models.JSONField(
        default=list,
        help_text="Optional: descriptions for each of the 5 levels."
    )
    # pgvector embedding — used for skill similarity matching (Phase 4 AI)
    # Null until the Phase 4 AI module populates it via OpenAI embedding API
    embedding = models.JSONField(
        null=True, blank=True,
        help_text="OpenAI text-embedding-3-small vector. Populated in Phase 4."
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = [('organization', 'name')]
        ordering = ['category__name', 'name']
        indexes = [
            models.Index(fields=['organization', 'category']),
        ]
```

**Implementation note:** The `embedding` field is stored as `JSONField` now so it's in the schema from day one. In Phase 4, it will be migrated to a proper `pgvector` column using `ALTER TABLE learning_skill ADD COLUMN embedding_vector vector(1536)`. Stubbing it now avoids a disruptive schema change later.

---

#### Model: `EmployeeSkill`

Records an employee's current proficiency level in a skill, with optional endorsements.

```python
SKILL_SOURCE_CHOICES = [
    ('self_reported', 'Self-Reported'),
    ('manager_assessed', 'Manager Assessed'),
    ('course_completed', 'Completed via Course'),
    ('certification', 'Verified via Certification'),
]

class EmployeeSkill(TenantModel):
    employee = models.ForeignKey(
        'accounts.User', on_delete=models.CASCADE, related_name='employee_skills'
    )
    skill = models.ForeignKey(
        Skill, on_delete=models.CASCADE, related_name='employee_skills'
    )
    current_level = models.PositiveSmallIntegerField(
        choices=SKILL_LEVEL_CHOICES,
        help_text="Employee's current proficiency level (1–5)."
    )
    target_level = models.PositiveSmallIntegerField(
        choices=SKILL_LEVEL_CHOICES, null=True, blank=True,
        help_text="Desired level (drives learning recommendations)."
    )
    source = models.CharField(max_length=20, choices=SKILL_SOURCE_CHOICES, default='self_reported')
    notes = models.TextField(blank=True)
    # Manager endorsement
    endorsed_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='skill_endorsements'
    )
    endorsed_at = models.DateTimeField(null=True, blank=True)
    last_assessed_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [('employee', 'skill')]
        indexes = [
            models.Index(fields=['organization', 'employee']),
            models.Index(fields=['organization', 'skill']),
        ]

    @property
    def skill_gap(self):
        """Returns gap between target and current, or 0 if no target set."""
        if self.target_level:
            return max(0, self.target_level - self.current_level)
        return 0
```

---

#### Model: `Course`

A learning course, either internal (content hosted) or external (link out).

```python
COURSE_TYPE_CHOICES = [
    ('internal', 'Internal (TruHR-hosted)'),
    ('external', 'External (Link out)'),
    ('blended', 'Blended (Online + In-person)'),
    ('in_person', 'In-Person / Workshop'),
    ('webinar', 'Webinar'),
]

COURSE_STATUS_CHOICES = [
    ('draft', 'Draft'),
    ('published', 'Published'),
    ('archived', 'Archived'),
]

DIFFICULTY_CHOICES = [
    ('beginner', 'Beginner'),
    ('intermediate', 'Intermediate'),
    ('advanced', 'Advanced'),
]

class Course(TenantModel):
    title = models.CharField(max_length=300)
    slug = models.SlugField(max_length=300)
    description = models.TextField()
    course_type = models.CharField(max_length=20, choices=COURSE_TYPE_CHOICES)
    status = models.CharField(max_length=20, choices=COURSE_STATUS_CHOICES, default='draft')
    difficulty = models.CharField(max_length=20, choices=DIFFICULTY_CHOICES, default='beginner')

    # Content
    thumbnail_url = models.URLField(blank=True)
    external_url = models.URLField(
        blank=True, help_text="For external courses: link to the course platform."
    )
    duration_hours = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True,
        help_text="Estimated completion time in hours."
    )

    # Skills this course teaches
    skills_taught = models.ManyToManyField(
        Skill, blank=True, related_name='courses',
        help_text="Skills employees will develop by completing this course."
    )

    # Tags (JSONField list of strings for flexible tagging)
    tags = models.JSONField(default=list)

    # Provider (for external courses)
    provider_name = models.CharField(max_length=200, blank=True)
    provider_url = models.URLField(blank=True)

    # Cost
    cost_per_seat = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True,
        help_text="Cost in organization's default currency. Null = free."
    )

    # Settings
    max_enrollments = models.PositiveIntegerField(
        null=True, blank=True, help_text="Null = unlimited."
    )
    requires_manager_approval = models.BooleanField(
        default=False,
        help_text="If True, employee must get manager approval before enrolling."
    )
    is_mandatory = models.BooleanField(
        default=False, help_text="Pushed to all active employees."
    )

    # Full-text search
    search_vector = SearchVectorField(null=True, blank=True)

    # Metadata
    created_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL,
        null=True, related_name='created_courses'
    )

    class Meta:
        unique_together = [('organization', 'slug')]
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['organization', 'status']),
            models.Index(fields=['organization', 'course_type']),
            GinIndex(fields=['search_vector'], name='course_search_gin_idx'),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    @property
    def enrollment_count(self):
        return self.enrollments.filter(
            status__in=['enrolled', 'in_progress', 'completed']
        ).count()

    @property
    def completion_count(self):
        return self.enrollments.filter(status='completed').count()

    @property
    def completion_rate(self):
        total = self.enrollment_count
        if total == 0:
            return 0
        return round((self.completion_count / total) * 100, 1)
```

**Signal:** After `Course` save, update `search_vector` using `SearchVector('title', weight='A') + SearchVector('description', weight='B') + SearchVector('tags', weight='C')`.

---

#### Model: `CourseModule`

An ordered section or module within a course. Only meaningful for internal courses.

```python
MODULE_TYPE_CHOICES = [
    ('video', 'Video'),
    ('text', 'Text/Article'),
    ('quiz', 'Quiz'),
    ('assignment', 'Assignment'),
    ('live_session', 'Live Session'),
]

class CourseModule(TenantModel):
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name='modules'
    )
    title = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    module_type = models.CharField(max_length=20, choices=MODULE_TYPE_CHOICES)
    content_url = models.URLField(blank=True, help_text="Video/document URL.")
    content_text = models.TextField(blank=True, help_text="For text-based modules.")
    duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    order = models.PositiveIntegerField(default=0)
    is_required = models.BooleanField(
        default=True, help_text="If False, module is optional within the course."
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['order']
        unique_together = [('course', 'order')]
```

---

#### Model: `CourseEnrollment`

An employee's enrollment in a course. Tracks progress and completion.

```python
ENROLLMENT_STATUS_CHOICES = [
    ('pending_approval', 'Pending Manager Approval'),
    ('enrolled', 'Enrolled'),
    ('in_progress', 'In Progress'),
    ('completed', 'Completed'),
    ('dropped', 'Dropped'),
    ('failed', 'Failed'),
]

class CourseEnrollment(TenantModel):
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name='enrollments'
    )
    employee = models.ForeignKey(
        'accounts.User', on_delete=models.CASCADE, related_name='course_enrollments'
    )
    status = models.CharField(
        max_length=20, choices=ENROLLMENT_STATUS_CHOICES, default='enrolled'
    )
    progress_pct = models.DecimalField(
        max_digits=5, decimal_places=2, default=0,
        help_text="0–100. Aggregated from completed required modules."
    )

    # Enrollment source
    enrolled_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='enrollments_created',
        help_text="Who enrolled this employee (self, manager, or HR)."
    )
    # Approval workflow
    approved_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='enrollments_approved'
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    # Dates
    enrolled_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    due_date = models.DateField(
        null=True, blank=True, help_text="Completion deadline (mandatory courses)."
    )
    completed_at = models.DateTimeField(null=True, blank=True)

    # Cost tracking
    cost_charged = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True,
        help_text="Actual cost charged to learning budget."
    )
    budget_expense = models.ForeignKey(
        'LearningBudgetExpense', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='enrollments'
    )

    # Feedback on completion
    completion_rating = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="Employee's 1–5 rating of the course."
    )
    completion_notes = models.TextField(blank=True)

    class Meta:
        unique_together = [('course', 'employee')]
        indexes = [
            models.Index(fields=['organization', 'employee', 'status']),
            models.Index(fields=['organization', 'course', 'status']),
            models.Index(fields=['due_date', 'status']),
        ]

    def recalculate_progress(self):
        """
        Recalculates progress from required CourseModuleCompletion records.
        Called after each ModuleCompletion is saved.
        """
        required_modules = self.course.modules.filter(is_required=True, is_active=True)
        total = required_modules.count()
        if total == 0:
            return
        completed = ModuleCompletion.objects.filter(
            enrollment=self, module__in=required_modules
        ).count()
        self.progress_pct = (completed / total) * 100
        if self.progress_pct >= 100:
            self.status = 'completed'
            self.completed_at = timezone.now()
            # Trigger skill level update for skills_taught
            self._award_skills()
        elif self.status == 'enrolled':
            self.status = 'in_progress'
            if not self.started_at:
                self.started_at = timezone.now()
        self.save(update_fields=['progress_pct', 'status', 'completed_at', 'started_at', 'updated_at'])

    def _award_skills(self):
        """
        On course completion, update EmployeeSkill for each taught skill.
        If employee has no record: create at Beginner (1).
        If employee has a record below Intermediate (3): bump to Intermediate.
        Source set to 'course_completed'.
        """
        for skill in self.course.skills_taught.all():
            obj, created = EmployeeSkill.objects.get_or_create(
                organization=self.organization,
                employee=self.employee,
                skill=skill,
                defaults={'current_level': 1, 'source': 'course_completed'},
            )
            if not created and obj.current_level < 3:
                obj.current_level = 3
                obj.source = 'course_completed'
                obj.save(update_fields=['current_level', 'source', 'updated_at'])
```

---

#### Model: `ModuleCompletion`

Records that an employee completed a specific module within a course.

```python
class ModuleCompletion(TenantModel):
    enrollment = models.ForeignKey(
        CourseEnrollment, on_delete=models.CASCADE, related_name='module_completions'
    )
    module = models.ForeignKey(
        CourseModule, on_delete=models.CASCADE, related_name='completions'
    )
    completed_at = models.DateTimeField(auto_now_add=True)
    time_spent_minutes = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        unique_together = [('enrollment', 'module')]
```

**Signal:** After `ModuleCompletion` is created, call `enrollment.recalculate_progress()`.

---

#### Model: `LearningPath`

A curated, ordered collection of courses designed to develop specific skills or roles.

```python
class LearningPath(TenantModel):
    title = models.CharField(max_length=300)
    description = models.TextField()
    thumbnail_url = models.URLField(blank=True)
    target_role = models.CharField(
        max_length=200, blank=True,
        help_text="Job title or role this path prepares employees for."
    )
    # Skills this path builds
    target_skills = models.ManyToManyField(
        Skill, blank=True, related_name='learning_paths'
    )
    courses = models.ManyToManyField(
        Course, through='LearningPathCourse', related_name='learning_paths'
    )
    estimated_duration_hours = models.DecimalField(
        max_digits=6, decimal_places=2, null=True, blank=True
    )
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL, null=True
    )

    class Meta:
        ordering = ['title']
```

---

#### Model: `LearningPathCourse`

The through model for ordering courses within a learning path.

```python
class LearningPathCourse(models.Model):
    """No organization field — inherits scope from LearningPath."""
    learning_path = models.ForeignKey(
        LearningPath, on_delete=models.CASCADE, related_name='path_courses'
    )
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name='path_entries'
    )
    order = models.PositiveIntegerField(default=0)
    is_required = models.BooleanField(
        default=True, help_text="If False, this course is optional within the path."
    )

    class Meta:
        unique_together = [('learning_path', 'course')]
        ordering = ['order']
```

---

#### Model: `LearningPathEnrollment`

An employee's enrollment in a full learning path.

```python
class LearningPathEnrollment(TenantModel):
    learning_path = models.ForeignKey(
        LearningPath, on_delete=models.CASCADE, related_name='enrollments'
    )
    employee = models.ForeignKey(
        'accounts.User', on_delete=models.CASCADE, related_name='path_enrollments'
    )
    enrolled_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='path_enrollments_created'
    )
    status = models.CharField(
        max_length=20,
        choices=[
            ('in_progress', 'In Progress'),
            ('completed', 'Completed'),
            ('dropped', 'Dropped'),
        ],
        default='in_progress'
    )
    progress_pct = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    enrolled_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = [('learning_path', 'employee')]
```

**Signal:** When a `CourseEnrollment` is completed, check if the employee has a `LearningPathEnrollment` for any path that includes this course and recalculate `progress_pct`.

---

#### Model: `Certification`

A certification type that employees can earn (e.g., "PMP", "AWS Solutions Architect").

```python
class Certification(TenantModel):
    name = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    issuing_body = models.CharField(
        max_length=200, blank=True, help_text="e.g., PMI, AWS, SHRM"
    )
    # Which skill(s) this cert validates
    validates_skills = models.ManyToManyField(
        Skill, blank=True, related_name='certifications'
    )
    validity_period_months = models.PositiveIntegerField(
        null=True, blank=True,
        help_text="How long the cert is valid. Null = never expires."
    )
    renewal_notice_days = models.PositiveIntegerField(
        default=60,
        help_text="Days before expiry to send renewal alert notification."
    )
    verification_url = models.URLField(
        blank=True, help_text="URL where cert can be publicly verified."
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = [('organization', 'name')]
        ordering = ['name']
```

---

#### Model: `EmployeeCertification`

An employee's record of holding a specific certification.

```python
CERT_STATUS_CHOICES = [
    ('active', 'Active'),
    ('expired', 'Expired'),
    ('expiring_soon', 'Expiring Soon'),
    ('revoked', 'Revoked'),
    ('in_progress', 'In Progress (pursuing)'),
]

class EmployeeCertification(TenantModel):
    employee = models.ForeignKey(
        'accounts.User', on_delete=models.CASCADE, related_name='certifications'
    )
    certification = models.ForeignKey(
        Certification, on_delete=models.CASCADE, related_name='employee_certifications'
    )
    status = models.CharField(max_length=20, choices=CERT_STATUS_CHOICES, default='active')
    issued_date = models.DateField()
    expiry_date = models.DateField(null=True, blank=True)
    certificate_number = models.CharField(max_length=200, blank=True)
    certificate_url = models.URLField(
        blank=True, help_text="URL or Supabase Storage path to the certificate document."
    )
    notes = models.TextField(blank=True)

    # Notification tracking (avoid duplicate alerts)
    expiry_notified_at = models.DateTimeField(
        null=True, blank=True,
        help_text="When the expiry alert was last sent."
    )

    class Meta:
        indexes = [
            models.Index(fields=['organization', 'employee']),
            models.Index(fields=['expiry_date', 'status']),
        ]
        ordering = ['-issued_date']

    def save(self, *args, **kwargs):
        # Auto-set status based on expiry_date
        if self.expiry_date:
            today = timezone.now().date()
            cert = self.certification
            notice_days = cert.renewal_notice_days
            if self.expiry_date < today:
                self.status = 'expired'
            elif self.expiry_date <= today + timedelta(days=notice_days):
                self.status = 'expiring_soon'
            else:
                self.status = 'active'
        super().save(*args, **kwargs)
```

---

#### Model: `LearningBudget`

Annual budget allocation for employee learning. Can be per-employee or per-department.

```python
class LearningBudget(TenantModel):
    BUDGET_SCOPE_CHOICES = [
        ('employee', 'Per Employee'),
        ('department', 'Per Department'),
    ]
    scope = models.CharField(max_length=20, choices=BUDGET_SCOPE_CHOICES)
    year = models.PositiveIntegerField(help_text="Fiscal year this budget covers.")
    employee = models.ForeignKey(
        'accounts.User', on_delete=models.CASCADE,
        null=True, blank=True, related_name='learning_budgets'
    )
    department = models.ForeignKey(
        'departments.Department', on_delete=models.CASCADE,
        null=True, blank=True, related_name='learning_budgets'
    )
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default='GHS')
    notes = models.TextField(blank=True)

    class Meta:
        indexes = [
            models.Index(fields=['organization', 'year', 'scope']),
        ]

    @property
    def spent_amount(self):
        return self.expenses.filter(
            status__in=['approved', 'paid']
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0')

    @property
    def remaining_amount(self):
        return self.total_amount - self.spent_amount

    @property
    def utilization_pct(self):
        if self.total_amount == 0:
            return 0
        return round((self.spent_amount / self.total_amount) * 100, 1)

    def clean(self):
        if self.scope == 'employee' and not self.employee:
            raise ValidationError("Employee-scoped budgets must specify an employee.")
        if self.scope == 'department' and not self.department:
            raise ValidationError("Department-scoped budgets must specify a department.")
```

---

#### Model: `LearningBudgetExpense`

An individual expense against a learning budget (course enrollment fee, training materials, conference registration).

```python
EXPENSE_STATUS_CHOICES = [
    ('pending', 'Pending Approval'),
    ('approved', 'Approved'),
    ('paid', 'Paid'),
    ('rejected', 'Rejected'),
    ('reimbursed', 'Reimbursed'),
]

EXPENSE_CATEGORY_CHOICES = [
    ('course_fee', 'Course / Training Fee'),
    ('certification_exam', 'Certification Exam'),
    ('conference', 'Conference / Event'),
    ('books_materials', 'Books & Materials'),
    ('travel', 'Travel & Accommodation'),
    ('software_tools', 'Software / Tools'),
    ('other', 'Other'),
]

class LearningBudgetExpense(TenantModel):
    budget = models.ForeignKey(
        LearningBudget, on_delete=models.CASCADE, related_name='expenses'
    )
    employee = models.ForeignKey(
        'accounts.User', on_delete=models.CASCADE, related_name='learning_expenses'
    )
    category = models.CharField(max_length=30, choices=EXPENSE_CATEGORY_CHOICES)
    description = models.CharField(max_length=500)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default='GHS')
    receipt_url = models.URLField(blank=True)
    status = models.CharField(max_length=20, choices=EXPENSE_STATUS_CHOICES, default='pending')
    approved_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='approved_expenses'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    expense_date = models.DateField()

    class Meta:
        indexes = [
            models.Index(fields=['organization', 'employee', 'status']),
            models.Index(fields=['budget', 'status']),
        ]
        ordering = ['-expense_date']
```

---

### 9.3 Business Logic & Utilities

File: `apps/learning/utils.py`

```python
def get_skill_gaps_for_employee(employee_user) -> list[dict]:
    """
    Returns a ranked list of skill gaps:
    [
        {
            'skill': Skill,
            'current_level': int,
            'target_level': int,
            'gap': int,
            'recommended_courses': QuerySet[Course],
        },
        ...
    ]

    Logic:
    1. Get all EmployeeSkill records where target_level > current_level
    2. For each gap, find Courses that teach that skill and are Published
    3. Sort by gap size descending
    """

def get_personalized_recommendations(employee_user, limit=5) -> list[Course]:
    """
    Returns up to `limit` recommended courses for an employee.

    Priority order:
    1. Mandatory courses not yet enrolled in
    2. Courses that address skill gaps (from get_skill_gaps_for_employee)
    3. Courses popular in employee's department (by enrollment count)
    4. Courses in enrolled learning paths not yet started

    Excludes: courses already completed or dropped.
    Phase 4 will replace steps 2–4 with pgvector similarity search.
    """

def calculate_team_skill_coverage(manager_user) -> dict:
    """
    Returns a skills coverage map for a manager's direct reports:
    {
        skill_id: {
            'skill_name': str,
            'employees_with_skill': int,
            'total_employees': int,
            'coverage_pct': float,
            'avg_level': float,
        }
    }
    Used in the manager analytics dashboard.
    """

def get_org_learning_analytics(organization) -> dict:
    """
    Returns org-wide stats:
    - Total enrollments (current year)
    - Completion rate
    - Avg course rating
    - Most popular courses
    - Learning budget utilization rate
    - Certifications expiring in 60 days
    """
```

---

### 9.4 Serializers

File: `apps/learning/serializers.py`

```python
#  SkillCategory
class SkillCategorySerializer(serializers.ModelSerializer):
    skill_count = serializers.IntegerField(source='skills.count', read_only=True)
    class Meta:
        model = SkillCategory
        fields = ['id', 'name', 'description', 'color', 'icon', 'order',
                  'is_active', 'skill_count']

#  Skill
class SkillListSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    class Meta:
        model = Skill
        fields = ['id', 'name', 'description', 'category_name', 'is_active']

class SkillDetailSerializer(serializers.ModelSerializer):
    category_detail = SkillCategorySerializer(source='category', read_only=True)
    employee_count = serializers.IntegerField(source='employee_skills.count', read_only=True)
    course_count = serializers.IntegerField(source='courses.count', read_only=True)
    class Meta:
        model = Skill
        exclude = ['embedding']  # Never expose embeddings to clients

#  EmployeeSkill
class EmployeeSkillSerializer(serializers.ModelSerializer):
    skill_detail = SkillListSerializer(source='skill', read_only=True)
    skill_gap = serializers.IntegerField(read_only=True)
    endorsed_by_name = serializers.CharField(source='endorsed_by.get_full_name', read_only=True)
    class Meta:
        model = EmployeeSkill
        fields = ['id', 'skill', 'skill_detail', 'current_level', 'target_level',
                  'source', 'notes', 'skill_gap', 'endorsed_by_name',
                  'endorsed_at', 'last_assessed_at']
        read_only_fields = ['endorsed_by', 'endorsed_at', 'last_assessed_at']

class EmployeeSkillWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmployeeSkill
        fields = ['skill', 'current_level', 'target_level', 'notes']

    def validate_current_level(self, value):
        if not (1 <= value <= 5):
            raise serializers.ValidationError("Level must be between 1 and 5.")
        return value

#  Course
class CourseListSerializer(serializers.ModelSerializer):
    skills_taught_names = serializers.SerializerMethodField()
    enrollment_count = serializers.IntegerField(read_only=True)
    completion_rate = serializers.DecimalField(max_digits=5, decimal_places=1, read_only=True)
    is_enrolled = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = ['id', 'title', 'slug', 'course_type', 'status', 'difficulty',
                  'thumbnail_url', 'duration_hours', 'skills_taught_names',
                  'provider_name', 'cost_per_seat', 'enrollment_count',
                  'completion_rate', 'is_enrolled', 'is_mandatory',
                  'requires_manager_approval', 'tags']

    def get_skills_taught_names(self, obj):
        return [s.name for s in obj.skills_taught.all()]

    def get_is_enrolled(self, obj):
        request = self.context.get('request')
        if not request:
            return False
        return obj.enrollments.filter(
            employee=request.user,
            status__in=['enrolled', 'in_progress', 'completed']
        ).exists()

class CourseDetailSerializer(serializers.ModelSerializer):
    skills_taught_detail = SkillListSerializer(source='skills_taught', many=True, read_only=True)
    modules = CourseModuleSerializer(many=True, read_only=True)
    my_enrollment = serializers.SerializerMethodField()
    enrollment_count = serializers.IntegerField(read_only=True)
    completion_rate = serializers.DecimalField(max_digits=5, decimal_places=1, read_only=True)

    class Meta:
        model = Course
        exclude = ['search_vector']

    def get_my_enrollment(self, obj):
        request = self.context.get('request')
        if not request:
            return None
        enrollment = obj.enrollments.filter(employee=request.user).first()
        if enrollment:
            return CourseEnrollmentDetailSerializer(enrollment).data
        return None

class CourseWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Course
        exclude = ['organization', 'search_vector', 'created_by']

#  CourseModule
class CourseModuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = CourseModule
        fields = ['id', 'title', 'description', 'module_type', 'content_url',
                  'content_text', 'duration_minutes', 'order', 'is_required', 'is_active']

#  CourseEnrollment
class CourseEnrollmentListSerializer(serializers.ModelSerializer):
    course_title = serializers.CharField(source='course.title', read_only=True)
    course_thumbnail = serializers.CharField(source='course.thumbnail_url', read_only=True)
    employee_detail = UserListSerializer(source='employee', read_only=True)
    class Meta:
        model = CourseEnrollment
        fields = ['id', 'course', 'course_title', 'course_thumbnail', 'employee_detail',
                  'status', 'progress_pct', 'enrolled_at', 'due_date', 'completed_at']

class CourseEnrollmentDetailSerializer(serializers.ModelSerializer):
    course_detail = CourseListSerializer(source='course', read_only=True)
    employee_detail = UserListSerializer(source='employee', read_only=True)
    module_completions = ModuleCompletionSerializer(many=True, read_only=True)
    class Meta:
        model = CourseEnrollment
        fields = '__all__'

#  LearningPath
class LearningPathListSerializer(serializers.ModelSerializer):
    course_count = serializers.IntegerField(source='courses.count', read_only=True)
    target_skills_names = serializers.SerializerMethodField()
    my_enrollment = serializers.SerializerMethodField()
    class Meta:
        model = LearningPath
        fields = ['id', 'title', 'description', 'thumbnail_url', 'target_role',
                  'estimated_duration_hours', 'course_count', 'target_skills_names',
                  'my_enrollment', 'is_active']

    def get_target_skills_names(self, obj):
        return [s.name for s in obj.target_skills.all()]

    def get_my_enrollment(self, obj):
        request = self.context.get('request')
        if not request:
            return None
        enrollment = obj.enrollments.filter(employee=request.user).first()
        if enrollment:
            return {'status': enrollment.status, 'progress_pct': enrollment.progress_pct}
        return None

class LearningPathDetailSerializer(serializers.ModelSerializer):
    path_courses = LearningPathCourseSerializer(many=True, read_only=True)
    target_skills_detail = SkillListSerializer(source='target_skills', many=True, read_only=True)
    class Meta:
        model = LearningPath
        fields = '__all__'

#  Certification
class CertificationSerializer(serializers.ModelSerializer):
    validates_skills_names = serializers.SerializerMethodField()
    class Meta:
        model = Certification
        fields = ['id', 'name', 'description', 'issuing_body', 'validates_skills_names',
                  'validity_period_months', 'renewal_notice_days', 'verification_url', 'is_active']

    def get_validates_skills_names(self, obj):
        return [s.name for s in obj.validates_skills.all()]

class EmployeeCertificationSerializer(serializers.ModelSerializer):
    certification_detail = CertificationSerializer(source='certification', read_only=True)
    employee_detail = UserListSerializer(source='employee', read_only=True)
    days_until_expiry = serializers.SerializerMethodField()
    class Meta:
        model = EmployeeCertification
        fields = '__all__'

    def get_days_until_expiry(self, obj):
        if obj.expiry_date:
            delta = obj.expiry_date - timezone.now().date()
            return delta.days
        return None

#  LearningBudget
class LearningBudgetSerializer(serializers.ModelSerializer):
    spent_amount = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    remaining_amount = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    utilization_pct = serializers.DecimalField(max_digits=5, decimal_places=1, read_only=True)
    employee_detail = UserListSerializer(source='employee', read_only=True)
    class Meta:
        model = LearningBudget
        fields = '__all__'

#  Analytics Serializer (response-only, no model)
class LearningAnalyticsSerializer(serializers.Serializer):
    total_enrollments_ytd = serializers.IntegerField()
    total_completions_ytd = serializers.IntegerField()
    overall_completion_rate = serializers.DecimalField(max_digits=5, decimal_places=1)
    avg_course_rating = serializers.DecimalField(max_digits=3, decimal_places=1)
    most_popular_courses = CourseListSerializer(many=True)
    budget_utilization_pct = serializers.DecimalField(max_digits=5, decimal_places=1)
    certifications_expiring_soon = EmployeeCertificationSerializer(many=True)
    skill_coverage_summary = serializers.ListField()
```

---

### 9.5 API Endpoints

File: `apps/learning/urls.py`

```python
router = DefaultRouter()
router.register('skill-categories', views.SkillCategoryViewSet, basename='skillcategory')
router.register('skills', views.SkillViewSet, basename='skill')
router.register('employee-skills', views.EmployeeSkillViewSet, basename='employeeskill')
router.register('courses', views.CourseViewSet, basename='course')
router.register('course-modules', views.CourseModuleViewSet, basename='coursemodule')
router.register('enrollments', views.CourseEnrollmentViewSet, basename='enrollment')
router.register('learning-paths', views.LearningPathViewSet, basename='learningpath')
router.register('certifications', views.CertificationViewSet, basename='certification')
router.register('employee-certifications', views.EmployeeCertificationViewSet, basename='employeecert')
router.register('budgets', views.LearningBudgetViewSet, basename='budget')
router.register('expenses', views.LearningBudgetExpenseViewSet, basename='expense')
```

#### Full Endpoint Reference

| Method           | URL                                                  | Permission               | Description                          |
| ---------------- | ---------------------------------------------------- | ------------------------ | ------------------------------------ |
| `GET/POST`       | `/api/learning/skill-categories/`                    | IsHRAdmin                | Skill category CRUD                  |
| `GET/PUT/DELETE` | `/api/learning/skill-categories/{id}/`               | IsHRAdmin                |                                      |
| `GET`            | `/api/learning/skills/`                              | IsAuthenticated          | List skills (browseable by all)      |
| `POST`           | `/api/learning/skills/`                              | IsHRAdmin                | Create skill                         |
| `GET/PUT/DELETE` | `/api/learning/skills/{id}/`                         | IsHRAdmin                | Skill detail                         |
| `GET`            | `/api/learning/employee-skills/`                     | IsAuthenticated          | My skills (filtered to self)         |
| `GET`            | `/api/learning/employee-skills/team/`                | IsManager                | Team skills                          |
| `GET`            | `/api/learning/employee-skills/gaps/`                | IsAuthenticated          | My skill gaps with recommendations   |
| `POST`           | `/api/learning/employee-skills/`                     | IsAuthenticated          | Add skill (self-reported)            |
| `PUT/PATCH`      | `/api/learning/employee-skills/{id}/`                | IsOwnerOrManager         | Update skill level                   |
| `DELETE`         | `/api/learning/employee-skills/{id}/`                | IsOwner                  | Remove skill                         |
| `POST`           | `/api/learning/employee-skills/{id}/endorse/`        | IsManager                | Manager endorses employee skill      |
| `GET`            | `/api/learning/courses/`                             | IsAuthenticated          | List published courses               |
| `GET`            | `/api/learning/courses/recommended/`                 | IsAuthenticated          | AI-personalized recommendations      |
| `GET`            | `/api/learning/courses/mandatory/`                   | IsAuthenticated          | My mandatory courses                 |
| `POST`           | `/api/learning/courses/`                             | IsHRAdmin                | Create course                        |
| `GET`            | `/api/learning/courses/{id}/`                        | IsAuthenticated          | Course detail with enrollment status |
| `PUT/PATCH`      | `/api/learning/courses/{id}/`                        | IsHRAdmin                | Update course                        |
| `DELETE`         | `/api/learning/courses/{id}/`                        | IsHRAdmin                | Archive course (set status=archived) |
| `POST`           | `/api/learning/courses/{id}/publish/`                | IsHRAdmin                | Publish draft course                 |
| `GET/POST`       | `/api/learning/courses/{id}/modules/`                | IsHRAdminOrAuthenticated | Module list (GET) / create (POST)    |
| `GET/PUT/DELETE` | `/api/learning/course-modules/{id}/`                 | IsHRAdmin                | Module CRUD                          |
| `POST`           | `/api/learning/course-modules/{id}/complete/`        | IsAuthenticated          | Mark module completed                |
| `GET`            | `/api/learning/enrollments/`                         | IsHRAdmin                | All enrollments (org-wide)           |
| `GET`            | `/api/learning/enrollments/mine/`                    | IsAuthenticated          | My enrollments                       |
| `GET`            | `/api/learning/enrollments/team/`                    | IsManager                | Team enrollments                     |
| `POST`           | `/api/learning/enrollments/`                         | IsAuthenticated          | Self-enroll in a course              |
| `POST`           | `/api/learning/enrollments/enroll-employee/`         | IsManager                | Enroll employee (manager action)     |
| `GET/PATCH`      | `/api/learning/enrollments/{id}/`                    | IsOwnerOrHRAdmin         | Enrollment detail & update           |
| `POST`           | `/api/learning/enrollments/{id}/approve/`            | IsManager                | Approve pending enrollment           |
| `POST`           | `/api/learning/enrollments/{id}/drop/`               | IsOwner                  | Drop a course                        |
| `POST`           | `/api/learning/enrollments/{id}/rate/`               | IsOwner                  | Rate course on completion            |
| `GET`            | `/api/learning/learning-paths/`                      | IsAuthenticated          | List active learning paths           |
| `POST`           | `/api/learning/learning-paths/`                      | IsHRAdmin                | Create learning path                 |
| `GET/PUT/DELETE` | `/api/learning/learning-paths/{id}/`                 | IsHRAdmin                | Path detail                          |
| `POST`           | `/api/learning/learning-paths/{id}/enroll/`          | IsAuthenticated          | Self-enroll in path                  |
| `POST`           | `/api/learning/learning-paths/{id}/enroll-employee/` | IsManager                | Enroll employee in path              |
| `GET`            | `/api/learning/certifications/`                      | IsAuthenticated          | List certification types             |
| `POST`           | `/api/learning/certifications/`                      | IsHRAdmin                | Create certification type            |
| `GET/PUT/DELETE` | `/api/learning/certifications/{id}/`                 | IsHRAdmin                | Cert type CRUD                       |
| `GET`            | `/api/learning/employee-certifications/`             | IsAuthenticated          | My certifications                    |
| `GET`            | `/api/learning/employee-certifications/team/`        | IsManager                | Team certifications                  |
| `GET`            | `/api/learning/employee-certifications/expiring/`    | IsHRAdmin                | All certs expiring in 60 days        |
| `POST`           | `/api/learning/employee-certifications/`             | IsAuthenticated          | Add certification to profile         |
| `GET/PUT/DELETE` | `/api/learning/employee-certifications/{id}/`        | IsOwnerOrHRAdmin         | Cert CRUD                            |
| `GET`            | `/api/learning/budgets/`                             | IsHRAdmin                | All budgets                          |
| `GET`            | `/api/learning/budgets/mine/`                        | IsAuthenticated          | My budget + utilization              |
| `POST`           | `/api/learning/budgets/`                             | IsHRAdmin                | Create budget                        |
| `GET/PUT/DELETE` | `/api/learning/budgets/{id}/`                        | IsHRAdmin                | Budget CRUD                          |
| `GET`            | `/api/learning/expenses/`                            | IsHRAdmin                | All expenses                         |
| `GET`            | `/api/learning/expenses/mine/`                       | IsAuthenticated          | My expenses                          |
| `POST`           | `/api/learning/expenses/`                            | IsAuthenticated          | Submit expense                       |
| `GET/PATCH`      | `/api/learning/expenses/{id}/`                       | IsOwnerOrHRAdmin         | Expense detail                       |
| `POST`           | `/api/learning/expenses/{id}/approve/`               | IsManager                | Approve expense                      |
| `POST`           | `/api/learning/expenses/{id}/reject/`                | IsManager                | Reject expense                       |
| `GET`            | `/api/learning/analytics/`                           | IsHRAdmin                | Org-wide analytics                   |
| `GET`            | `/api/learning/analytics/team/`                      | IsManager                | My team analytics                    |
| `GET`            | `/api/learning/analytics/skill-coverage/`            | IsManager                | Team skill coverage map              |

#### View Implementation Notes

**`CourseViewSet.recommended()`** — Calls `utils.get_personalized_recommendations(request.user)`. Returns paginated `CourseListSerializer`.

**`CourseEnrollmentViewSet.create()` (self-enroll)**:

1. Check course is published and not archived
2. Check not already enrolled
3. If `course.requires_manager_approval=True`: create enrollment with `status='pending_approval'`, send notification to manager
4. Else: create with `status='enrolled'`, send `course_enrollment_confirmed` notification
5. If `course.cost_per_seat` and a budget exists for the employee: create a `LearningBudgetExpense` record in `pending` status

**`CourseModuleViewSet.complete()`**:

1. Find `CourseEnrollment` for `request.user` + `module.course`
2. Create `ModuleCompletion` (get_or_create for idempotency)
3. The post-save signal calls `enrollment.recalculate_progress()`
4. If enrollment becomes completed: send `course_completed` notification, check for learning path completion

**`EmployeeSkillViewSet.endorse()`**:

1. Only managers can endorse (check that endorser is employee's direct manager)
2. Set `endorsed_by=request.user`, `endorsed_at=now()`, `source='manager_assessed'`

---

### 9.6 Celery Tasks

File: `apps/learning/tasks.py`

```python
@shared_task
def check_certification_expiry():
    """
    Runs weekly on Monday at 7am.

    1. Find EmployeeCertifications expiring within renewal_notice_days
       that haven't had an expiry_notified_at set (or it was set > 30 days ago)
    2. Update status to 'expiring_soon'
    3. Send 'certification_expiring' notification to employee + their manager
    4. Set expiry_notified_at = now()

    Also: find certs with expiry_date < today and status != 'expired'
    → Update to 'expired', notify employee and HR admin with 'certification_expired'
    """

@shared_task
def send_learning_budget_alerts():
    """
    Runs on the 1st of each month.

    Find employees whose LearningBudget utilization_pct < 20% in Q4
    (last 3 months of fiscal year — use org.fiscal_year_start_month).
    Send 'learning_budget_low' notification encouraging them to use the budget.

    Also: employees who have 0% utilization with a non-zero budget
    by October → send a "you haven't used any of your learning budget" alert.
    """

@shared_task
def sync_course_search_vectors():
    """
    Runs nightly. Rebuilds SearchVectorField for all Course records
    that have been updated_at > last run timestamp.
    Uses SearchVector with weights: title(A), description(B), tags(C).
    """

@shared_task
def send_mandatory_course_reminders():
    """
    Runs weekly on Monday.

    Find CourseEnrollments where:
    - course.is_mandatory = True
    - status in ('enrolled', 'in_progress')
    - due_date is within 7 days

    Send reminder notification to employee.
    If due_date is past and status != 'completed': also notify manager.
    """

@shared_task
def auto_enroll_mandatory_courses():
    """
    Runs daily.

    For each Course where is_mandatory=True and status='published':
    - Find all active employees in the org who are NOT already enrolled
    - Create CourseEnrollment records for them (status='enrolled')
    - Send 'course_enrollment_confirmed' notifications

    Use chunked processing (100 employees at a time) to avoid memory issues.
    """
```

---

### 9.7 Frontend Pages & Components

#### Page Structure

```
src/app/(dashboard)/learning/
├ page.tsx                        # Learning dashboard (My Learning hub)
├ layout.tsx                      # Learning module layout with subnav
├ courses/
│   ├ page.tsx                    # Course catalog (browse all)
│   ├ new/page.tsx                # Create course (HR only)
│   └ [courseId]/
│       ├ page.tsx                # Course detail: syllabus, enroll button
│       └ edit/page.tsx           # Edit course (HR only)
├ my-learning/
│   ├ page.tsx                    # My enrollments (in progress, completed)
│   └ [enrollmentId]/page.tsx    # Enrollment detail with module checklist
├ paths/
│   ├ page.tsx                    # Learning paths catalog
│   └ [pathId]/page.tsx          # Path detail with course sequence
├ skills/
│   ├ page.tsx                    # My skills profile + gap analysis
│   ├ team/page.tsx              # Team skills map (manager view)
│   └ coverage/page.tsx         # Skill coverage heatmap (HR view)
├ certifications/
│   ├ page.tsx                    # My certifications
│   ├ team/page.tsx              # Team certifications (manager view)
│   └ new/page.tsx               # Add certification to profile
├ budget/
│   ├ page.tsx                    # My learning budget + expenses
│   ├ team/page.tsx              # Team budgets (manager view)
│   └ all/page.tsx              # Org budgets (HR view)
└ analytics/
    └ page.tsx                    # Learning analytics dashboard (HR)
```

#### Key Components

```
src/components/learning/
├ CourseCard.tsx                  # Course card for catalog grid
├ CourseStatusBadge.tsx           # Enrollment status badge
├ CourseDifficultyBadge.tsx       # Beginner/Intermediate/Advanced chip
├ CourseProgressBar.tsx           # Enrollment progress (0–100%)
├ EnrollButton.tsx                # Smart enroll CTA (handles approval flow)
├ ModuleList.tsx                  # Ordered list of modules with completion
├ ModuleCompletionToggle.tsx      # Checkbox to complete a module
├ LearningPathCard.tsx            # Path card for catalog
├ LearningPathProgress.tsx        # Step-by-step path progress indicator
├ SkillProfileCard.tsx            # Employee skill card with level badge
├ SkillLevelBadge.tsx             # 1–5 level badge with label
├ SkillGapCard.tsx                # Skill gap card with recommended courses
├ SkillsRadarChart.tsx            # Radar/spider chart of skill levels (Recharts)
├ TeamSkillHeatmap.tsx            # Color-coded skill coverage grid
├ CertificationCard.tsx           # Cert card with expiry indicator
├ CertificationStatusBadge.tsx    # Active/Expiring/Expired badge
├ BudgetUtilizationBar.tsx        # Budget remaining bar with amounts
├ ExpenseList.tsx                 # Table of budget expenses
├ SubmitExpenseDialog.tsx         # Expense submission form dialog
├ LearningAnalyticsDashboard.tsx  # Org analytics charts & tables
├ RecommendedCoursesCarousel.tsx  # Horizontal scroll of recommended courses
└ MandatoryCourseBanner.tsx       # Alert banner for overdue mandatory courses
```

#### Key Page Details

**`/learning/page.tsx` (My Learning Hub)**

- For all employees:
  - Top: mandatory course alerts (if any overdue)
  - "Continue Learning" section: in-progress enrollments with progress bars
  - "Recommended For You": `RecommendedCoursesCarousel` from `/api/learning/courses/recommended/`
  - My learning paths progress
  - My skill gaps summary
- For managers: + team completion metrics widget
- RSC prefetch with `HydrationBoundary` for fast first paint

**`/learning/courses/[courseId]/page.tsx` (Course Detail)**

- Left panel: thumbnail, metadata, skills taught, provider, cost
- Right panel: "Enroll" button (or progress + resume if enrolled), enrollment stats
- Below: module list (accordion style showing content per module)
- `EnrollButton` component handles all enrollment states:
  - Not enrolled → "Enroll Now"
  - Pending approval → "Awaiting Manager Approval" (disabled)
  - Enrolled/In Progress → "Continue Course" with progress %
  - Completed → "Completed ✓" + "Rate This Course"

**`/learning/my-learning/[enrollmentId]/page.tsx` (Enrollment Detail)**

- Header: course title, progress bar, status
- Body: ordered list of modules (`ModuleList`) with completion checkboxes
- Each module checkbox triggers `POST /api/learning/course-modules/{id}/complete/`
- Optimistic update: toggle checkbox immediately, revert on error
- On 100% completion: confetti animation, show rating dialog

**`/learning/skills/page.tsx` (My Skills Profile)**

- Skills radar chart (top-level view across all categories)
- Per-category accordion with skill cards showing current vs target level
- "Add Skill" button opens searchable skill selector
- "Skill Gaps" tab: shows gaps ranked by size with recommended courses
- AI skill gap badge (Phase 4 stub: "AI recommendations coming soon")

**`/learning/skills/team/page.tsx` (Team Skills — Manager)**

- `TeamSkillHeatmap` component: rows = employees, columns = skills, cells = level (color coded)
- Filters by skill category
- Click a cell to see skill detail + recommend a course

---

### 9.8 TanStack Query Hooks

File: `src/hooks/use-learning.ts`

```typescript
//  Skills
export function useSkillCategories() { ... }
export function useSkills(params?: SkillFilters) { ... }
export function useMySkills() { ... }
export function useTeamSkills(employeeId?: string) { ... }
export function useMySkillGaps() {
  return useQuery({
    queryKey: queryKeys.learning.mySkillGaps(),
    queryFn: () => api.get('/learning/employee-skills/gaps/'),
  })
}
export function useAddSkill() { ... }
export function useUpdateSkill() { ... }
export function useEndorseSkill() { ... }

//  Courses
export function useCourses(params?: CourseFilters) {
  return useQuery({
    queryKey: queryKeys.learning.courses(params),
    queryFn: () => api.get('/learning/courses/', { params }),
  })
}
export function useCourse(id: string) { ... }
export function useRecommendedCourses() {
  return useQuery({
    queryKey: queryKeys.learning.recommendedCourses(),
    queryFn: () => api.get('/learning/courses/recommended/'),
    staleTime: 5 * 60 * 1000,  // Recommendations change slowly
  })
}
export function useMandatoryCourses() { ... }
export function useCreateCourse() { ... }
export function useUpdateCourse() { ... }
export function usePublishCourse() { ... }

//  Enrollments
export function useMyEnrollments(params?: EnrollmentFilters) { ... }
export function useTeamEnrollments(params?: EnrollmentFilters) { ... }
export function useAllEnrollments(params?: EnrollmentFilters) { ... }  // HR
export function useEnrollment(id: string) { ... }
export function useSelfEnroll() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (courseId: string) =>
      api.post('/learning/enrollments/', { course: courseId }),
    onSuccess: (data, courseId) => {
      // Invalidate course detail (enrollment status changed) + my enrollments
      queryClient.invalidateQueries({ queryKey: queryKeys.learning.course(courseId) })
      queryClient.invalidateQueries({ queryKey: queryKeys.learning.myEnrollments() })
    },
  })
}
export function useCompleteModule() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (moduleId: string) =>
      api.post(`/learning/course-modules/${moduleId}/complete/`),
    onMutate: async (moduleId) => {
      // Optimistic update: mark module as complete immediately
      // Handled by updating local enrollment state
    },
    onSuccess: (data, moduleId) => {
      queryClient.invalidateQueries({
        queryKey: queryKeys.learning.enrollment(data.enrollment_id)
      })
      queryClient.invalidateQueries({ queryKey: queryKeys.learning.myEnrollments() })
    },
  })
}
export function useRateCourse() { ... }
export function useDropEnrollment() { ... }
export function useApproveEnrollment() { ... }

//  Learning Paths
export function useLearningPaths() { ... }
export function useLearningPath(id: string) { ... }
export function useEnrollInPath() { ... }

//  Certifications
export function useCertificationTypes() { ... }
export function useMyCertifications() { ... }
export function useTeamCertifications() { ... }
export function useExpiringCertifications() { ... }
export function useAddCertification() { ... }
export function useUpdateCertification() { ... }

//  Budget & Expenses
export function useMyBudget() { ... }
export function useTeamBudgets() { ... }
export function useAllBudgets() { ... }  // HR
export function useMyExpenses() { ... }
export function useSubmitExpense() { ... }
export function useApproveExpense() { ... }
export function useRejectExpense() { ... }

//  Analytics
export function useLearningAnalytics() { ... }
export function useTeamLearningAnalytics() { ... }
export function useSkillCoverageMap() { ... }
```

**Query Key Extensions** (add to `src/lib/query-keys.ts`):

```typescript
learning: {
  skillCategories: () => ['learning', 'skill-categories'] as const,
  skills: (filters?: object) => ['learning', 'skills', filters] as const,
  skill: (id: string) => ['learning', 'skills', id] as const,
  mySkills: () => ['learning', 'employee-skills', 'mine'] as const,
  teamSkills: (userId?: string) => ['learning', 'employee-skills', 'team', userId] as const,
  mySkillGaps: () => ['learning', 'employee-skills', 'gaps'] as const,
  courses: (filters?: object) => ['learning', 'courses', filters] as const,
  course: (id: string) => ['learning', 'courses', id] as const,
  recommendedCourses: () => ['learning', 'courses', 'recommended'] as const,
  mandatoryCourses: () => ['learning', 'courses', 'mandatory'] as const,
  myEnrollments: (filters?: object) => ['learning', 'enrollments', 'mine', filters] as const,
  teamEnrollments: (filters?: object) => ['learning', 'enrollments', 'team', filters] as const,
  enrollment: (id: string) => ['learning', 'enrollments', id] as const,
  learningPaths: () => ['learning', 'paths'] as const,
  learningPath: (id: string) => ['learning', 'paths', id] as const,
  certTypes: () => ['learning', 'certifications'] as const,
  myCerts: () => ['learning', 'employee-certifications', 'mine'] as const,
  teamCerts: () => ['learning', 'employee-certifications', 'team'] as const,
  expiringCerts: () => ['learning', 'employee-certifications', 'expiring'] as const,
  myBudget: () => ['learning', 'budgets', 'mine'] as const,
  myExpenses: () => ['learning', 'expenses', 'mine'] as const,
  analytics: () => ['learning', 'analytics'] as const,
  teamAnalytics: () => ['learning', 'analytics', 'team'] as const,
  skillCoverage: () => ['learning', 'analytics', 'skill-coverage'] as const,
},
```

---

## Cross-Cutting Concerns

### Notification Types to Add

In `apps/notifications/models.py`, extend the `type` field choices (maintain backward compatibility — append only):

```python
# Add to existing NOTIFICATION_TYPE_CHOICES:

# Performance
('review_cycle_started', 'Review Cycle Started'),
('review_submitted', 'Team Member Submitted Review'),
('review_request_received', 'Peer Review Request Received'),
('review_completed', 'Performance Review Completed'),
('goal_update_due', 'Goal Update Due'),
('pip_milestone_due', 'PIP Milestone Due'),
('pip_milestone_overdue', 'PIP Milestone Overdue'),
('kudos_received', 'Kudos Received'),
('calibration_session_ready', 'Calibration Session Ready'),

# Learning
('course_enrollment_confirmed', 'Course Enrollment Confirmed'),
('course_enrollment_approved', 'Course Enrollment Approved'),
('course_completed', 'Course Completed'),
('certification_expiring', 'Certification Expiring Soon'),
('certification_expired', 'Certification Expired'),
('learning_path_completed', 'Learning Path Completed'),
('learning_budget_low', 'Learning Budget Low'),
('expense_approved', 'Learning Expense Approved'),
('expense_rejected', 'Learning Expense Rejected'),
```

Generate a migration for this change: `python manage.py makemigrations notifications`.

---

### TypeScript Types

Add to `src/lib/api/types.ts`. Key additions:

```typescript
//  Performance

export type CompetencyFramework = {
  id: string;
  name: string;
  description: string;
  applicable_job_families: string[];
  is_default: boolean;
  is_active: boolean;
  competency_count: number;
  created_at: string;
};

export type LevelDescriptor = {
  level: 1 | 2 | 3 | 4 | 5;
  label: string;
  description: string;
};

export type Competency = {
  id: string;
  name: string;
  description: string;
  level_descriptors: LevelDescriptor[];
  weight: number;
  order: number;
  is_active: boolean;
};

export type CycleStatus =
  | "draft"
  | "self_review"
  | "manager_review"
  | "peer_review"
  | "calibration"
  | "results_shared"
  | "completed"
  | "cancelled";

export type ReviewCycle = {
  id: string;
  name: string;
  cycle_type: "annual" | "semi_annual" | "quarterly" | "custom";
  status: CycleStatus;
  framework_name: string | null;
  cycle_start: string;
  cycle_end: string;
  self_review_deadline: string;
  manager_review_deadline: string;
  peer_review_deadline: string | null;
  calibration_deadline: string | null;
  include_self_review: boolean;
  include_peer_review: boolean;
  include_skip_level_review: boolean;
  peer_review_count: number;
  include_goals: boolean;
  include_competencies: boolean;
  share_manager_ratings: boolean;
  share_peer_ratings: boolean;
  participant_count: number;
  created_at: string;
};

export type ReviewStatus =
  | "not_started"
  | "self_in_progress"
  | "self_submitted"
  | "manager_in_progress"
  | "manager_submitted"
  | "peer_pending"
  | "calibrated"
  | "results_shared"
  | "acknowledged";

export type OverallRating = 1 | 2 | 3 | 4 | 5;

export type PerformanceReview = {
  id: string;
  cycle_name: string;
  employee_detail: UserListItem;
  manager_detail: UserListItem | null;
  status: ReviewStatus;
  self_overall_rating: OverallRating | null;
  manager_overall_rating: OverallRating | null;
  calibrated_rating: OverallRating | null;
  final_rating: OverallRating | null;
  promotion_recommended: boolean;
  recommended_salary_change_pct: string | null;
  acknowledged_at: string | null;
  created_at: string;
};

export type SectionType = "self" | "manager" | "peer" | "skip_level";

export type ReviewSection = {
  id: string;
  section_type: SectionType;
  reviewer_name: string | null;
  is_submitted: boolean;
  submitted_at: string | null;
  strengths: string;
  development_areas: string;
  overall_comments: string;
  career_aspirations: string;
  competency_ratings: CompetencyRating[];
};

export type CompetencyRating = {
  id: string;
  competency: string;
  rating: 1 | 2 | 3 | 4 | 5;
  evidence: string;
};

export type GoalStatus =
  | "draft"
  | "active"
  | "on_track"
  | "at_risk"
  | "behind"
  | "completed"
  | "cancelled";

export type Goal = {
  id: string;
  title: string;
  description: string;
  goal_type: "individual" | "department" | "organization";
  status: GoalStatus;
  visibility: "private" | "team" | "organization";
  progress: string;
  weight: string;
  start_date: string;
  due_date: string;
  completed_date: string | null;
  employee_detail: UserListItem;
  key_result_count: number;
  cycle: string | null;
  parent_goal: string | null;
};

export type KeyResult = {
  id: string;
  title: string;
  kr_type: "percentage" | "numeric" | "binary" | "currency";
  target_value: string;
  current_value: string;
  unit: string;
  weight: string;
  progress: string;
  is_active: boolean;
};

export type ContinuousFeedback = {
  id: string;
  giver_detail: UserListItem;
  receiver_detail: UserListItem;
  feedback_type: "recognition" | "developmental" | "coaching";
  message: string;
  related_value: string;
  is_public: boolean;
  linked_goal: string | null;
  created_at: string;
};

export type PIPStatus =
  | "draft"
  | "active"
  | "extended"
  | "completed_successfully"
  | "completed_unsuccessfully"
  | "cancelled";

export type PIP = {
  id: string;
  employee_detail: UserListItem;
  title: string;
  status: PIPStatus;
  start_date: string;
  end_date: string;
  reason: string;
  improvement_objectives: string;
  milestone_count: number;
  met_milestones: number;
  is_overdue: boolean;
};

//  Learning

export type SkillLevel = 1 | 2 | 3 | 4 | 5;

export type Skill = {
  id: string;
  name: string;
  description: string;
  category_name: string | null;
  is_active: boolean;
};

export type EmployeeSkill = {
  id: string;
  skill: string;
  skill_detail: Skill;
  current_level: SkillLevel;
  target_level: SkillLevel | null;
  source:
    | "self_reported"
    | "manager_assessed"
    | "course_completed"
    | "certification";
  notes: string;
  skill_gap: number;
  endorsed_by_name: string | null;
  endorsed_at: string | null;
  last_assessed_at: string;
};

export type CourseType =
  | "internal"
  | "external"
  | "blended"
  | "in_person"
  | "webinar";
export type CourseStatus = "draft" | "published" | "archived";

export type Course = {
  id: string;
  title: string;
  slug: string;
  course_type: CourseType;
  status: CourseStatus;
  difficulty: "beginner" | "intermediate" | "advanced";
  thumbnail_url: string;
  external_url: string;
  duration_hours: string | null;
  skills_taught_names: string[];
  provider_name: string;
  cost_per_seat: string | null;
  enrollment_count: number;
  completion_rate: string;
  is_enrolled: boolean;
  is_mandatory: boolean;
  requires_manager_approval: boolean;
  tags: string[];
};

export type EnrollmentStatus =
  | "pending_approval"
  | "enrolled"
  | "in_progress"
  | "completed"
  | "dropped"
  | "failed";

export type CourseEnrollment = {
  id: string;
  course: string;
  course_title: string;
  course_thumbnail: string;
  employee_detail: UserListItem;
  status: EnrollmentStatus;
  progress_pct: string;
  enrolled_at: string;
  due_date: string | null;
  completed_at: string | null;
};

export type EmployeeCertification = {
  id: string;
  certification_detail: { name: string; issuing_body: string };
  employee_detail: UserListItem;
  status: "active" | "expired" | "expiring_soon" | "revoked" | "in_progress";
  issued_date: string;
  expiry_date: string | null;
  days_until_expiry: number | null;
  certificate_url: string;
};

export type LearningBudget = {
  id: string;
  scope: "employee" | "department";
  year: number;
  employee_detail: UserListItem | null;
  total_amount: string;
  spent_amount: string;
  remaining_amount: string;
  utilization_pct: string;
  currency: string;
};
```

---

### Navigation & Layout Updates

**`src/components/layout/Sidebar.tsx`** — Add two new nav items to the dashboard sidebar:

```typescript
// Performance nav item
{
  label: 'Performance',
  href: '/performance',
  icon: TrendingUp,
  badge: pendingReviewsCount,  // From useMyReview() — shows if action needed
  children: [
    { label: 'Overview', href: '/performance' },
    { label: 'My Review', href: '/performance/reviews' },
    { label: 'Goals', href: '/performance/goals' },
    { label: 'Feedback & Kudos', href: '/performance/feedback' },
    // Manager/HR only:
    { label: 'Team Reviews', href: '/performance/reviews/team', roles: ['manager', 'hr_admin', 'super_admin'] },
    { label: 'Review Cycles', href: '/performance/cycles', roles: ['hr_admin', 'super_admin'] },
    { label: 'PIPs', href: '/performance/pips', roles: ['manager', 'hr_admin', 'super_admin'] },
  ]
},
// Learning nav item
{
  label: 'Learning',
  href: '/learning',
  icon: GraduationCap,
  badge: mandatoryCoursesDueCount,  // From useMandatoryCourses()
  children: [
    { label: 'My Learning', href: '/learning/my-learning' },
    { label: 'Course Catalog', href: '/learning/courses' },
    { label: 'Learning Paths', href: '/learning/paths' },
    { label: 'My Skills', href: '/learning/skills' },
    { label: 'Certifications', href: '/learning/certifications' },
    { label: 'My Budget', href: '/learning/budget' },
    // HR only:
    { label: 'Analytics', href: '/learning/analytics', roles: ['hr_admin', 'super_admin'] },
  ]
},
```

**`src/app/(dashboard)/layout.tsx`** — The dashboard module sub-navigation (`/performance/*` and `/learning/*`) should use a sticky top tab bar within the module layout files.

---

## Database Migration Strategy

### Migration Sequence

Both apps need their migrations run in a single deployment step to avoid cross-app FK issues.

```bash
# Generate migrations
python manage.py makemigrations performance
python manage.py makemigrations learning
python manage.py makemigrations notifications  # For new notification types

# Apply in order (FK dependencies respected automatically by Django)
python manage.py migrate
```

### Critical Indexes to Verify Post-Migration

Run `EXPLAIN ANALYZE` on these queries in Supabase dashboard to confirm index usage:

```sql
-- Performance: most common HR dashboard query
SELECT * FROM performance_performancereview
WHERE organization_id = $1 AND status = $2;

-- Performance: employee self-view
SELECT * FROM performance_goal
WHERE organization_id = $1 AND employee_id = $2 AND status = ANY($3);

-- Learning: enrollment status check
SELECT * FROM learning_courseenrollment
WHERE organization_id = $1 AND employee_id = $2 AND status = ANY($3);

-- Learning: expiry check
SELECT * FROM learning_employeecertification
WHERE expiry_date <= $1 AND status != 'expired';
```

### RLS Policies to Create in Supabase Dashboard

**Performance tables (read-only for Supabase client):**

```sql
-- Allow employees to read their own reviews
CREATE POLICY "perf_reviews_own_read" ON performance_performancereview
  FOR SELECT TO authenticated
  USING (
    organization_id = (auth.jwt() ->> 'organization_id')::uuid
    AND employee_id = auth.uid()::uuid
  );

-- Allow employees to see public kudos
CREATE POLICY "kudos_public_read" ON performance_continuousfeedback
  FOR SELECT TO authenticated
  USING (
    organization_id = (auth.jwt() ->> 'organization_id')::uuid
    AND (is_public = true OR giver_id = auth.uid()::uuid OR receiver_id = auth.uid()::uuid)
  );

-- Realtime subscription for kudos feed
-- (Supabase Realtime uses the SELECT RLS policy — kudos_public_read covers it)

-- Block ALL writes from Supabase client (write discipline rule)
-- (Absence of INSERT/UPDATE/DELETE policies blocks writes for 'authenticated' role)
```

---

## Testing Plan

### Backend Tests

File structure:

```
apps/performance/tests/
├ test_models.py          # Unit tests for model methods (recalculate_progress, final_rating, etc.)
├ test_serializers.py     # Serializer validation (competency descriptors, date ordering, etc.)
├ test_views.py           # API endpoint tests (all CRUD + custom actions)
├ test_tasks.py           # Celery task tests with mocked time
├ test_permissions.py     # Cross-org isolation, role enforcement
└ factories.py            # factory_boy factories for all new models

apps/learning/tests/
├ test_models.py
├ test_serializers.py
├ test_views.py
├ test_tasks.py
├ test_permissions.py
└ factories.py
```

#### Critical Test Cases

**Multi-Tenant Isolation (highest priority):**

```python
# For EVERY new endpoint, verify:
def test_employee_cannot_see_other_org_reviews():
    # Create review in org A
    # Authenticate as user in org B
    # GET /api/performance/reviews/{review_from_org_A_id}/
    # Assert 404 (not 403, so we don't reveal existence)

def test_manager_cannot_approve_enrollment_from_other_org():
    # Enroll employee from org A
    # Authenticate as manager from org B
    # POST /api/learning/enrollments/{id}/approve/
    # Assert 404
```

**Business Logic:**

```python
def test_goal_progress_recalculates_from_key_results():
    goal = GoalFactory(employee=user)
    kr1 = KeyResultFactory(goal=goal, target_value=100, current_value=50)  # 50%
    kr2 = KeyResultFactory(goal=goal, target_value=10, current_value=10)   # 100%
    # Average progress = 75%
    GoalUpdate.objects.create(goal=goal, key_result=kr1, ...)  # signal fires
    goal.refresh_from_db()
    assert goal.progress == 75

def test_course_completion_awards_skills():
    enrollment = CourseEnrollmentFactory(course=course_with_skills)
    # Complete all required modules
    for module in course.modules.filter(is_required=True):
        ModuleCompletion.objects.create(enrollment=enrollment, module=module)
    enrollment.refresh_from_db()
    assert enrollment.status == 'completed'
    assert EmployeeSkill.objects.filter(employee=enrollment.employee).exists()

def test_review_section_peer_anonymization():
    # When cycle.share_peer_ratings = False
    # GET /api/performance/reviews/{id}/
    # Peer section reviewer_name should be "Anonymous Peer"

def test_only_one_default_competency_framework_per_org():
    CompetencyFrameworkFactory(organization=org, is_default=True)
    # Attempting to create another default framework in same org should fail validation
    with pytest.raises(ValidationError):
        CompetencyFramework(organization=org, is_default=True).full_clean()

def test_certification_status_auto_updates_on_save():
    cert = EmployeeCertificationFactory(expiry_date=date.today() - timedelta(days=1))
    assert cert.status == 'expired'
    cert = EmployeeCertificationFactory(expiry_date=date.today() + timedelta(days=30))
    assert cert.status == 'expiring_soon'
```

**Celery Task Tests:**

```python
def test_check_certification_expiry_sends_notifications():
    # Create cert expiring in 5 days (within renewal_notice_days=60)
    with freeze_time("2025-01-01"):
        cert = EmployeeCertificationFactory(expiry_date=date(2025, 1, 6))
    check_certification_expiry()
    assert Notification.objects.filter(
        recipient=cert.employee,
        type='certification_expiring'
    ).exists()

def test_auto_advance_cycle_phase():
    cycle = ReviewCycleFactory(
        status='self_review',
        self_review_deadline=timezone.now() - timedelta(hours=1)
    )
    auto_advance_review_cycle_phases()
    cycle.refresh_from_db()
    assert cycle.status == 'manager_review'
```

### Frontend Tests

```
src/components/performance/
├ CompetencyRatingGrid.test.tsx   # Renders all competencies, fires onChange
├ GoalCard.test.tsx               # Shows correct status color, progress
├ KudosFeed.test.tsx              # Renders feed, realtime subscription

src/components/learning/
├ CourseCard.test.tsx             # Enrolled state, completion state
├ ModuleList.test.tsx             # Optimistic toggle, revert on error
├ SkillGapCard.test.tsx           # Renders gap, links to courses
```

### E2E Tests (Playwright — critical flows)

Add to existing Playwright suite:

```typescript
// Performance flows
test("employee completes self-review", async ({ page }) => {
  // Login as employee
  // Navigate to /performance/reviews/mine
  // Fill all competency ratings
  // Write strengths and development areas
  // Submit self-review
  // Assert status changes to 'self_submitted'
});

test("manager completes team member review", async ({ page }) => {
  // Login as manager
  // Navigate to /performance/reviews/team
  // Open employee's review
  // Fill manager assessment
  // Submit
  // Assert employee notified
});

test("employee gives kudos and it appears in feed", async ({
  page,
  context,
}) => {
  // Login as employee A
  // Give kudos to employee B
  // In parallel page (employee B), verify kudos appears in realtime feed
});

// Learning flows
test("employee self-enrolls and completes a course", async ({ page }) => {
  // Browse course catalog
  // Click Enroll on a course
  // Navigate to My Learning
  // Complete each module
  // Assert completion and rating dialog appears
});

test("certification expiry alert appears in notifications", async ({
  page,
}) => {
  // Seed cert expiring in 10 days
  // Run check_certification_expiry task
  // Login as employee
  // Assert notification bell shows expiry alert
});
```

---

## Implementation Week-by-Week Schedule

### Week 1 — Backend: Performance Management Core

**Days 1–2: Data Layer**

- Create `apps/performance/` app scaffold
- Write all performance models (`CompetencyFramework`, `Competency`, `ReviewCycle`, `ReviewParticipant`, `PerformanceReview`, `ReviewSection`, `CompetencyRating`, `Goal`, `KeyResult`, `GoalUpdate`)
- Write `0001_initial.py` migration
- Register models in `admin.py`

**Days 3–4: API Layer (Performance)**

- Write all serializers for performance models
- Write `views.py` with all ViewSets
- Wire up `urls.py` and register in `config/urls.py`
- Write `utils.py` (score calculation, phase advancement)
- Write `signals.py` (GoalUpdate → recalculate_progress)

**Day 5: PIP + Calibration + Tasks**

- Write `PIP`, `PIPMilestone`, `CalibrationSession` models + migrations
- Write serializers and views for PIP/calibration
- Write Celery tasks (`send_review_reminders`, `auto_advance_review_cycle_phases`, `check_pip_milestones`, `send_goal_update_reminders`)
- Register tasks in Celery Beat schedule
- Write backend tests (models + serializers + critical endpoint tests)

---

### Week 2 — Backend: Learning & Development

**Days 1–2: Data Layer**

- Create `apps/learning/` app scaffold
- Write all learning models (`SkillCategory`, `Skill`, `EmployeeSkill`, `Course`, `CourseModule`, `CourseEnrollment`, `ModuleCompletion`, `LearningPath`, `LearningPathCourse`, `LearningPathEnrollment`, `Certification`, `EmployeeCertification`, `LearningBudget`, `LearningBudgetExpense`)
- Write `0001_initial.py` migration
- Register models in `admin.py`

**Days 3–4: API Layer (Learning)**

- Write all serializers for learning models
- Write `views.py` with all ViewSets (pay special attention to `CourseEnrollmentViewSet` and `CourseModuleViewSet.complete()`)
- Wire up `urls.py`
- Write `utils.py` (`get_skill_gaps_for_employee`, `get_personalized_recommendations`, `calculate_team_skill_coverage`)
- Write `signals.py` (`ModuleCompletion` → `recalculate_progress`, course completion → `_award_skills`)

**Day 5: Tasks + Notifications + Tests**

- Write Celery tasks (`check_certification_expiry`, `send_learning_budget_alerts`, `sync_course_search_vectors`, `send_mandatory_course_reminders`, `auto_enroll_mandatory_courses`)
- Extend `Notification.type` choices + migration
- Write backend tests for learning module
- Write full test factories for all new models

---

### Week 3 — Frontend: Performance Module

**Days 1–2: Foundation**

- Add performance query keys to `query-keys.ts`
- Add all performance TypeScript types to `api/types.ts`
- Write `src/hooks/use-performance.ts` with all hooks
- Create `src/app/(dashboard)/performance/layout.tsx` with subnav

**Days 3–4: Core Pages**

- Build `performance/page.tsx` (dashboard — 3 role-based views)
- Build `performance/cycles/` pages (list, create, detail, participants)
- Build `performance/reviews/` pages (mine, team, detail)
- Build `performance/reviews/[id]/self/page.tsx` (self-review form)
- Build `performance/reviews/[id]/manager/page.tsx` (manager review form)

**Day 5: Goals + Feedback + PIP**

- Build `performance/goals/` pages (list, create, detail, team)
- Build `performance/feedback/` pages (my feedback, kudos feed with realtime)
- Build `GiveKudosDialog` component
- Build `performance/pips/` pages (list, create, detail)
- Add sidebar nav items for Performance
- Write component tests

---

### Week 4 — Frontend: Learning Module + Integration

**Days 1–2: Learning Foundation + Courses**

- Add learning query keys and TypeScript types
- Write `src/hooks/use-learning.ts`
- Create `src/app/(dashboard)/learning/layout.tsx`
- Build `learning/page.tsx` (My Learning Hub)
- Build `learning/courses/` pages (catalog, detail, create)
- Build `EnrollButton` component with all enrollment states
- Build `learning/my-learning/` pages (enrollment list, enrollment detail with module checklist)

**Days 3–4: Skills, Paths, Certifications, Budget**

- Build `learning/skills/` pages (my skills, team skills, coverage)
- Build `SkillsRadarChart` and `TeamSkillHeatmap` components
- Build `learning/paths/` pages (catalog, detail)
- Build `learning/certifications/` pages (mine, team)
- Build `learning/budget/` pages (my budget, expense submission)

**Day 5: Polish, E2E Tests, Supabase RLS**

- Write Playwright E2E tests for critical flows
- Create Supabase RLS policies for new tables in Supabase dashboard
- Cross-browser testing
- Performance profiling (API response times, bundle size check)
- Fix any review feedback from internal review
- Deploy and smoke test on Railway staging environment

---

## Key Architectural Decisions & Rationale

| Decision                             | Choice                                                  | Rationale                                                                                             |
| ------------------------------------ | ------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| **Goal progress storage**            | Stored in DB, recalculated on update                    | Avoids expensive aggregation queries on list views; acceptable staleness since updates are infrequent |
| **Peer review anonymization**        | Handled in serializer `get_reviewer_name()`             | No separate anonymized model needed; policy-driven at the API layer                                   |
| **Skill embedding field**            | `JSONField` now, pgvector later                         | Schema in place from day one; Phase 4 migration to `vector(1536)` is a single `ALTER TABLE`           |
| **Module completion signal**         | Django signal (not view logic)                          | Decoupled from the HTTP request; works when progress is bulk-updated by admin                         |
| **Review phase advancement**         | Both manual (API action) and automatic (Celery)         | HR can manually advance stuck cycles; automation handles the happy path                               |
| **Kudos realtime**                   | Supabase Realtime on `continuous_feedback` table        | Consistent with existing realtime pattern (leave calendar) from Phase 1; no new infrastructure        |
| **Course search**                    | Reuse `SearchVectorField` pattern from `Employee`/`Job` | Already proven in codebase; Phase 4 AI search can be layered on top                                   |
| **Budget expense workflow**          | Separate approval step                                  | Matches existing leave approval pattern; HR/managers already understand the flow                      |
| **LearningPathCourse through model** | Explicit through model (not `ManyToManyField` auto)     | Required for ordering + `is_required` flag per-course within path                                     |
| **EmployeeCertification status**     | Auto-calculated in `save()`                             | Keeps status in sync without separate Celery task needing to update every record                      |

---

_This plan covers every layer of the stack — models, business logic, serializers, endpoints, background tasks, realtime subscriptions, TypeScript types, frontend pages, components, and hooks. Follow the week-by-week schedule and the implementation sequence within each day to keep interdependencies clean. Phase 4 (Analytics & AI) is the natural next step, with the pgvector embedding field already stubbed in `Skill` and the `compute_pip_risk_score()` utility already scaffolded for the predictive attrition feature._
