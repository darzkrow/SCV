from django.db import models
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from apps.core.models import UUIDModel, TimeStampedModel


class Organizacion(TimeStampedModel):
    """Tenant raíz: Representa a la institución titular (ej. Hidroven)."""
    nombre = models.CharField(max_length=150, verbose_name='Nombre de la Organización')
    rif = models.CharField(max_length=20, unique=True, verbose_name='RIF / Identificador Fiscal')
    activa = models.BooleanField(default=True, verbose_name='Activa')

    class Meta(TimeStampedModel.Meta):
        db_table = 'organizacion'
        verbose_name = 'Organización'
        verbose_name_plural = 'Organizaciones'

    def __str__(self):
        return f"{self.nombre} ({self.rif})"


class Sede(TimeStampedModel):
    """Tenant operativo: Unidad física de aislamiento y control de acceso (Sede Principal o Sucursal/Oficina)."""
    TIPOS_SEDE = [
        ('PRINCIPAL', 'Sede Principal'),
        ('SUCURSAL', 'Sucursal / Oficina'),
    ]

    organizacion = models.ForeignKey(Organizacion, on_delete=models.RESTRICT, related_name='sedes')
    codigo = models.CharField(max_length=10, verbose_name='Código Mnemónico (Ej. DC-01, DC-02)')
    nombre = models.CharField(max_length=120, verbose_name='Nombre de la Sede')
    tipo_sede = models.CharField(
        max_length=15,
        choices=TIPOS_SEDE,
        default='PRINCIPAL',
        verbose_name='Tipo de Sede',
    )
    sede_principal = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sucursales',
        verbose_name='Sede Principal',
    )
    prefijo_carnet = models.CharField(
        max_length=10,
        blank=True,
        default='',
        verbose_name='Prefijo de Carnet (Ej. DC, MI)',
    )
    direccion = models.TextField(verbose_name='Dirección Física')
    ciudad = models.CharField(max_length=80, verbose_name='Ciudad')
    estado = models.CharField(max_length=80, verbose_name='Estado / Región')
    latitud = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        verbose_name='Latitud',
    )
    longitud = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        verbose_name='Longitud',
    )
    timezone = models.CharField(max_length=50, default='America/Caracas', verbose_name='Zona Horaria')
    activa = models.BooleanField(default=True, verbose_name='Activa')

    class Meta(TimeStampedModel.Meta):
        db_table = 'sede'
        verbose_name = 'Sede'
        verbose_name_plural = 'Sedes'
        constraints = [
            models.UniqueConstraint(fields=['organizacion', 'codigo'], name='uq_sede_org_codigo')
        ]

    def __str__(self):
        return f"{self.codigo} - {self.nombre}"


class AreaFuncional(UUIDModel):
    """Catálogo maestro de unidades funcionales (RRHH, Tecnología, Administración, etc.)."""
    NATURALEZAS = [
        ('CENTRAL', 'Central'),
        ('DESCONCENTRADA', 'Desconcentrada'),
        ('DESCENTRALIZADA', 'Descentralizada'),
        ('ADJUNTA', 'Adjunta'),
    ]
    organizacion = models.ForeignKey(Organizacion, on_delete=models.RESTRICT, related_name='areas_funcionales')
    codigo = models.CharField(max_length=20)
    nombre = models.CharField(max_length=120)
    naturaleza = models.CharField(max_length=20, choices=NATURALEZAS, default='CENTRAL')
    activa = models.BooleanField(default=True)

    class Meta(UUIDModel.Meta):
        db_table = 'area_funcional'
        verbose_name = 'Área Funcional'
        verbose_name_plural = 'Áreas Funcionales'
        constraints = [
            models.UniqueConstraint(fields=['organizacion', 'codigo'], name='uq_area_org_codigo')
        ]

    def __str__(self):
        return f"{self.codigo} - {self.nombre} ({self.naturaleza})"


