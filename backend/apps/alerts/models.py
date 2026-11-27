from django.db import models
from apps.core.models import SedeModelBase

class AlertaWhatsApp(SedeModelBase):
    """Registro de notificaciones de WhatsApp programadas y enviadas por el servicio Rust."""
    ESTADOS = [
        ('PROGRAMADA', 'Programada en Cola'),
        ('ENVIADA', 'Despachada con Éxito a Meta API'),
        ('FALLIDA', 'Fallida tras Máximos Reintentos'),
        ('RESUELTA_MANUAL', 'Resuelta Manualmente por Seguridad'),
        ('CANCELADA', 'Cancelada por Devolución Oportuna'),
    ]

    visita = models.ForeignKey('visitors.Visita', on_delete=models.CASCADE, related_name='alertas_whatsapp')
    carnet = models.ForeignKey('badges.Carnet', on_delete=models.RESTRICT, related_name='alertas')
    telefono_destino = models.CharField(max_length=25, verbose_name='Teléfono Destino E.164')
    plantilla_nombre = models.CharField(max_length=80, verbose_name='Plantilla Aprobada')
    payload_json = models.JSONField(verbose_name='Parámetros Interpolados')
    estado = models.CharField(max_length=20, choices=ESTADOS, default='PROGRAMADA', verbose_name='Estado')
    intentos = models.PositiveSmallIntegerField(default=0, verbose_name='Intentos de Envío')
    max_intentos = models.PositiveSmallIntegerField(default=3, verbose_name='Máximo de Reintentos')
    meta_message_id = models.CharField(max_length=100, blank=True, null=True, verbose_name='ID de Mensaje Meta')
    ultimo_error = models.TextField(blank=True, verbose_name='Detalle de Último Error')
    programada_para = models.DateTimeField(verbose_name='Timestamp Programado de Disparo')
    enviada_en = models.DateTimeField(blank=True, null=True, verbose_name='Hora de Envío Efectivo')
    resuelta_en = models.DateTimeField(blank=True, null=True, verbose_name='Hora de Resolución')

    class Meta(SedeModelBase.Meta):
        db_table = 'alerta_whatsapp'
        verbose_name = 'Alerta de WhatsApp'
        verbose_name_plural = 'Alertas de WhatsApp'
        indexes = [
            models.Index(fields=['sede', 'estado', 'programada_para']),
        ]

    def __str__(self):
        return f"Alerta {self.visita.codigo_visita} ({self.get_estado_display()})"
