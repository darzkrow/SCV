import secrets
import re
import unicodedata
from django.db import models
from django.conf import settings
from apps.core.models import UUIDModel, TimeStampedModel, SedeModelBase
from apps.core.validators import venezuelan_dni_validator, e164_phone_validator


def normalizar_nombre_empresa(nombre: str) -> str:
    """Normaliza razón social para evitar duplicados por mayúsculas, tildes, puntos (C.A./CA) o puntuación."""
    nfkd = unicodedata.normalize('NFKD', (nombre or '').strip())
    sin_acentos = ''.join(c for c in nfkd if not unicodedata.combining(c))
    sin_puntos = sin_acentos.replace('.', '')
    return re.sub(r'[^a-zA-Z0-9]+', ' ', sin_puntos).strip().upper()


class Empresa(TimeStampedModel):
    """Catálogo normalizado de empresas procedentes a nivel de Organización."""
    organizacion = models.ForeignKey('tenants.Organizacion', on_delete=models.RESTRICT, related_name='empresas')
    nombre = models.CharField(max_length=150, verbose_name='Razón Social / Nombre')
    nombre_normalizado = models.CharField(max_length=150, db_index=True, editable=False)
    rif = models.CharField(max_length=25, blank=True, default='', verbose_name='RIF / NIT (Opcional)')
    activa = models.BooleanField(default=True)

    class Meta(TimeStampedModel.Meta):
        db_table = 'empresa_procedencia'
        verbose_name = 'Empresa'
        verbose_name_plural = 'Empresas'
        constraints = [
            models.UniqueConstraint(fields=['organizacion', 'nombre_normalizado'], name='uq_empresa_org_nombre_norm')
        ]

    def save(self, *args, **kwargs):
        self.nombre = ' '.join((self.nombre or '').split())
        self.nombre_normalizado = normalizar_nombre_empresa(self.nombre)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.nombre} ({self.rif})" if self.rif else self.nombre

def generar_codigo_visita():
    """Genera un código único alfanumérico no secuencial de 8 caracteres (Ej. VIS-8K2A9P)."""
    token = secrets.token_hex(4).upper()
    return f"VIS-{token}"

class Visitante(TimeStampedModel):
    """
    Ficha Maestra Global del Visitante a nivel de Organización.
    Permite el reconocimiento de visitantes recurrentes en cualquier sede.
    """
    TIPOS_DOC = [
        ('V', 'Venezolano'),
        ('E', 'Extranjero'),
        ('J', 'Jurídico'),
        ('G', 'Gubernamental'),
        ('P', 'Pasaporte'),
    ]

    organizacion = models.ForeignKey('tenants.Organizacion', on_delete=models.RESTRICT, related_name='visitantes')
    tipo_documento = models.CharField(max_length=2, choices=TIPOS_DOC, default='V', verbose_name='Tipo Documento')
    dni = models.CharField(
        max_length=25, 
        verbose_name='DNI / Cédula / Pasaporte',
        validators=[venezuelan_dni_validator],
    )
    nombre_completo = models.CharField(max_length=150, verbose_name='Nombre Completo')
    telefono_e164 = models.CharField(
        max_length=25, 
        verbose_name='Teléfono Internacional E.164',
        validators=[e164_phone_validator],
    )
    foto_storage_path = models.CharField(max_length=255, blank=True, null=True, verbose_name='Ruta de Archivo Cifrado')
    foto_hash_sha256 = models.CharField(max_length=64, blank=True, null=True, verbose_name='Hash de Integridad SHA-256')
    foto_actualizada_en = models.DateTimeField(blank=True, null=True)
    consentimiento_datos = models.BooleanField(default=False, verbose_name='Consentimiento para Notificaciones y Datos')
    consentimiento_fecha = models.DateTimeField(blank=True, null=True)
    consentimiento_ip = models.GenericIPAddressField(blank=True, null=True)
    es_vip = models.BooleanField(default=False, db_index=True, verbose_name='Autoridad / VIP (Acceso Directo)')
    cargo_institucional = models.CharField(max_length=120, blank=True, default='', verbose_name='Cargo Institucional')
    carnet_permanente = models.ForeignKey(
        'badges.Carnet',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='vip_asignado',
        verbose_name='Carnet Permanente Asignado',
    )

    class Meta:
        db_table = 'visitante'
        verbose_name = 'Visitante'
        verbose_name_plural = 'Visitantes'
        constraints = [
            models.UniqueConstraint(fields=['organizacion', 'dni'], name='uq_visitante_org_dni')
        ]
        indexes = [
            models.Index(fields=['organizacion', 'dni']),
            models.Index(fields=['telefono_e164']),
        ]

    def __str__(self):
        return f"{self.tipo_documento}-{self.dni}: {self.nombre_completo}"