class SedeUnidad(UUIDModel):
    """Presencia territorial: vincula un Área Funcional con una Sede física específica."""
    sede = models.ForeignKey(Sede, on_delete=models.CASCADE, related_name='unidades_funcionales')
    area = models.ForeignKey(AreaFuncional, on_delete=models.RESTRICT, related_name='presencias_territoriales')
    nombre_local = models.CharField(max_length=180)
    piso_ubicacion = models.CharField(max_length=60, blank=True, default='')
    activa = models.BooleanField(default=True)

    class Meta(UUIDModel.Meta):
        db_table = 'sede_unidad'
        verbose_name = 'Unidad en Sede'
        verbose_name_plural = 'Unidades en Sedes'
        constraints = [
            models.UniqueConstraint(fields=['sede', 'area'], name='uq_sede_unidad_sede_area')
        ]

    def __str__(self):
        return f"{self.nombre_local} ({self.sede.codigo})"


class Departamento(UUIDModel):
    """Catálogo estanco de departamentos por sede física."""
    sede = models.ForeignKey(Sede, on_delete=models.CASCADE, related_name='departamentos')
    codigo = models.CharField(max_length=20, verbose_name='Código Interno')
    nombre = models.CharField(max_length=100, verbose_name='Nombre del Departamento')
    activo = models.BooleanField(default=True, verbose_name='Activo')

    class Meta(UUIDModel.Meta):
        db_table = 'departamento'
        verbose_name = 'Departamento'
        verbose_name_plural = 'Departamentos'
        constraints = [
            models.UniqueConstraint(fields=['sede', 'codigo'], name='uq_dep_sede_codigo')
        ]

    def __str__(self):
        return f"{self.nombre} ({self.sede.codigo})"


class UsuarioManager(BaseUserManager):
    def create_user(self, username, email, password=None, **extra_fields):
        if not username:
            raise ValueError('El nombre de usuario es obligatorio.')
        if not email:
            raise ValueError('El correo electrónico es obligatorio.')
        email = self.normalize_email(email)
        user = self.model(username=username, email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, username, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('rol_global', 'super_admin')
        return self.create_user(username, email, password, **extra_fields)


class Usuario(AbstractBaseUser, PermissionsMixin, UUIDModel):
    """Usuario del sistema con soporte para roles multi-sede."""
    ROLES_GLOBALES = [
        ('super_admin', 'Super Administrador Global'),
        ('auditor_global', 'Auditor Global'),
        ('por_sede', 'Operador por Sede'),
    ]

    organizacion = models.ForeignKey(
        Organizacion,
        on_delete=models.RESTRICT,
        related_name='usuarios',
        null=True,
        blank=True
    )
    departamento = models.ForeignKey(
        Departamento,
        on_delete=models.SET_NULL,
        related_name='usuarios',
        null=True,
        blank=True,
        verbose_name='Departamento Asignado'
    )
    username = models.CharField(max_length=50, unique=True, verbose_name='Usuario')
    email = models.EmailField(max_length=150, unique=True, verbose_name='Correo Electrónico')
    nombre_completo = models.CharField(max_length=150, blank=True, verbose_name='Nombre Completo')
    cargo = models.CharField(max_length=120, blank=True, default='', verbose_name='Cargo')
    jefe_inmediato = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='subordinados',
        verbose_name='Jefe Inmediato (Anfitrión)',
    )
    rol_global = models.CharField(
        max_length=20,
        choices=ROLES_GLOBALES,
        default='por_sede',
        verbose_name='Rol Global'
    )
    is_active = models.BooleanField(default=True, verbose_name='Activo')
    is_staff = models.BooleanField(default=False, verbose_name='Acceso Staff')
    creado_en = models.DateTimeField(auto_now_add=True)

    groups = models.ManyToManyField(
        'auth.Group',
        verbose_name='Grupos',
        blank=True,
        help_text='Los grupos a los que pertenece este usuario.',
        related_name="usuario_set",
        related_query_name="usuario",
    )
    user_permissions = models.ManyToManyField(
        'auth.Permission',
        verbose_name='Permisos de usuario',
        blank=True,
        help_text='Permisos específicos para este usuario.',
        related_name="usuario_set",
        related_query_name="usuario",
    )

    objects = UsuarioManager()

    USERNAME_FIELD = 'username'
    REQUIRED_FIELDS = ['email']

    class Meta(UUIDModel.Meta):
        db_table = 'usuario'
        verbose_name = 'Usuario'
        verbose_name_plural = 'Usuarios'

    def get_full_name(self):
        return self.nombre_completo or self.username

    def get_short_name(self):
        return self.nombre_completo.split()[0] if self.nombre_completo else self.username

    def __str__(self):
        return f"{self.username} ({self.get_rol_global_display()})"


