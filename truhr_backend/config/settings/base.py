from pathlib import Path

from decouple import config

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = config("DJANGO_SECRET_KEY", default="insecure-dev-key-change-in-production")

# Supabase Configuration
SUPABASE_URL = config("SUPABASE_URL", default="")
SUPABASE_JWT_SECRET = config("SUPABASE_JWT_SECRET", default="")
SUPABASE_SERVICE_ROLE_KEY = config("SUPABASE_SERVICE_ROLE_KEY", default="")
INTERNAL_API_KEY = config("INTERNAL_API_KEY", default="")

# Application definition
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "corsheaders",
    "django_filters",
    "django_celery_beat",
    "mptt",
    "django_extensions",
]

LOCAL_APPS = [
    "apps.organizations",
    "apps.accounts",
    "apps.employees",
    "apps.departments",
    "apps.leave",
    "apps.notifications",
    "apps.onboarding",
    "apps.recruitment",
    "apps.payroll",
    "apps.performance",
    "apps.learning",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

AUTH_USER_MODEL = "accounts.User"

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.middleware.SupabaseAuthMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Database - Supabase PostgreSQL via DATABASE_URL
import dj_database_url

DATABASES = {
    "default": dj_database_url.config(
        default="sqlite:///db.sqlite3",
        conn_max_age=600,
        conn_health_checks=True,
    )
}

# Password validation (minimal since auth is via Supabase)
AUTH_PASSWORD_VALIDATORS = []

# Internationalization
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# Static files
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Django REST Framework
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "core.authentication.SupabaseTokenAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "core.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "EXCEPTION_HANDLER": "core.exceptions.custom_exception_handler",
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "100/hour",
        "user": "1000/hour",
    },
}

# Celery Configuration
CELERY_BROKER_URL = config("REDIS_URL", default="redis://localhost:6379/0")
CELERY_RESULT_BACKEND = config("REDIS_URL", default="redis://localhost:6379/0")
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = "UTC"
CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"

# Celery Beat scheduled tasks
CELERY_BEAT_SCHEDULE = {
    "accrue-monthly-leave-balances": {
        "task": "apps.leave.tasks.accrue_leave_balances",
        "schedule": __import__("celery.schedules", fromlist=["crontab"]).crontab(
            hour=1, minute=0, day_of_month=1
        ),
        "options": {"queue": "default"},
    },
    "accrue-biweekly-leave-balances": {
        "task": "apps.leave.tasks.accrue_biweekly_leave_balances",
        "schedule": __import__("celery.schedules", fromlist=["crontab"]).crontab(
            hour=1, minute=0, day_of_week="1,3"  # Every other Monday/Wednesday
        ),
        "options": {"queue": "default"},
    },
    "initialize-annual-leave-balances": {
        "task": "apps.leave.tasks.initialize_annual_leave_balances",
        "schedule": __import__("celery.schedules", fromlist=["crontab"]).crontab(
            hour=0, minute=30, day_of_month=1, month_of_year=1
        ),
        "options": {"queue": "default"},
    },
    "check-document-expiry-alerts": {
        "task": "apps.leave.tasks.check_document_expiry_alerts",
        "schedule": __import__("celery.schedules", fromlist=["crontab"]).crontab(
            hour=8, minute=0
        ),
        "options": {"queue": "default"},
    },
    # Onboarding tasks
    "send-onboarding-task-reminders": {
        "task": "apps.onboarding.tasks.send_onboarding_task_reminders",
        "schedule": __import__("celery.schedules", fromlist=["crontab"]).crontab(
            hour=7, minute=0
        ),
        "options": {"queue": "default"},
    },
    "auto-start-onboarding-workflows": {
        "task": "apps.onboarding.tasks.auto_start_onboarding_workflows",
        "schedule": __import__("celery.schedules", fromlist=["crontab"]).crontab(
            hour=0, minute=15
        ),
        "options": {"queue": "default"},
    },
    # Recruitment tasks
    "send-interview-reminders": {
        "task": "apps.recruitment.tasks.send_interview_reminders",
        "schedule": __import__("celery.schedules", fromlist=["crontab"]).crontab(
            hour=7, minute=30
        ),
        "options": {"queue": "default"},
    },
    "expire-offer-letters": {
        "task": "apps.recruitment.tasks.expire_offer_letters",
        "schedule": __import__("celery.schedules", fromlist=["crontab"]).crontab(
            hour=0, minute=30
        ),
        "options": {"queue": "default"},
    },
    "close-filled-jobs": {
        "task": "apps.recruitment.tasks.close_filled_jobs",
        "schedule": __import__("celery.schedules", fromlist=["crontab"]).crontab(
            hour=1, minute=30
        ),
        "options": {"queue": "default"},
    },
    # Payroll tasks
    "auto-create-payroll-runs": {
        "task": "apps.payroll.tasks.auto_create_payroll_runs",
        "schedule": __import__("celery.schedules", fromlist=["crontab"]).crontab(
            hour=6, minute=0
        ),
        "options": {"queue": "default"},
    },
    "send-payslip-notifications": {
        "task": "apps.payroll.tasks.send_payslip_notifications",
        "schedule": __import__("celery.schedules", fromlist=["crontab"]).crontab(
            hour=9, minute=0
        ),
        "options": {"queue": "default"},
    },
    # Performance tasks
    "send-review-reminders": {
        "task": "apps.performance.tasks.send_review_reminders",
        "schedule": __import__("celery.schedules", fromlist=["crontab"]).crontab(
            hour=8, minute=0
        ),
        "options": {"queue": "default"},
    },
    "auto-close-review-cycles": {
        "task": "apps.performance.tasks.auto_close_review_cycles",
        "schedule": __import__("celery.schedules", fromlist=["crontab"]).crontab(
            hour=0, minute=30
        ),
        "options": {"queue": "default"},
    },
    "check-pip-milestones": {
        "task": "apps.performance.tasks.check_pip_milestones",
        "schedule": __import__("celery.schedules", fromlist=["crontab"]).crontab(
            hour=9, minute=0
        ),
        "options": {"queue": "default"},
    },
    # Learning tasks
    "check-certification-expiry": {
        "task": "apps.learning.tasks.check_certification_expiry",
        "schedule": __import__("celery.schedules", fromlist=["crontab"]).crontab(
            hour=7, minute=0, day_of_week=1
        ),
        "options": {"queue": "default"},
    },
    "send-learning-budget-alerts": {
        "task": "apps.learning.tasks.send_learning_budget_alerts",
        "schedule": __import__("celery.schedules", fromlist=["crontab"]).crontab(
            hour=9, minute=0, day_of_month=1
        ),
        "options": {"queue": "default"},
    },
}

# Cache
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": config("REDIS_URL", default="redis://localhost:6379/1"),
    }
}

# Email (Resend)
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = "smtp.resend.com"
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = "resend"
EMAIL_HOST_PASSWORD = config("RESEND_API_KEY", default="")
DEFAULT_FROM_EMAIL = config("DEFAULT_FROM_EMAIL", default="noreply@truhr.app")

# Logging
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "{levelname} {asctime} {module} {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "apps": {
            "handlers": ["console"],
            "level": "DEBUG",
            "propagate": False,
        },
    },
}
