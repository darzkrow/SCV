from django.db import models
from apps.core.models import SedeModelBase

class Carnet(SedeModelBase):
    """
    Inventario físico de credenciales / carnets por sede.
    Número único dentro de la sede física correspondiente.
    """
    ESTADOS = [
        ('DISPONIBLE', 'Disponible en Recepción'),
        ('ASIGNADO', 'Asignado a Visita Activa'),
        ('EXTRAVIADO', 'Reportado como Extraviado'),
        ('DAÑADO', 'Dañado / Inutilizable'),
        ('RETENIDO', 'Retenido por Personal de Seguridad'),
        ('VIP_PERMANENTE', 'Asignado Permanente (VIP / Autoridad)'),
    ]

    numero = models.CharField(max_length=20, verbose_name='Número / Correlativo')
    estado = models.CharField(max_length=20, choices=ESTADOS, default='DISPONIBLE', verbose_name='Estado')
    activo = models.BooleanField(default=True, verbose_name='Activo para Uso')

    class Meta(SedeModelBase.Meta):
        db_table = 'carnet'
        verbose_name = 'Carnet Físico'
        verbose_name_plural = 'Carnets Físicos'
        constraints = [
            models.UniqueConstraint(fields=['sede', 'numero'], name='uq_carnet_sede_numero')
        ]

    def __str__(self):
        return f"{self.sede.codigo}-{self.numero} [{self.get_estado_display()}]"