class UsuarioSede(UUIDModel):
    """Asignación de roles específicos por cada sede física autorizada, con overrides granulares."""
    ROLES_SEDE = [
        ('admin_sede', 'Administrador de Sede'),
        ('recepcion', 'Recepción / Mostrador'),
        ('recepcion_lectura', 'Recepción (Solo Lectura)'),
        ('seguridad', 'Seguridad y Vigilancia'),
        ('auditor_local', 'Auditor Local'),
        ('anfitrion', 'Anfitrión de Departamento'),
    ]

    TIPOS_ALCANCE = [
        ('GLOBAL', 'Global (Nivel Central)'),
        ('ESTADO', 'Por Estado / Entidad'),
        ('SEDE', 'Por Sede Física y Hijos'),
        ('AREA_FUNCIONAL', 'Por Área Funcional (Transversal)'),
        ('OFICINA_LOCAL', 'Por Oficina Local Puntual'),
    ]

    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='sedes_asignadas')
    sede = models.ForeignKey(Sede, on_delete=models.CASCADE, related_name='operadores')
    rol = models.CharField(max_length=40, verbose_name='Rol en Sede')
    tipo_alcance = models.CharField(max_length=20, choices=TIPOS_ALCANCE, default='SEDE')
    estado_alcance = models.CharField(max_length=80, blank=True, default='')
    area = models.ForeignKey(AreaFuncional, on_delete=models.SET_NULL, null=True, blank=True, related_name='asignaciones_usuarios')
    sede_unidad = models.ForeignKey(SedeUnidad, on_delete=models.SET_NULL, null=True, blank=True, related_name='asignaciones_usuarios')
    permisos_extra = models.JSONField(
        default=list,
        blank=True,
        verbose_name='Permisos Adicionales',
        help_text='Permisos granulares añadidos exclusivamente a este usuario en esta sede.',
    )
    permisos_denegados = models.JSONField(
        default=list,
        blank=True,
        verbose_name='Permisos Denegados',
        help_text='Permisos del rol revocados exclusivamente para este usuario en esta sede.',
    )

    class Meta(UUIDModel.Meta):
        db_table = 'usuario_sede'
        verbose_name = 'Rol de Usuario en Sede'
        verbose_name_plural = 'Roles de Usuario en Sedes'
        constraints = [
            models.UniqueConstraint(fields=['usuario', 'sede'], name='uq_usuario_sede')
        ]

    def __str__(self):
        return f"{self.usuario.username} -> {self.sede.codigo} [{self.rol}]"


