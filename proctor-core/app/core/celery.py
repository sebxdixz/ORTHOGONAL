"""Celery configuration for background tasks."""

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings


# Create Celery app
celery_app = Celery(
    "proctor",
    broker=getattr(settings, 'redis_url', 'redis://localhost:6379/0'),
    backend=getattr(settings, 'redis_url', 'redis://localhost:6379/0'),
)

# Configuration
celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # 1 hour max per task
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
)

# Beat schedule (cron jobs)
celery_app.conf.beat_schedule = {
    'monthly-close-all-tenants': {
        'task': 'app.tasks.monthly_close.generate_monthly_close_all',
        'schedule': crontab(hour=6, minute=0, day_of_month=1),
        'options': {'queue': 'reports'},
    },
}

# Task routing
celery_app.conf.task_routes = {
    'app.tasks.monthly_close.*': {'queue': 'reports'},
}

# Auto-discover tasks
celery_app.autodiscover_tasks(['app.tasks'])
