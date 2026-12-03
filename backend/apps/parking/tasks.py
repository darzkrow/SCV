"""Tareas periódicas Celery para Estacionamiento."""
import logging
from datetime import timedelta
from celery import shared_task
from django.conf import settings
from django.db.models import Q
from django.utils import timezone

logger = logging.getLogger('scgv.parking.tasks')


@shared_task(bind=True, max_retries=2, default_retry_delay=120)
def expire_parking_reservations(self):
    """Libera reservas de puestos (OCUPADO -> LIBERADO) cuya fecha/hora fin ya venció."""
    from apps.parking.models import PuestoEstacionamiento, ReservaPuesto

    now = timezone.now()
    expired_qs = ReservaPuesto.objects.filter(
        estado='OCUPADO',
        hora_fin__lt=now,
    )
    puesto_ids = list(expired_qs.values_list('puesto_id', flat=True))
    expired = expired_qs.update(estado='LIBERADO')

    if puesto_ids:
        PuestoEstacionamiento.objects.filter(
            id__in=puesto_ids,
            estado_actual='OCUPADO',
        ).update(estado_actual='DISPONIBLE')

    if expired:
        logger.info("expire_parking_reservations: %s reservas liberadas.", expired)
    return {'expired': expired}


@shared_task(bind=True, max_retries=2, default_retry_delay=120)
def check_parking_overstay(self):
    """Detecta vehículos activos en estacionamiento que superan el límite de estadía configurado."""
    from apps.parking.models import Estacionamiento

    max_hours = int(getattr(settings, 'PARKING_MAX_STAY_HOURS', 12))
    cutoff = timezone.now() - timedelta(hours=max_hours)
    overstays = Estacionamiento.objects.filter(
        estado='OCUPADO',
        hora_liberacion__isnull=True,
        hora_ingreso__lt=cutoff,
    ).count()
    if overstays:
        logger.warning("check_parking_overstay: %s vehículos superan %sh.", overstays, max_hours)
    return {'overstays': overstays}
