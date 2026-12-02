from django.conf import settings
from django.db import models
from apps.core.models import UUIDModel


class PushSuscripcion(UUIDModel):
    """Suscripción Web Push (VAPID) de un usuario/dispositivo segmentada por sede y unidad."""
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='push_suscripciones',
    )
    sede = models.ForeignKey(
        'tenants.Sede',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='push_suscripciones',
    )
    sede_unidad = models.ForeignKey(
        'tenants.SedeUnidad',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='push_suscripciones',
    )
    endpoint = models.TextField(unique=True)
    p256dh = models.TextField()
    auth = models.TextField()
    es_garita = models.BooleanField(default=False)
    activa = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta(UUIDModel.Meta):
        db_table = 'push_suscripcion'
        verbose_name = 'Suscripción Web Push'
        verbose_name_plural = 'Suscripciones Web Push'
        indexes = [
            models.Index(fields=['sede', 'activa']),
            models.Index(fields=['sede_unidad', 'activa']),
        ]

    def __str__(self):
        return f"Push({self.usuario_id}, garita={self.es_garita})"
