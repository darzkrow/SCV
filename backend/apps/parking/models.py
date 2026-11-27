from django.db import models
from apps.core.models import SedeModelBase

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
