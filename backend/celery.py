# backend/celery.py
"""Celery application configuration for SCGV project.

- Uses the same Docker image as the Django backend (built from docker/backend/Dockerfile).
- Broker & result backend are the Redis instance defined in docker‑compose (`redis://:${REDIS_PASSWORD}@redis:6379/0`).
- Autodiscover tasks from any installed app (`backend.apps.*`).
- Provides a placeholder beat schedule (e.g., materialised view refresh, photo purge).
"""

import os
from celery import Celery
from celery.schedules import crontab

# Django settings module must be set before importing Celery.
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

app = Celery('scgv')

# Load configuration from Django settings (`CELERY_` prefix).
app.config_from_object('django.conf:settings', namespace='CELERY')

# Auto‑discover tasks in all registered Django apps.
app.autodiscover_tasks(lambda: [n.name for n in os.getenv('DJANGO_INSTALLED_APPS', '').split()])

# Example beat schedule – replace with real tasks later.
app.conf.beat_schedule = {
    # "refresh-materialised-views": {
    #     "task": "backend.apps.reportes.tasks.refresh_materialised_views",
    #     "schedule": crontab(minute='*/5'),  # every 5 minutes
    # },
    # "purge-photos": {
    #     "task": "backend.apps.photos.tasks.purge_old_photos",
    #     "schedule": crontab(hour='*/6'),  # every 6 hours
    # },
}

# Optional: set default queue, task routing, etc.
app.conf.task_default_queue = 'default'
app.conf.task_queues = {
    'default': {
        'exchange': 'default',
        'routing_key': 'default',
    },
}

# Ensure Celery logs are visible in Docker logs.
app.conf.worker_hijack_root_logger = False
