"""
Celery configuration for SCGV.
Configures Celery with Redis broker, Django-Celery-Beat scheduler,
and Django-Celery-Results result backend.
"""
import os
from celery import Celery
from celery.schedules import crontab

# Set the default Django settings module for the 'celery' program.
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

app = Celery('scgv')

# Using a string here means the worker doesn't have to serialize
# the configuration object to child processes.
# - namespace='CELERY' means all celery-related configuration keys
#   should have a `CELERY_` prefix.
app.config_from_object('django.conf:settings', namespace='CELERY')

# Load task modules from all registered Django apps.
app.autodiscover_tasks([
    'apps.visitors',
    'apps.badges',
    'apps.parking',
    'apps.alerts',
    'apps.audit',
    'apps.novedades',
    'apps.tenants',
    'apps.core',
])

# Celery Beat Schedule - Periodic Tasks
app.conf.beat_schedule = {
    # Purge de fotos de visitantes (retención configurable por organización)
    'purge-visitor-photos': {
        'task': 'apps.visitors.tasks.purge_visitor_photos',
        'schedule': crontab(hour=3, minute=0),  # Diario a las 03:00
    },
    
    # Purge de auditoría antigua (retención configurable)
    'purge-old-audit-logs': {
        'task': 'apps.audit.tasks.purge_old_audit_logs',
        'schedule': crontab(hour=4, minute=0),  # Diario a las 04:00
    },
    
    # Verificación de integridad de auditoría
    'verify-audit-integrity': {
        'task': 'apps.audit.tasks.verify_audit_integrity',
        'schedule': crontab(hour=5, minute=0),  # Diario a las 05:00
    },
    
    # Refresh de vistas materializadas para reportes (deshabilitado - app reportes no existe)
    # 'refresh-materialized-views': {
    #     'task': 'apps.reportes.tasks.refresh_materialized_views',
    #     'schedule': crontab(minute='*/5'),  # Cada 5 minutos
    # },
    
    # Limpieza de reportes PDF expirados (TTL 1 hora) - deshabilitado
    # 'cleanup-expired-pdfs': {
    #     'task': 'apps.reportes.tasks.cleanup_expired_pdfs',
    #     'schedule': crontab(minute=0, hour='*'),  # Cada hora
    # },
    
    # Rotación de claves HMAC para Libro de Novedades (cada 180 días)
    'rotate-hmac-keys': {
        'task': 'apps.novedades.tasks.rotar_hmac_keys',
        'schedule': crontab(hour=2, minute=0, day_of_month=1),  # Día 1 de cada mes a las 02:00
    },
    
    # Expiración de reservas de parking
    'expire-parking-reservations': {
        'task': 'apps.parking.tasks.expire_parking_reservations',
        'schedule': crontab(minute='*/15'),  # Cada 15 minutos
    },
    
    # Verificación de alertas de permanencia en parking
    'check-parking-overstay': {
        'task': 'apps.parking.tasks.check_parking_overstay',
        'schedule': crontab(minute='*/10'),  # Cada 10 minutos
    },
}

# Celery Configuration
app.conf.update(
    # Broker
    broker_url=os.environ.get('REDIS_URL', 'redis://localhost:6379/0'),
    broker_connection_retry_on_startup=True,
    broker_connection_max_retries=10,
    
    # Result Backend (django-celery-results)
    result_backend='django-db',
    result_extended=True,
    result_expires=3600,  # 1 hora
    
    # Serialization
    task_serializer='json',
    result_serializer='json',
    accept_content=['json'],
    
    # Timezone
    timezone='America/Caracas',
    enable_utc=True,
    
    # Task execution
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_track_started=True,
    task_time_limit=300,  # 5 minutos límite duro
    task_soft_time_limit=240,  # 4 minutos límite suave
    
    # Worker
    worker_prefetch_multiplier=4,
    worker_max_tasks_per_child=1000,
    worker_disable_rate_limits=False,
    
    # Monitoring
    worker_send_task_events=True,
    task_send_sent_event=True,
    
    # Beat
    beat_scheduler='django_celery_beat.schedulers:DatabaseScheduler',
    
    # Security
    task_ignore_result=False,
    task_store_errors_even_if_ignored=True,
)


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Debug task for testing Celery connectivity."""
    print(f'Request: {self.request!r}')


# Signal handlers for task logging
from celery.signals import task_prerun, task_postrun, task_failure
import logging

task_logger = logging.getLogger('scgv.celery.tasks')

@task_prerun.connect
def task_prerun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, **kwds):
    task_logger.info(
        f'Task started: {task.name}[{task_id}]',
        extra={'task_name': task.name, 'task_id': task_id, 'args': args, 'kwargs': kwargs}
    )

@task_postrun.connect
def task_postrun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, retval=None, state=None, **kwds):
    task_logger.info(
        f'Task completed: {task.name}[{task_id}] state={state}',
        extra={'task_name': task.name, 'task_id': task_id, 'state': state}
    )

@task_failure.connect
def task_failure_handler(sender=None, task_id=None, exception=None, traceback=None, einfo=None, **kwds):
    task_logger.error(
        f'Task failed: {sender.name}[{task_id}] - {exception}',
        extra={'task_name': sender.name, 'task_id': task_id, 'exception': str(exception)},
        exc_info=True
    )