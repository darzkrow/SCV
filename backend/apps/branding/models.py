"""
Modelos para el Sistema de Diseño y Temas (Design System).
Permite personalización de identidad visual por organización y sede.
"""
import uuid
from django.db import models
from django.conf import settings
from apps.core.models import UUIDModel, TimeStampedModel
from apps.tenants.models import Organizacion, Sede


class TemaOrganizacion(TimeStampedModel, UUIDModel):
    """
    Tema a nivel de toda la organización — es el fallback para todas las sedes.
    Solo super_admin puede gestionar esto.
    """
    
    organizacion = models.OneToOneField(
        Organizacion,
        on_delete=models.CASCADE,
        related_name='tema',
        verbose_name='Organización'
    )
    
    # === IDENTIDAD TEXTUAL ===
    nombre_corto = models.CharField(
        max_length=30,
        default='SCGV',
        help_text='Nombre visible en UI header (ej. "Hidroven")'
    )
    nombre_completo = models.CharField(
        max_length=100,
        default='Sistema de Control y Gestión de Visitantes',
        help_text='Razón social legal para documentos oficiales'
    )
    nombre_sistema = models.CharField(
        max_length=50,
        default='SCGV',
        help_text='Nombre del sistema (permite white-label)'
    )
    slogan = models.CharField(
        max_length=150,
        blank=True,
        default='',
        help_text='Eslogan o misión (aparece en login)'
    )
    
    # === PALETA DE COLORES (Hex #RRGGBB) ===
    color_primary = models.CharField(
        max_length=7,
        default='#1e3a5f',
        help_text='Color principal: botones, links, acentos'
    )
    color_primary_dark = models.CharField(
        max_length=7,
        default='#152a47',
        help_text='Hover states (más oscuro)'
    )
    color_primary_light = models.CharField(
        max_length=7,
        default='#e8eef7',
        help_text='Backgrounds suaves, badges (más claro)'
    )
    color_surface = models.CharField(
        max_length=7,
        default='#f8fafc',
        help_text='Fondo general de la app'
    )
    color_surface_card = models.CharField(
        max_length=7,
        default='#ffffff',
        help_text='Fondo de tarjetas y paneles'
    )
    color_text_primary = models.CharField(
        max_length=7,
        default='#1e293b',
        help_text='Texto principal'
    )
    color_text_secondary = models.CharField(
        max_length=7,
        default='#64748b',
        help_text='Texto secundario / captions'
    )
    color_border = models.CharField(
        max_length=7,
        default='#e2e8f0',
        help_text='Bordes de inputs, separadores'
    )
    color_danger = models.CharField(
        max_length=7,
        default='#dc2626',
        help_text='Errores, alertas críticas (restringido a rojo)'
    )
    color_success = models.CharField(
        max_length=7,
        default='#16a34a',
        help_text='Confirmaciones, estados positivos'
    )
    color_warning = models.CharField(
        max_length=7,
        default='#d97706',
        help_text='Advertencias'
    )
    
    # === TIPOGRAFÍA ===
    FUENTES_PERMITIDAS = [
        ('inter', 'Inter'),
        ('roboto', 'Roboto'),
        ('open-sans', 'Open Sans'),
        ('source-sans-3', 'Source Sans 3'),
        ('noto-sans', 'Noto Sans'),
        ('ibm-plex-sans', 'IBM Plex Sans'),
        ('nunito', 'Nunito'),
        ('lato', 'Lato'),
        ('raleway', 'Raleway'),
        ('plus-jakarta', 'Plus Jakarta Sans'),
    ]
    
    fuente_principal = models.CharField(
        max_length=30,
        choices=FUENTES_PERMITIDAS,
        default='inter',
        help_text='Fuente principal (Google Fonts)'
    )
    tamano_base_px = models.PositiveSmallIntegerField(
        default=15,
        help_text='Tamaño base en px (14-16)'
    )
    
    # === MODO OSCURO ===
    MODOS_OSCURO = [
        ('light', 'Siempre Claro'),
        ('dark', 'Siempre Oscuro'),
        ('system', 'Seguir Sistema Operativo'),
    ]
    modo_oscuro_default = models.CharField(
        max_length=10,
        choices=MODOS_OSCURO,
        default='light',
        help_text='Modo por defecto para todos los usuarios'
    )
    
    # === IMÁGENES DE MARCA (FileField → Storage AES-256) ===
    logo_principal = models.FileField(
        upload_to='branding/logos/',
        null=True,
        blank=True,
        help_text='Logo principal (PNG/SVG, máx 500KB)'
    )
    logo_reducido = models.FileField(
        upload_to='branding/logos/',
        null=True,
        blank=True,
        help_text='Logo reducido / isotipo (PNG/SVG, máx 200KB)'
    )
    favicon = models.FileField(
        upload_to='branding/favicons/',
        null=True,
        blank=True,
        help_text='Favicon (ICO/PNG 32x32, máx 50KB)'
    )
    bg_login = models.FileField(
        upload_to='branding/backgrounds/',
        null=True,
        blank=True,
        help_text='Imagen de fondo de login (JPG/PNG, máx 2MB)'
    )
    
    # === METADATA ===
    actualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='temas_org_editados',
        verbose_name='Actualizado por'
    )
    
    class Meta:
        db_table = 'tema_organizacion'
        verbose_name = 'Tema de Organización'
        verbose_name_plural = 'Temas de Organización'
    
    def __str__(self):
        return f"Tema: {self.organizacion.nombre} ({self.nombre_corto})"
    
    def to_tokens_dict(self) -> dict:
        """Convierte el modelo a dict de tokens para la API pública."""
        return {
            'colorPrimary': self.color_primary,
            'colorPrimaryDark': self.color_primary_dark,
            'colorPrimaryLight': self.color_primary_light,
            'colorSurface': self.color_surface,
            'colorSurfaceCard': self.color_surface_card,
            'colorTextPrimary': self.color_text_primary,
            'colorTextSecondary': self.color_text_secondary,
            'colorBorder': self.color_border,
            'colorDanger': self.color_danger,
            'colorSuccess': self.color_success,
            'colorWarning': self.color_warning,
            'fontFamily': self.fuente_principal,
            'fontSizeBase': f'{self.tamano_base_px}px',
            'nombreCorto': self.nombre_corto,
            'nombreCompleto': self.nombre_completo,
            'nombreSistema': self.nombre_sistema,
            'slogan': self.slogan,
            'modoOscuro': self.modo_oscuro_default,
            'urlLogoPrincipal': self.logo_principal.url if self.logo_principal else '',
            'urlLogoReducido': self.logo_reducido.url if self.logo_reducido else '',
            'urlFavicon': self.favicon.url if self.favicon else '',
            'urlBgLogin': self.bg_login.url if self.bg_login else '',
        }


