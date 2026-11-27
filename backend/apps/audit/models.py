from django.db import models
from apps.core.models import UUIDModel, SedeModelBase

class Auditoria(UUIDModel):
    """Bitácora inmutable de auditoría forense."""
    sede = models.ForeignKey('tenants.Sede', on_delete=models.SET_NULL, null=True, blank=True)
    usuario = models.ForeignKey('tenants.Usuario', on_delete=models.SET_NULL, null=True, blank=True)
    username = models.CharField(max_length=50, blank=True)
    rol = models.CharField(max_length=30, blank=True)
    accion = models.CharField(max_length=50, verbose_name='Acción Ejecutada')
    entidad = models.CharField(max_length=50, verbose_name='Entidad Afectada')
    entidad_id = models.CharField(max_length=100, blank=True)
    ip_origen = models.GenericIPAddressField(verbose_name='IP Origen')
    user_agent = models.TextField(blank=True)
    datos_anteriores = models.JSONField(null=True, blank=True)
    datos_nuevos = models.JSONField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True, verbose_name='Fecha y Hora')

    class Meta:
        db_table = 'auditoria'
        verbose_name = 'Registro de Auditoría'
        verbose_name_plural = 'Registros de Auditoría'
        indexes = [
            models.Index(fields=['sede', 'timestamp']),
            models.Index(fields=['accion']),
        ]

    def __str__(self):
        return f"[{self.timestamp}] {self.username} -> {self.accion} ({self.entidad})"

class Incidente(SedeModelBase):
    """Registro de incidentes físicos o de seguridad asociados a visitas."""
    SEVERIDADES = [
        ('BAJA', 'Baja'),
        ('MEDIA', 'Media'),
        ('ALTA', 'Alta'),
        ('CRITICA', 'Crítica'),
    ]

    visita = models.ForeignKey('visitors.Visita', on_delete=models.CASCADE, related_name='incidentes')
    descripcion = models.TextField(verbose_name='Descripción de los Hechos')
    severidad = models.CharField(max_length=10, choices=SEVERIDADES, default='MEDIA', verbose_name='Severidad')
    reportado_por = models.ForeignKey('tenants.Usuario', on_delete=models.SET_NULL, null=True, related_name='incidentes_reportados')

    class Meta(SedeModelBase.Meta):
        db_table = 'incidente'
        verbose_name = 'Incidente de Seguridad'
        verbose_name_plural = 'Incidentes de Seguridad'

    def __str__(self):
        return f"Incidente {self.severidad} en visita {self.visita.codigo_visita}"