class RolPermiso(UUIDModel):
    """
    Plantilla parametrizable de permisos por rol (global o por organización).
    Si organizacion es NULL, actúa como plantilla base del sistema (precargada por fixture).
    """
    organizacion = models.ForeignKey(
        Organizacion,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='roles_permisos',
    )
    rol = models.CharField(max_length=40, verbose_name='Código de Rol')
    nombre_display = models.CharField(max_length=80, verbose_name='Nombre Visible')
    descripcion = models.TextField(blank=True, default='')
    permisos = models.JSONField(default=list, verbose_name='Lista de Permisos')
    es_sistema = models.BooleanField(default=False)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta(UUIDModel.Meta):
        db_table = 'rol_permiso'
        verbose_name = 'Rol y Permisos'
        verbose_name_plural = 'Roles y Permisos'
        constraints = [
            models.UniqueConstraint(fields=['organizacion', 'rol'], name='uq_rol_permiso_org_rol')
        ]

    def __str__(self):
        scope = self.organizacion.nombre if self.organizacion else 'SISTEMA'
        return f"{self.rol} ({scope})"


class ConfiguracionSede(UUIDModel):
    """Configuraciones parametrizables específicas de cada sede."""
    sede = models.ForeignKey(Sede, on_delete=models.CASCADE, related_name='configuraciones')
    clave = models.CharField(max_length=60, verbose_name='Clave de Configuración')
    valor = models.JSONField(verbose_name='Valor JSON')
    descripcion = models.TextField(blank=True, verbose_name='Descripción')
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta(UUIDModel.Meta):
        db_table = 'configuracion_sede'
        verbose_name = 'Configuración de Sede'
        verbose_name_plural = 'Configuraciones de Sede'
        constraints = [
            models.UniqueConstraint(fields=['sede', 'clave'], name='uq_config_sede_clave')
        ]

    def __str__(self):
        return f"{self.sede.codigo}: {self.clave}"


class OrganizacionConfig(UUIDModel):
    """Configuración white-label a nivel organización (tenant raíz)"""
    organizacion = models.OneToOneField(
        Organizacion, on_delete=models.CASCADE, related_name='configuracion_wl'
    )
    
    # === BRANDING ===
    nombre_corto = models.CharField(max_length=50, help_text="Nombre visible en UI header")
    nombre_completo = models.CharField(max_length=150, help_text="Razón social legal")
    logo_url = models.URLField(blank=True, help_text="Logo SVG/PNG transparente, máx 200KB")
    favicon_url = models.URLField(blank=True)
    color_primario = models.CharField(max_length=7, default='#1E3A8A', help_text="Hex #RRGGBB")
    color_secundario = models.CharField(max_length=7, default='#3B82F6')
    color_acento = models.CharField(max_length=7, default='#10B981')
    color_fondo = models.CharField(max_length=7, default='#F8FAFC')
    color_texto = models.CharField(max_length=7, default='#1E293B')
    fuente_url = models.URLField(blank=True, help_text="Google Fonts o self-hosted")
    
    # === DOMINIO PERSONALIZADO ===
    dominio_personalizado = models.CharField(
        max_length=100, blank=True, unique=True,
        help_text="Ej: visitantes.universidad.edu.ve | Requiere DNS CNAME + TLS"
    )
    subdominio_default = models.CharField(
        max_length=50, blank=True,
        help_text="Subdominio en plataforma principal: cliente.scgv.gob.ve"
    )
    
    # === LEGAL / COMPLIANCE ===
    pais_codigo_iso = models.CharField(max_length=2, default='VE', help_text="ISO 3166-1 alpha-2")
    zona_horaria_default = models.CharField(max_length=50, default='America/Caracas')
    formato_hora_12h = models.BooleanField(default=True)
    idiomas_soportados = models.JSONField(default=list, help_text="['es-VE', 'en-US', 'pt-BR']")
    idioma_default = models.CharField(max_length=10, default='es-VE')
    
    # Tipos de documento válidos por país
    tipos_documento_validos = models.JSONField(
        default=dict, 
        help_text='{"V": "Venezolano", "E": "Extranjero", "P": "Pasaporte"}'
    )
    regex_documento_por_tipo = models.JSONField(
        default=dict,
        help_text='{"V": "^V-\\d{7,8}$", "P": "^P-[A-Z0-9]{6,9}$"}'
    )
    prefijos_telefono_permitidos = models.JSONField(
        default=list, help_text='["+58", "+1", "+34"]'
    )
    
    # === RETENCIÓN DE DATOS ===
    retencion_fotos_dias = models.PositiveIntegerField(default=365)
    retencion_visitas_dias = models.PositiveIntegerField(default=2555)  # 7 años
    retencion_auditoria_dias = models.PositiveIntegerField(default=2555)
    retencion_novedades_dias = models.PositiveIntegerField(default=1095)  # 3 años
    anonimizar_despues_retencion = models.BooleanField(default=True)
    
    # === LÍMITES OPERATIVOS ===
    max_visitas_dia_por_sede = models.PositiveIntegerField(default=1000)
    max_carnets_por_sede = models.PositiveIntegerField(default=500)
    tiempo_gracia_alerta_minutos = models.PositiveIntegerField(default=60)
    max_intentos_whatsapp = models.PositiveIntegerField(default=3)
    
    # === INTEGRACIONES ===
    webhook_urls = models.JSONField(default=dict, help_text='{"visita_creada": "https://...", "checkin": "https://..."}')
    api_keys_externas = models.JSONField(default=dict, blank=True)  # Cifradas
    
    # === METADATA ===
    actualizado_en = models.DateTimeField(auto_now=True)
    actualizado_por = models.ForeignKey('Usuario', on_delete=models.SET_NULL, null=True, related_name='+')

    class Meta:
        db_table = 'organizacion_config'
        verbose_name = 'Configuración White-Label Organización'


