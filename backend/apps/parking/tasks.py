"""Tareas periódicas Celery para Estacionamiento."""
import logging
from datetime import timedelta
from celery import shared_task
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger('scgv.parking.tasks')


@shared_task(bind=True, max_retries=2, default_retry_delay=120)
def expire_parking_reservations(self):
    """Marca como expiradas las reservas de puestos cuya ventana ya venció."""
    from apps.parking.models import ReservaPuesto

    now = timezone.now()
    expired = ReservaPuesto.objects.filter(
        estado__in=['PENDIENTE', 'ACTIVA'],
        fecha_fin__lt=now,
    ).update(estado='EXPIRADA', actualizado_en=now)
    if expired:
        logger.info("expire_parking_reservations: %s reservas expiradas.", expired)
    return {'expired': expired}


@shared_task(bind=True, max_retries=2, default_retry_delay=120)
def check_parking_overstay(self):
    """Detecta vehículos en estacionamiento que superan el límite de estadía configurado."""
    from apps.parking.models import Estacionamiento

    max_hours = int(getattr(settings, 'PARKING_MAX_STAY_HOURS', 12))
    cutoff = timezone.now() - timedelta(hours=max_hours)
    overstays = Estacionamiento.objects.filter(
        hora_salida__isnull=True,
        hora_entrada__lt=cutoff,
    ).count()
    if overstays:
        logger.warning("check_parking_overstay: %s vehículos superan %sh.", overstays, max_hours)
    return {'overstays': overstays}
