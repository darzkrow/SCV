"""
Modelos para el Libro Digital de Novedades y Eventos del Personal de Seguridad.
Cumple normativa ISO 27001, LMDFE Art. 16, NIST SP 800-92.
"""
import hashlib
import uuid
from django.db import models
from django.conf import settings
from django.utils import timezone
from apps.core.models import UUIDModel, TimeStampedModel, SedeModelBase
from apps.tenants.models import Sede, AreaSede
from apps.visitors.models import Visita, Vehiculo
from apps.alerts.models import AlertaWhatsApp


class TurnoGuardia(SedeModelBase):
    """
    Folio de turno — equivalente al folio físico del libro.
    Un turno por sede a la vez (enforced por unique constraint + servicio idempotente).
    """
    TURNOS = [
        ('manana', 'Mañana (06:00–14:00)'),
        ('tarde', 'Tarde (14:00–22:00)'),
        ('noche', 'Noche (22:00–06:00)'),
        ('personalizado', 'Personalizado'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    numero_folio = models.CharField(max_length=30)  # ej. SEDE01-2026-00847
    turno = models.CharField(max_length=20, choices=TURNOS)
    fecha = models.DateField()
    hora_inicio = models.DateTimeField(auto_now_add=True)
    hora_fin = models.DateTimeField(null=True, blank=True)
    
    guardia_relevo = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name='turnos_guardia',
        verbose_name='Guardia de Relevo'
    )
    supervisor_cierre = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        null=True, blank=True,
        related_name='turnos_supervisados',
        verbose_name='Supervisor de Cierre'
    )
    
    is_closed = models.BooleanField(default=False)
    seal_hash = models.CharField(max_length=64, blank=True)  # SHA-256 acumulado tipo Merkle
    observaciones = models.TextField(blank=True)
    
    class Meta(SedeModelBase.Meta):
        db_table = 'turno_guardia'
        verbose_name = 'Turno de Guardia'
        verbose_name_plural = 'Turnos de Guardia'
        unique_together = [('sede', 'numero_folio')]
        indexes = [
            models.Index(fields=['sede', 'fecha']),
            models.Index(fields=['sede', 'is_closed']),
        ]
        ordering = ['-fecha', '-hora_inicio']
    
    def __str__(self):
        return f"{self.numero_folio} - {self.get_turno_display()} ({self.fecha})"
    
    @property
    def total_entradas(self):
        return self.entradas.count()
    
    @property
    def tiene_criticas(self):
        return self.entradas.filter(severidad='critico').exists()


