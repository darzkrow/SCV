from django.db import models
from apps.core.models import SedeModelBase


class ZonaEstacionamiento(models.Model):
    """Zona o sector del estacionamiento dentro de una sede."""
    sede = models.ForeignKey('tenants.Sede', on_delete=models.CASCADE, related_name='zonas_estacionamiento')
    nombre = models.CharField(max_length=50, verbose_name='Nombre de la zona')
    descripcion = models.TextField(blank=True, null=True)

    class Meta:
        db_table = 'zona_estacionamiento'
        verbose_name = 'Zona de Estacionamiento'
        verbose_name_plural = 'Zonas de Estacionamiento'
        unique_together = ('sede', 'nombre')
        indexes = [
            models.Index(fields=['sede']),
            models.Index(fields=['nombre']),
        ]

    def __str__(self):
        return f"{self.sede.nombre} - {self.nombre}"


class PuestoEstacionamiento(models.Model):
    """Puesto físico dentro de una zona de estacionamiento."""
    zona = models.ForeignKey(ZonaEstacionamiento, on_delete=models.CASCADE, related_name='puestos')
    numero = models.CharField(max_length=20, verbose_name='Número de puesto')
    nivel = models.CharField(max_length=20, blank=True, verbose_name='Nivel / Piso')
    estado_actual = models.CharField(max_length=15, choices=[('DISPONIBLE', 'Disponible'), ('OCUPADO', 'Ocupado')], default='DISPONIBLE')

    class Meta:
        db_table = 'puesto_estacionamiento'
        verbose_name = 'Puesto de Estacionamiento'
        verbose_name_plural = 'Puestos de Estacionamiento'
        unique_together = ('zona', 'numero')
        indexes = [
            models.Index(fields=['zona']),
            models.Index(fields=['estado_actual']),
        ]

    def __str__(self):
        return f"{self.zona} - {self.numero}"


class ReservaPuesto(models.Model):
    """Reserva de un puesto de estacionamiento para una visita."""
    visita = models.ForeignKey('visitors.Visita', on_delete=models.CASCADE, related_name='reservas_estacionamiento')
    puesto = models.ForeignKey(PuestoEstacionamiento, on_delete=models.PROTECT, related_name='reservas')
    fecha_reserva = models.DateTimeField(auto_now_add=True)
    hora_inicio = models.DateTimeField()
    hora_fin = models.DateTimeField(blank=True, null=True)
    estado = models.CharField(max_length=15, choices=[('OCUPADO', 'Ocupado'), ('LIBERADO', 'Liberado')], default='OCUPADO')

    class Meta:
        db_table = 'reserva_puesto'
        verbose_name = 'Reserva de Puesto'
        verbose_name_plural = 'Reservas de Puesto'
        constraints = [
            models.UniqueConstraint(fields=['puesto', 'estado'], condition=models.Q(estado='OCUPADO'), name='unique_ocupado_por_puesto')
        ]
        indexes = [
            models.Index(fields=['puesto']),
            models.Index(fields=['estado']),
            models.Index(fields=['hora_inicio']),
        ]

    def __str__(self):
        return f"Reserva {self.puesto} para visita {self.visita.id}"


class Estacionamiento(SedeModelBase):
    """Registro y auditoría de ocupación de puestos de estacionamiento."""
    ESTADOS = [
        ('OCUPADO', 'Vehículo en Instalaciones'),
        ('LIBERADO', 'Vehículo Retirado'),
    ]

    visita = models.OneToOneField('visitors.Visita', on_delete=models.CASCADE, related_name='estacionamiento')
    placa = models.CharField(max_length=20, verbose_name='Placa / Matrícula')
    marca_modelo = models.CharField(max_length=80, blank=True, verbose_name='Marca y Modelo')
    color = models.CharField(max_length=40, blank=True, verbose_name='Color')
    zona = models.CharField(max_length=40, verbose_name='Zona / Sector')
    nivel = models.CharField(max_length=20, blank=True, verbose_name='Nivel / Piso')
    plaza_numero = models.CharField(max_length=20, verbose_name='Número de Plaza')
    hora_ingreso = models.DateTimeField(auto_now_add=True, verbose_name='Hora de Entrada al Estacionamiento')
    hora_liberacion = models.DateTimeField(blank=True, null=True, verbose_name='Hora de Salida del Estacionamiento')
    estado = models.CharField(max_length=15, choices=ESTADOS, default='OCUPADO', verbose_name='Estado')

    class Meta(SedeModelBase.Meta):
        db_table = 'estacionamiento'
        verbose_name = 'Ocupación de Estacionamiento'
        verbose_name_plural = 'Ocupaciones de Estacionamiento'

    def __str__(self):
        return f"{self.placa} ({self.zona}-{self.plaza_numero})"



class CroquisEstacionamiento(models.Model):
    """
    Plano vectorial (JSON puro) del estacionamiento de UNA sede o sucursal.
    Relación 1:1 obligatoria con Sede: no puede existir un croquis sin sede.
    Al guardarse, sus puestos se sincronizan con ZonaEstacionamiento / PuestoEstacionamiento
    de esa misma sede para garantizar el control geográfico del área.
    """
    sede = models.OneToOneField(
        'tenants.Sede',
        on_delete=models.CASCADE,
        related_name='croquis_estacionamiento',
        verbose_name='Sede / Sucursal',
    )
    documento = models.JSONField(default=dict, verbose_name='Documento JSON del croquis')
    version = models.PositiveIntegerField(default=1)
    actualizado_en = models.DateTimeField(auto_now=True)
    actualizado_por = models.ForeignKey(
        'tenants.Usuario', on_delete=models.SET_NULL, null=True, blank=True, related_name='+'
    )

    class Meta:
        db_table = 'croquis_estacionamiento'
        verbose_name = 'Croquis de Estacionamiento'
        verbose_name_plural = 'Croquis de Estacionamiento'

    def __str__(self):
        return f"Croquis {self.sede.codigo} v{self.version}"
