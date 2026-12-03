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
    Verifica retención de auditoría (política append-only: reporta registros
    que superan AUDIT_RETENTION_DAYS sin eliminarlos de la bitácora inmutable).
    """
    from apps.audit.models import Auditoria

    retention_days = int(getattr(settings, 'AUDIT_RETENTION_DAYS', 1095))
    cutoff = timezone.now() - timedelta(days=retention_days)
    old_count = Auditoria.objects.filter(timestamp__lt=cutoff).count()
    logger.info("purge_old_audit_logs: %s registros superan %s días.", old_count, retention_days)
    return {'old_records': old_count, 'purged': 0}


@shared_task(bind=True, max_retries=2, default_retry_delay=300)
def verify_audit_integrity(self):
    """Verifica criptográficamente la cadena integrity_hash de auditoría en todas las sedes activas."""
    from apps.core.audit import verify_audit_integrity as verify_chain
    from apps.tenants.models import Sede

    sedes_checked = 0
    total_verified = 0
    tampered_sedes = []

    for sede in Sede.objects.filter(activa=True).only('id', 'codigo'):
        res = verify_chain(sede_id=str(sede.id), limit=1000)
        sedes_checked += 1
        total_verified += int(res.get('checked', res.get('total_checked', 0)))
        if not res.get('valid', True):
            tampered_sedes.append(str(sede.codigo))
            logger.error("Integridad de auditoría comprometida en sede %s: %s", sede.codigo, res)

    logger.info("verify_audit_integrity completado: %s sedes, %s registros.", sedes_checked, total_verified)
    return {
        'sedes_checked': sedes_checked,
        'total_checked': total_verified,
        'tampered_sedes': tampered_sedes,
    }
