from django.conf import settings
from django.db import models
from apps.core.models import SedeModelBase, UUIDModel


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


class NotificacionVisita(SedeModelBase):
    """Notificación in-app y acuse de recibo entre Recepción/Garita y Anfitriones/Áreas."""
    ESTADOS_ACUSE = [
        ('PENDIENTE', 'Notificado (Pendiente)'),
        ('EN_CAMINO', 'En camino a recepción'),
        ('ESPERA', 'Solicita espera breve'),
        ('ATENDIDO', 'Visitante atendido'),
    ]

    visita = models.ForeignKey(
        'visitors.Visita',
        on_delete=models.CASCADE,
        related_name='notificaciones',
    )
    sede_unidad = models.ForeignKey(
        'tenants.SedeUnidad',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='notificaciones_visita',
    )
    departamento = models.ForeignKey(
        'tenants.Departamento',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='notificaciones_visita',
    )
    titulo = models.CharField(max_length=160)
    mensaje = models.TextField()
    estado_acuse = models.CharField(max_length=20, choices=ESTADOS_ACUSE, default='PENDIENTE', db_index=True)
    nota_acuse = models.CharField(max_length=255, blank=True, default='')
    acuse_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='acuses_visita',
    )
    acuse_en = models.DateTimeField(null=True, blank=True)
    leida = models.BooleanField(default=False)

    class Meta(SedeModelBase.Meta):
        db_table = 'notificacion_visita'
        verbose_name = 'Notificación de Llegada'
        verbose_name_plural = 'Notificaciones de Llegada'
        indexes = [
            models.Index(fields=['sede', 'estado_acuse', '-creado_en']),
        ]

    def __str__(self):
        return f"Notif({self.visita_id}, {self.estado_acuse})"