class TemaSede(TimeStampedModel, UUIDModel):
    """
    Override de tema para una sede específica.
    Solo los campos con valor sobrescriben el TemaOrganizacion.
    Campos nulos = heredar de la organización.
    """
    
    sede = models.OneToOneField(
        Sede,
        on_delete=models.CASCADE,
        related_name='tema',
        verbose_name='Sede'
    )
    
    # === IDENTIDAD TEXTUAL DE LA SEDE (opcionales) ===
    nombre_sede_display = models.CharField(
        max_length=50,
        blank=True,
        default='',
        help_text='Nombre para mostrar en header (ej. "HV-Central")'
    )
    
    # === SOLO TOKENS QUE LA SEDE QUIERE SOBRESCRIBIR (null = heredar) ===
    color_primary = models.CharField(
        max_length=7,
        blank=True,
        default='',
        help_text='Sobrescribe color principal de la org'
    )
    color_primary_dark = models.CharField(
        max_length=7,
        blank=True,
        default='',
        help_text='Sobrescribe hover state'
    )
    color_primary_light = models.CharField(
        max_length=7,
        blank=True,
        default='',
        help_text='Sobrescribe background suave'
    )
    color_surface = models.CharField(
        max_length=7,
        blank=True,
        default='',
        help_text='Sobrescribe fondo general'
    )
    
    # === LOGO PROPIO DE LA SEDE (opcional) ===
    logo_principal = models.FileField(
        upload_to='branding/sedes/',
        null=True,
        blank=True,
        help_text='Logo propio de la sede (si tiene identidad diferenciada)'
    )
    
    # === METADATA ===
    actualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='temas_sede_editados',
        verbose_name='Actualizado por'
    )
    
    class Meta:
        db_table = 'tema_sede'
        verbose_name = 'Tema de Sede'
        verbose_name_plural = 'Temas de Sede'
    
    def __str__(self):
        return f"Tema Sede: {self.sede.codigo} - {self.sede.nombre}"
    
    def get_override_dict(self) -> dict:
        """Retorna solo los campos que tienen valor (no vacíos) para merge."""
        override = {}
        if self.nombre_sede_display:
            override['nombreSedeDisplay'] = self.nombre_sede_display
        if self.color_primary:
            override['colorPrimary'] = self.color_primary
        if self.color_primary_dark:
            override['colorPrimaryDark'] = self.color_primary_dark
        if self.color_primary_light:
            override['colorPrimaryLight'] = self.color_primary_light
        if self.color_surface:
            override['colorSurface'] = self.color_surface
        if self.logo_principal:
            override['urlLogoPrincipal'] = self.logo_principal.url
        return override