class Visita(SedeModelBase):
    """
    Registro operativo de una visita acotada estrictamente a una sede física.
    Aislada por Row-Level Security (RLS) en base de datos.
    """
    ESTADOS = [
        ('PRE_REGISTRADO', 'Pre-Registrado / Cita Pendiente'),
        ('EN_INSTALACIONES', 'En Instalaciones (Dentro)'),
        ('FINALIZADA', 'Finalizada / Salida Registrada'),
        ('CANCELADA', 'Cancelada'),
        ('EXPIRADA', 'Expirada sin Asistencia'),
    ]

    TIPOS_INGRESO = [
        ('PEATONAL', 'Peatonal'),
        ('VEHICULAR', 'Vehicular'),
        ('ACOMPAÑADO', 'Acompañado'),
    ]

    MOTIVOS_VISITA = [
        ('EMPRESA', 'Representando a una Empresa'),
        ('PERSONAL', 'Motivos Personales'),
        ('MEDICA', 'Visita Médica (Familiar de Empleado)'),
        ('EX_TRABAJADOR', 'Ex-Trabajador (Talento Humano)'),
        ('JUBILADO', 'Jubilado / Pensionado'),
    ]

    ORIGENES = [
        ('PREREGISTRO', 'Pre-registro'),
        ('CONTINGENCIA', 'Contingencia'),
        ('VIP_DIRECTO', 'Pase Directo VIP'),
    ]

    ROLES_VEHICULO = [
        ('N/A', 'A Pie / N/A'),
        ('CONDUCTOR', 'Conductor'),
        ('ACOMPANANTE', 'Acompañante'),
    ]

    codigo_visita = models.CharField(max_length=16, default=generar_codigo_visita, unique=True, verbose_name='Código de Visita')
    visitante = models.ForeignKey(Visitante, on_delete=models.RESTRICT, related_name='visitas', verbose_name='Visitante')
    departamento = models.ForeignKey('tenants.Departamento', on_delete=models.RESTRICT, related_name='visitas_recibidas')
    sede_unidad = models.ForeignKey('tenants.SedeUnidad', on_delete=models.SET_NULL, null=True, blank=True, related_name='visitas')
    origen = models.CharField(max_length=20, choices=ORIGENES, default='PREREGISTRO')
    placa_vehiculo = models.CharField(max_length=20, blank=True, default='')
    vehiculo_marca_modelo = models.CharField(max_length=80, blank=True, default='')
    vehiculo_color = models.CharField(max_length=40, blank=True, default='')
    rol_vehiculo = models.CharField(max_length=15, choices=ROLES_VEHICULO, default='N/A')
    grupo_vehiculo_id = models.UUIDField(null=True, blank=True, db_index=True)
    equipos_declarados = models.JSONField(default=list, blank=True)
    creado_offline = models.BooleanField(default=False)
    anfitrion_nombre = models.CharField(max_length=120, verbose_name='Funcionario Anfitrión')
    motivo_categoria = models.CharField(max_length=20, choices=MOTIVOS_VISITA, default='PERSONAL', verbose_name='Categoría de Motivo')
    empresa = models.ForeignKey(Empresa, on_delete=models.SET_NULL, null=True, blank=True, related_name='visitas', verbose_name='Empresa Registrada')
    empresa_procedencia = models.CharField(max_length=150, blank=True, default='', verbose_name='Empresa que Representa')
    familiar_de_empleado = models.CharField(max_length=150, blank=True, default='', verbose_name='Empleado Familiar (Visita Médica)')
    parentesco = models.CharField(max_length=60, blank=True, default='', verbose_name='Parentesco')
    fecha_cita = models.DateField(verbose_name='Fecha de Cita')
    hora_cita_estimada = models.TimeField(blank=True, null=True, verbose_name='Hora Estimada')
    hora_entrada = models.DateTimeField(blank=True, null=True, verbose_name='Hora Real de Entrada')
    hora_salida = models.DateTimeField(blank=True, null=True, verbose_name='Hora Real de Salida')
    estado = models.CharField(max_length=20, choices=ESTADOS, default='PRE_REGISTRADO', verbose_name='Estado')
    tipo_ingreso = models.CharField(max_length=15, choices=TIPOS_INGRESO, default='PEATONAL', verbose_name='Tipo de Ingreso')
    numero_acompanantes = models.PositiveSmallIntegerField(default=0, verbose_name='Número de Acompañantes')
    carnet = models.ForeignKey('badges.Carnet', on_delete=models.RESTRICT, null=True, blank=True, related_name='visitas')
    hora_asignacion_carnet = models.DateTimeField(blank=True, null=True)
    hora_devolucion_carnet = models.DateTimeField(blank=True, null=True)
    observaciones_recepcion = models.TextField(blank=True, verbose_name='Observaciones de Recepción')
    observaciones_seguridad = models.TextField(blank=True, verbose_name='Notas de Seguridad')
    creado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='visitas_creadas')
    cerrado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='visitas_cerradas')

    class Meta(SedeModelBase.Meta):
        db_table = 'visita'
        verbose_name = 'Visita'
        verbose_name_plural = 'Visitas'
        indexes = [
            models.Index(fields=['sede', 'estado']),
            models.Index(fields=['sede', 'fecha_cita']),
            models.Index(fields=['codigo_visita']),
        ]

    def __str__(self):
        return f"{self.codigo_visita} - {self.visitante.nombre_completo} ({self.get_estado_display()})"


