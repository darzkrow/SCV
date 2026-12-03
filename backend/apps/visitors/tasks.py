"""Tareas periódicas Celery para el módulo de Visitantes."""
import logging
from datetime import timedelta
from celery import shared_task
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger('scgv.visitors.tasks')


@shared_task(bind=True, max_retries=2, default_retry_delay=300)
def purge_visitor_photos(self):
    """
    Purga referencias/archivos de fotos de visitantes cuya retención expiró
    (default: FOTOS_RETENTION_DAYS o 365 días sin visitas activas).
    """
    import os
    from apps.visitors.models import Visitante

    retention_days = int(getattr(settings, 'FOTOS_RETENTION_DAYS', 365))
    cutoff = timezone.now() - timedelta(days=retention_days)
    qs = Visitante.objects.filter(
        foto_actualizada_en__lt=cutoff
    ).exclude(foto_storage_path='').exclude(foto_storage_path__isnull=True)

    purged = 0
    for v in qs.iterator(chunk_size=100):
        path = v.foto_storage_path
        if path and os.path.isfile(path):
            try:
                os.remove(path)
            except OSError as exc:
                logger.warning("No se pudo eliminar foto %s: %s", path, exc)
        v.foto_storage_path = ''
        v.foto_hash_sha256 = ''
        v.save(update_fields=['foto_storage_path', 'foto_hash_sha256', 'actualizado_en'])
        purged += 1

    logger.info("purge_visitor_photos completado: %s fotos purgadas.", purged)
    return {'purged': purged}