class AreaSede(UUIDModel):
    """
    Áreas o zonas físicas dentro de una sede (ej. Garita Principal, Sector Norte, etc.).
    Usado para ubicar novedades, incidentes, estacionamiento, etc.
    """
    sede = models.ForeignKey(Sede, on_delete=models.CASCADE, related_name='areas')
    nombre = models.CharField(max_length=100, verbose_name='Nombre del Área')
    codigo = models.CharField(max_length=20, verbose_name='Código Interno')
    descripcion = models.TextField(blank=True, verbose_name='Descripción')
    activo = models.BooleanField(default=True, verbose_name='Activo')
    
    class Meta(UUIDModel.Meta):
        db_table = 'area_sede'
        verbose_name = 'Área de Sede'
        verbose_name_plural = 'Áreas de Sede'
        constraints = [
            models.UniqueConstraint(fields=['sede', 'codigo'], name='uq_area_sede_codigo')
        ]
        ordering = ['nombre']
    
    def __str__(self):
        return f"{self.nombre} ({self.sede.codigo})"


class UserThemeConfig(UUIDModel):
    """Preferencias individuales de apariencia y tema visual por usuario."""
    MODES = [
        ('light', 'Claro'),
        ('dark', 'Oscuro'),
        ('system', 'Sistema'),
    ]
    RADII = [
        ('sm', 'Recto (4px)'),
        ('md', 'Moderno (12px)'),
        ('lg', 'Suave (20px)'),
    ]
    DENSITIES = [
        ('compact', 'Compacta'),
        ('spacious', 'Espaciosa'),
    ]

    usuario = models.OneToOneField(Usuario, on_delete=models.CASCADE, related_name='theme_config')
    preset_id = models.CharField(max_length=50, default='corporate-blue')
    mode = models.CharField(max_length=10, choices=MODES, default='system')
    primary_color = models.CharField(max_length=16, default='#1e3a8a')
    border_radius = models.CharField(max_length=10, choices=RADII, default='md')
    density = models.CharField(max_length=15, choices=DENSITIES, default='spacious')
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta(UUIDModel.Meta):
        db_table = 'user_theme_config'
        verbose_name = 'Tema de Usuario'
        verbose_name_plural = 'Temas de Usuarios'

    def __str__(self):
        return f"{self.usuario.username} ({self.preset_id} / {self.mode})"