class Vehiculo(UUIDModel):
    """
    Vehículo independiente para vinculación con visitas y novedades.
    Permite gestión de flota y trazabilidad vehicular independiente.
    """
    organizacion = models.ForeignKey('tenants.Organizacion', on_delete=models.RESTRICT, related_name='vehiculos')
    placa = models.CharField(max_length=20, verbose_name='Placa / Matrícula')
    marca_modelo = models.CharField(max_length=80, blank=True, verbose_name='Marca y Modelo')
    color = models.CharField(max_length=40, blank=True, verbose_name='Color')
    tipo = models.CharField(max_length=30, blank=True, verbose_name='Tipo (Auto, Moto, Camión, etc.)')
    propietario = models.CharField(max_length=150, blank=True, verbose_name='Propietario / Conductor Habitual')
    activo = models.BooleanField(default=True, verbose_name='Activo')
    
    class Meta(UUIDModel.Meta):
        db_table = 'vehiculo'
        verbose_name = 'Vehículo'
        verbose_name_plural = 'Vehículos'
        constraints = [
            models.UniqueConstraint(fields=['organizacion', 'placa'], name='uq_vehiculo_org_placa')
        ]
        indexes = [
            models.Index(fields=['organizacion', 'placa']),
        ]
    
    def __str__(self):
        return f"{self.placa} - {self.marca_modelo or 'Sin modelo'}"