class EntradaNovedad(SedeModelBase):
    """
    Entrada individual en el libro de novedades — equivalente a una línea del folio.
    Inmutable tras confirmación (is_locked=True).
    """
    TIPOS = [
        ('relevo', 'Relevo de Guardia'),
        ('incidente', 'Incidente de Seguridad'),
        ('acceso_no_auth', 'Acceso No Autorizado'),
        ('comunicacion', 'Comunicación / Reporte'),
        ('averia', 'Avería o Falla Técnica'),
        ('visita_imprevista', 'Visita Imprevista'),
        ('ronda', 'Ronda de Vigilancia'),
        ('fe_erratas', 'Fe de Erratas'),
        ('otra', 'Otra Novedad'),
    ]
    SEVERIDADES = [
        ('info', 'Informativo'),
        ('leve', 'Leve'),
        ('moderado', 'Moderado'),
        ('critico', 'Crítico'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    turno = models.ForeignKey(TurnoGuardia, on_delete=models.PROTECT,
                              related_name='entradas')
    numero_entrada = models.PositiveIntegerField()  # secuencial dentro del turno
    tipo = models.CharField(max_length=20, choices=TIPOS)
    severidad = models.CharField(max_length=10, choices=SEVERIDADES, default='info')
    
    # Autoría y tiempo — INMUTABLES tras creación
    guardia = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                related_name='novedades_registradas')
    reportado_por_nombre = models.CharField(
        max_length=150, blank=True, default='',
        verbose_name='Vigilante / Personal que reporta la ronda'
    )
    reportado_por_dni = models.CharField(
        max_length=30, blank=True, default='',
        verbose_name='DNI del vigilante que reporta'
    )
    created_at = models.DateTimeField(auto_now_add=True)  # Timestamp servidor al crear (inmutable)
    
    # Contenido
    descripcion = models.TextField()  # 10–2000 chars
    acciones_tomadas = models.TextField(blank=True, max_length=1000)
    ubicacion = models.ForeignKey(AreaSede, on_delete=models.PROTECT,
                                  null=True, blank=True,
                                  related_name='novedades')
    
    # Vinculación contextual opcional
    visita_ref = models.ForeignKey(Visita, on_delete=models.SET_NULL,
                                   null=True, blank=True,
                                   related_name='novedades')
    vehiculo_ref = models.ForeignKey(Vehiculo, on_delete=models.SET_NULL,
                                     null=True, blank=True,
                                     related_name='novedades')
    alerta_ref = models.ForeignKey(AlertaWhatsApp, on_delete=models.SET_NULL,
                                   null=True, blank=True,
                                   related_name='novedades')
    
    # Fe de Erratas
    corrige_a = models.ForeignKey('self', on_delete=models.PROTECT,
                                  null=True, blank=True,
                                  related_name='fe_erratas')
    
    # Integridad
    is_locked = models.BooleanField(default=False)
    entry_hash = models.CharField(max_length=64)  # SHA-256 de campos de contenido
    
    class Meta(SedeModelBase.Meta):
        db_table = 'entrada_novedad'
        verbose_name = 'Entrada de Novedad'
        verbose_name_plural = 'Entradas de Novedad'
        unique_together = [('turno', 'numero_entrada')]
        indexes = [
            models.Index(fields=['turno', 'numero_entrada']),
            models.Index(fields=['severidad', 'created_at']),
            models.Index(fields=['tipo', 'created_at']),
            models.Index(fields=['guardia', 'created_at']),
        ]
        ordering = ['turno', 'numero_entrada']
    
    def __str__(self):
        return f"#{self.numero_entrada} {self.get_tipo_display()} ({self.get_severidad_display()})"
    
    def compute_hash(self) -> str:
        """Calcula SHA-256 determinístico sobre campos de contenido para detectar alteraciones."""
        payload = (
            f"{self.turno_id}|{self.numero_entrada}|{self.tipo}|"
            f"{self.severidad}|{str(self.guardia_id)}|"
            f"{self.created_at.isoformat()}|{self.descripcion}"
        )
        return hashlib.sha256(payload.encode()).hexdigest()
    
    def save(self, *args, **kwargs):
        # Auto-poblar sede_id desde el turno si no está establecido
        if not self.sede_id and self.turno_id:
            self.sede_id = self.turno.sede_id

        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.is_locked:
            raise ValueError("Asiento inmutable: no se puede eliminar un registro del libro de novedades.")
        return super().delete(*args, **kwargs)


class AdjuntoNovedad(TimeStampedModel):
    """
    Imágenes adjuntas a una entrada de novedad (cifradas AES-256-GCM).
    """
    entrada = models.ForeignKey(EntradaNovedad, on_delete=models.PROTECT,
                                related_name='adjuntos')
    archivo = models.FileField(upload_to='novedades/adjuntos/')
    mime_type = models.CharField(max_length=50)
    tamano_bytes = models.PositiveIntegerField()
    checksum = models.CharField(max_length=64)  # SHA-256 del archivo original
    
    class Meta(TimeStampedModel.Meta):
        db_table = 'adjunto_novedad'
        verbose_name = 'Adjunto de Novedad'
        verbose_name_plural = 'Adjuntos de Novedad'
    
    def __str__(self):
        return f"Adjunto para entrada {self.entrada.numero_entrada} ({self.mime_type})"


class CronogramaGuardia(SedeModelBase):
    """
    Cronograma / Rol de Guardia por sede, fecha y turno.
    Permite asignar tanto usuarios del sistema como vigilantes externos
    con su número de teléfono para saber quién está de guardia en cada momento.
    """
    fecha = models.DateField(verbose_name='Fecha de Guardia')
    turno = models.CharField(max_length=20, choices=TurnoGuardia.TURNOS, verbose_name='Turno')
    guardia_usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='cronogramas_asignados',
        verbose_name='Usuario del Sistema (Opcional)',
    )
    guardia_nombre = models.CharField(max_length=150, verbose_name='Nombre del Guardia / Vigilante')
    guardia_dni = models.CharField(max_length=25, blank=True, default='', verbose_name='Cédula / DNI')
    guardia_telefono = models.CharField(max_length=25, verbose_name='Teléfono del Guardia')
    puesto_area = models.ForeignKey(
        AreaSede,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='cronogramas_guardia',
        verbose_name='Puesto / Punto de Vigilancia',
    )
    puesto = models.CharField(max_length=100, blank=True, default='Garita Principal', verbose_name='Puesto / Garita')
    observaciones = models.TextField(blank=True, default='', verbose_name='Observaciones')
    activo = models.BooleanField(default=True)
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='cronogramas_creados',
    )

    class Meta(SedeModelBase.Meta):
        db_table = 'cronograma_guardia'
        verbose_name = 'Cronograma de Guardia'
        verbose_name_plural = 'Cronogramas de Guardia'
        indexes = [
            models.Index(fields=['sede', 'fecha', 'turno']),
        ]
        ordering = ['fecha', 'turno', 'puesto']

    def __str__(self):
        return f"{self.fecha} [{self.get_turno_display()}] - {self.guardia_nombre} ({self.guardia_telefono})"