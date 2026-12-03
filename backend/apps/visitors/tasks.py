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
    from pathlib import Path
    from apps.core.models import FicheroByte
    from apps.visitors.models import Visitante

    retention_days = int(getattr(settings, 'FOTOS_RETENTION_DAYS', 365))
    cutoff = timezone.now() - timedelta(days=retention_days)
    qs = Visitante.objects.filter(
        foto_actualizada_en__lt=cutoff
    ).exclude(foto_storage_path='').exclude(foto_storage_path__isnull=True)

    media_root = Path(settings.MEDIA_ROOT).resolve()
    fotos_root = Path(getattr(settings, 'FOTOS_STORAGE_PATH', Path(settings.MEDIA_ROOT) / 'fotos')).resolve()

    purged = 0
    for v in qs.iterator(chunk_size=100):
        rel = v.foto_storage_path
        if rel and rel.startswith('db://ficherobyte/'):
            fid = rel.split('db://ficherobyte/', 1)[1].strip()
            FicheroByte.objects.filter(id=fid).delete()
        elif rel:
            for base in (media_root, fotos_root):
                candidate = (base / rel).resolve()
                if candidate.is_relative_to(base) and candidate.is_file():
                    try:
                        os.remove(candidate)
                    except OSError as exc:
                        logger.warning("No se pudo eliminar foto %s: %s", candidate, exc)
                    break
        FicheroByte.objects.filter(entidad_tipo='visitante_foto', entidad_id=v.id).delete()
        v.foto_storage_path = ''
        v.foto_hash_sha256 = ''
        v.save(update_fields=['foto_storage_path', 'foto_hash_sha256', 'actualizado_en'])
        purged += 1

    logger.info("purge_visitor_photos completado: %s fotos purgadas.", purged)
    return {'purged': purged}