class SeedNacionalPadron(models.Model):
    """Padrón/Seed Nacional cacheado en LAN para autocompletado instantáneo en contingencia."""
    cedula = models.CharField(max_length=25, primary_key=True)
    tipo_doc = models.CharField(max_length=5, default='V')
    nombres = models.CharField(max_length=100)
    apellidos = models.CharField(max_length=100)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'seed_nacional_padron'
        verbose_name = 'Seed Nacional'
        verbose_name_plural = 'Seed Nacional'

    def __str__(self):
        return f"{self.cedula} - {self.nombres} {self.apellidos}"


class OutboxSyncLog(models.Model):
    """Registro de eventos offline sincronizados desde PWAs de garita (Patrón Outbox)."""
    ESTADOS_SYNC = [
        ('SYNCED', 'Sincronizado'),
        ('CONFLICT', 'Conflicto Conciliado'),
        ('REJECTED', 'Rechazado'),
    ]
    evento_id = models.UUIDField(primary_key=True)
    sede = models.ForeignKey('tenants.Sede', on_delete=models.CASCADE, related_name='outbox_logs')
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    tipo_evento = models.CharField(max_length=40)
    payload = models.JSONField(default=dict)
    estado_sync = models.CharField(max_length=20, choices=ESTADOS_SYNC, default='SYNCED')
    detalle_conflicto = models.TextField(blank=True, default='')
    timestamp_local = models.DateTimeField()
    procesado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'outbox_sync_log'
        verbose_name = 'Log Sync Outbox'
        verbose_name_plural = 'Logs Sync Outbox'
        indexes = [
            models.Index(fields=['sede', 'procesado_en']),
        ]


class MarcaVehiculo(TimeStampedModel):
    """Catálogo de marcas de vehículos agrupadas por tipo (Automóvil, Camioneta, SUV, Moto, Carga)."""
    TIPOS_VEHICULO = [
        ('AUTOMOVIL', 'Automóvil'),
        ('CAMIONETA', 'Camioneta / Pickup'),
        ('SUV', 'SUV / Rústico'),
        ('MOTO', 'Motocicleta'),
        ('CARGA', 'Carga / Camión'),
        ('OTRO', 'Otro'),
    ]

    tipo_vehiculo = models.CharField(
        max_length=20,
        choices=TIPOS_VEHICULO,
        default='AUTOMOVIL',
        db_index=True,
        verbose_name='Tipo de Vehículo',
    )
    nombre = models.CharField(max_length=60, verbose_name='Marca')
    activa = models.BooleanField(default=True)

    class Meta(TimeStampedModel.Meta):
        db_table = 'catalogo_marca_vehiculo'
        verbose_name = 'Marca de Vehículo'
        verbose_name_plural = 'Marcas de Vehículos'
        ordering = ['tipo_vehiculo', 'nombre']
        constraints = [
            models.UniqueConstraint(fields=['tipo_vehiculo', 'nombre'], name='uq_marca_tipo_nombre')
        ]

    def save(self, *args, **kwargs):
        self.nombre = ' '.join((self.nombre or '').split())
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.nombre} ({self.get_tipo_vehiculo_display()})"


class ModeloVehiculo(TimeStampedModel):
    """Catálogo de modelos pertenecientes a una MarcaVehiculo."""
    marca = models.ForeignKey(MarcaVehiculo, on_delete=models.CASCADE, related_name='modelos')
    nombre = models.CharField(max_length=80, verbose_name='Modelo')
    activo = models.BooleanField(default=True)

    class Meta(TimeStampedModel.Meta):
        db_table = 'catalogo_modelo_vehiculo'
        verbose_name = 'Modelo de Vehículo'
        verbose_name_plural = 'Modelos de Vehículos'
        ordering = ['nombre']
        constraints = [
            models.UniqueConstraint(fields=['marca', 'nombre'], name='uq_modelo_marca_nombre')
        ]

    def save(self, *args, **kwargs):
        self.nombre = ' '.join((self.nombre or '').split())
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.marca.nombre} {self.nombre}"
