"""
Signals para el módulo Novedades.
Invalida caché de branding, notifica eventos críticos, etc.
"""
import logging
from django.db.models.signals import post_save, post_delete, pre_save
from django.dispatch import receiver
from apps.novedades.models import TurnoGuardia, EntradaNovedad, AdjuntoNovedad
from apps.novedades.services.hash_service import HashService
from apps.novedades.services.notification_service import NotificationService
from apps.novedades.tasks import notificar_novedad_critica_task

logger = logging.getLogger('scgv.novedades.signals')


# ==============================================================================
# INVALIDACIÓN DE CACHÉ DE BRANDING
# ==============================================================================

@receiver(post_save, sender='branding.TemaOrganizacion')
@receiver(post_save, sender='branding.TemaSede')
@receiver(post_delete, sender='branding.TemaOrganizacion')
@receiver(post_delete, sender='branding.TemaSede')
def invalidate_branding_cache(sender, instance, **kwargs):
    """Invalida caché de branding al cambiar temas."""
    from apps.branding.services import invalidate_cached_tema
    from apps.tenants.models import Sede
    
    if hasattr(instance, 'organizacion'):
        # TemaOrganizacion: invalidar todas las sedes de la org
        sede_ids = Sede.objects.filter(organizacion=instance.organizacion).values_list('id', flat=True)
        for sede_id in sede_ids:
            invalidate_cached_tema(str(sede_id))
    elif hasattr(instance, 'sede'):
        # TemaSede: invalidar solo esa sede
        from apps.branding.services import invalidate_cached_tema
        invalidate_cached_tema(str(instance.sede_id))


# ==============================================================================
# NOTIFICACIONES AUTOMÁTICAS
# ==============================================================================

@receiver(post_save, sender=EntradaNovedad)
def entrada_novedad_post_save(sender, instance, created, **kwargs):
    """
    Al crear entrada crítica -> dispara notificación asíncrona.
    Al crear Fe de Erratas -> notifica.
    """
    if created and instance.severidad == 'critico':
        # Disparar notificación asíncrona para no bloquear el request
        notificar_novedad_critica_task.delay(str(instance.id))
        logger.info(f"Notificación crítica encolada para entrada {instance.id}")
    
    if created and instance.tipo == 'fe_erratas':
        # Notificar Fe de Erratas
        NotificationService.notificar_fe_erratas(instance, instance.guardia)

    # Calcular hash y lock automáticamente tras creación
    if created:
        from apps.novedades.models import EntradaNovedad
        if not instance.entry_hash:
            instance.entry_hash = instance.compute_hash()
        if not instance.is_locked:
            instance.is_locked = True
        # Actualizar sin recursión usando queryset.update()
        EntradaNovedad.objects.filter(pk=instance.pk).update(
            entry_hash=instance.entry_hash,
            is_locked=True
        )


@receiver(post_save, sender=TurnoGuardia)
def turno_guardia_post_save(sender, instance, created, **kwargs):
    """
    Al cerrar turno -> notifica y genera PDF en background si es grande.
    """
    if not created and instance.is_closed:
        # Verificar si se acaba de cerrar (tracking de estado anterior sería mejor con pre_save)
        # Por simplicidad, notificamos siempre que se guarda un turno cerrado
        pass
    
    # TODO: Mejor tracking de cambio de estado is_closed





# ==============================================================================
# LIMPIEZA DE ARCHIVOS ADJUNTOS
# ==============================================================================

@receiver(post_delete, sender=AdjuntoNovedad)
def adjunto_novedad_post_delete(sender, instance, **kwargs):
    """Elimina archivo físico al borrar adjunto."""
    if instance.archivo:
        try:
            instance.archivo.delete(save=False)
        except Exception as e:
            logger.warning(f"Error eliminando archivo adjunto {instance.id}: {e}")