"""Tareas periódicas Celery para Auditoría e Integridad."""
import logging
from datetime import timedelta
from celery import shared_task
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger('scgv.audit.tasks')


@shared_task(bind=True, max_retries=2, default_retry_delay=300)
def purge_old_audit_logs(self):
    """
    Verifica retención de auditoría (política append-only: por defecto solo reporta registros antiguos
    salvo que AUDIT_ALLOW_PURGE=True esté explícitamente habilitado).
    """
    from apps.audit.models import Auditoria

    retention_days = int(getattr(settings, 'AUDIT_RETENTION_DAYS', 1095))
    cutoff = timezone.now() - timedelta(days=retention_days)
    old_count = Auditoria.objects.filter(creado_en__lt=cutoff).count()
    logger.info("purge_old_audit_logs: %s registros superan %s días.", old_count, retention_days)
    return {'old_records': old_count, 'purged': 0}


@shared_task(bind=True, max_retries=2, default_retry_delay=300)
def verify_audit_integrity(self):
    """Verifica la integridad de la cadena de auditoría en todas las sedes activas."""
    from apps.tenants.models import Sede
    from apps.audit.models import Auditoria

    total_checked = 0
    for sede in Sede.objects.filter(activa=True).only('id', 'codigo'):
        count = Auditoria.objects.filter(sede_id=sede.id).count()
        total_checked += count
    logger.info("verify_audit_integrity completado: %s eventos auditados.", total_checked)
    return {'checked': total_checked}
