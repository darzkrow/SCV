"""
Serializers para el módulo Branding.
Incluyen validación WCAG 2.1 AA, validación de imágenes y merge de temas.
"""
from rest_framework import serializers
from django.core.exceptions import ValidationError
from apps.branding.models import TemaOrganizacion, TemaSede
from apps.branding.validators import (
    BrandingImageValidator, validate_color_contrast,
    validate_hex_color, validate_font_size
)
from apps.branding.services import SYSTEM_DEFAULTS


# ==============================================================================
# VALIDADORES PERSONALIZADOS PARA SERIALIZERS
# ==============================================================================

class HexColorField(serializers.CharField):
    """Campo para colores hex #RRGGBB."""
    def __init__(self, **kwargs):
        kwargs.setdefault('max_length', 7)
        super().__init__(**kwargs)
    
    def to_internal_value(self, data):
        value = super().to_internal_value(data)
        if value and not value.startswith('#'):
            value = f'#{value.lstrip("#")}'
        validate_hex_color(value)
        return value.lower()


class FontSizeField(serializers.IntegerField):
    """Campo para tamaño de fuente base (14-16)."""
    def __init__(self, **kwargs):
        kwargs.setdefault('min_value', 14)
        kwargs.setdefault('max_value', 16)
        super().__init__(**kwargs)


# ==============================================================================
# SERIALIZER BASE PARA TEMAS
# ==============================================================================

class TemaBaseSerializer(serializers.Serializer):
    """Campos base comunes a TemaOrganizacion y TemaSede."""
    
    # Identidad textual
    nombre_corto = serializers.CharField(max_length=30, required=False, allow_blank=True)
    nombre_completo = serializers.CharField(max_length=100, required=False, allow_blank=True)
    nombre_sistema = serializers.CharField(max_length=50, required=False, allow_blank=True)
    slogan = serializers.CharField(max_length=150, required=False, allow_blank=True)
    nombre_sede_display = serializers.CharField(max_length=50, required=False, allow_blank=True)
    
    # Paleta de colores
    color_primary = HexColorField(required=False, allow_blank=True)
    color_primary_dark = HexColorField(required=False, allow_blank=True)
    color_primary_light = HexColorField(required=False, allow_blank=True)
    color_surface = HexColorField(required=False, allow_blank=True)
    color_surface_card = HexColorField(required=False, allow_blank=True)
    color_text_primary = HexColorField(required=False, allow_blank=True)
    color_text_secondary = HexColorField(required=False, allow_blank=True)
    color_border = HexColorField(required=False, allow_blank=True)
    color_danger = HexColorField(required=False, allow_blank=True)
    color_success = HexColorField(required=False, allow_blank=True)
    color_warning = HexColorField(required=False, allow_blank=True)
    
    # Tipografía
    fuente_principal = serializers.ChoiceField(
        choices=TemaOrganizacion.FUENTES_PERMITIDAS,
        required=False
    )
    tamano_base_px = FontSizeField(required=False)
    
    # Modo oscuro
    modo_oscuro_default = serializers.ChoiceField(
        choices=TemaOrganizacion.MODOS_OSCURO,
        required=False
    )
    
    # Imágenes (solo URLs en respuesta, upload vía endpoints separados)
    url_logo_principal = serializers.URLField(read_only=True, source='logo_principal.url')
    url_logo_reducido = serializers.URLField(read_only=True, source='logo_reducido.url')
    url_favicon = serializers.URLField(read_only=True, source='favicon.url')
    url_bg_login = serializers.URLField(read_only=True, source='bg_login.url')


# ==============================================================================
# SERIALIZERS PARA TEMA ORGANIZACIÓN
# ==============================================================================

class TemaOrganizacionSerializer(serializers.ModelSerializer):
    """Serializer completo para TemaOrganizacion (lectura/escritura)."""
    
    # Override campos para validación
    color_primary = HexColorField(required=False)
    color_primary_dark = HexColorField(required=False)
    color_primary_light = HexColorField(required=False)
    color_surface = HexColorField(required=False)
    color_surface_card = HexColorField(required=False)
    color_text_primary = HexColorField(required=False)
    color_text_secondary = HexColorField(required=False)
    color_border = HexColorField(required=False)
    color_danger = HexColorField(required=False)
    color_success = HexColorField(required=False)
    color_warning = HexColorField(required=False)
    tamano_base_px = FontSizeField(required=False)
    
    # URLs de imágenes (solo lectura)
    url_logo_principal = serializers.SerializerMethodField()
    url_logo_reducido = serializers.SerializerMethodField()
    url_favicon = serializers.SerializerMethodField()
    url_bg_login = serializers.SerializerMethodField()
    
    # Validación WCAG (solo lectura, resultado de validación)
    contraste_validacion = serializers.SerializerMethodField()
    
    class Meta:
        model = TemaOrganizacion
        fields = [
            'id', 'organizacion',
            'nombre_corto', 'nombre_completo', 'nombre_sistema', 'slogan',
            'color_primary', 'color_primary_dark', 'color_primary_light',
            'color_surface', 'color_surface_card', 'color_text_primary',
            'color_text_secondary', 'color_border', 'color_danger',
            'color_success', 'color_warning',
            'fuente_principal', 'tamano_base_px', 'modo_oscuro_default',
            'logo_principal', 'logo_reducido', 'favicon', 'bg_login',
            'url_logo_principal', 'url_logo_reducido', 'url_favicon', 'url_bg_login',
            'contraste_validacion',
            'actualizado_por', 'actualizado_en',
        ]
        read_only_fields = ['id', 'organizacion', 'actualizado_por', 'actualizado_en',
                           'url_logo_principal', 'url_logo_reducido', 'url_favicon', 'url_bg_login',
                           'contraste_validacion']
    
    def get_url_logo_principal(self, obj):
        return obj.logo_principal.url if obj.logo_principal else ''
    
    def get_url_logo_reducido(self, obj):
        return obj.logo_reducido.url if obj.logo_reducido else ''
    
    def get_url_favicon(self, obj):
        return obj.favicon.url if obj.favicon else ''
    
    def get_url_bg_login(self, obj):
        return obj.bg_login.url if obj.bg_login else ''
    
    def get_contraste_validacion(self, obj):
        """Valida contraste WCAG AA para la paleta actual."""
        return validate_color_contrast(
            obj.color_primary,
            obj.color_surface,
            obj.color_text_primary
        )
    
    def validate(self, attrs):
        """Validación cruzada de contraste WCAG AA."""
        # Obtener valores (nuevos o actuales)
        color_primary = attrs.get('color_primary', getattr(self.instance, 'color_primary', SYSTEM_DEFAULTS['colorPrimary']))
        color_surface = attrs.get('color_surface', getattr(self.instance, 'color_surface', SYSTEM_DEFAULTS['colorSurface']))
        color_text_primary = attrs.get('color_text_primary', getattr(self.instance, 'color_text_primary', SYSTEM_DEFAULTS['colorTextPrimary']))
        
        validation = validate_color_contrast(color_primary, color_surface, color_text_primary)
        if not validation['valid']:
            # No bloqueamos, solo agregamos warning en el response
            # El warning se incluye en contraste_validacion
            pass
        return attrs
    
    def update(self, instance, validated_data):
        # Extraer archivos de imagen
        image_fields = ['logo_principal', 'logo_reducido', 'favicon', 'bg_login']
        for field in image_fields:
            if field in validated_data:
                # La validación de archivo se hace en el validator del modelo
                pass
        
        return super().update(instance, validated_data)


class TemaOrganizacionPreviewSerializer(serializers.Serializer):
    """Serializer para preview (validación sin guardar)."""
    tokens = TemaOrganizacionSerializer()
    
    def validate_tokens(self, value):
        """Valida tokens y retorna validación de contraste."""
        # Reutilizar validación del serializer principal
        serializer = TemaOrganizacionSerializer(data=value, partial=True)
        serializer.is_valid(raise_exception=True)
        
        # Retornar validación de contraste
        color_primary = value.get('color_primary', SYSTEM_DEFAULTS['colorPrimary'])
        color_surface = value.get('color_surface', SYSTEM_DEFAULTS['colorSurface'])
        color_text_primary = value.get('color_text_primary', SYSTEM_DEFAULTS['colorTextPrimary'])
        
        return validate_color_contrast(color_primary, color_surface, color_text_primary)


# ==============================================================================
# SERIALIZERS PARA TEMA SEDE
# ==============================================================================

class TemaSedeSerializer(serializers.ModelSerializer):
    """Serializer para TemaSede (override de sede)."""
    
    # Override campos para validación (permiten blank para heredar)
    color_primary = HexColorField(required=False, allow_blank=True)
    color_primary_dark = HexColorField(required=False, allow_blank=True)
    color_primary_light = HexColorField(required=False, allow_blank=True)
    color_surface = HexColorField(required=False, allow_blank=True)
    
    # URL de logo (solo lectura)
    url_logo_principal = serializers.SerializerMethodField()
    
    # Tema resuelto (merge org + sede) - solo lectura
    tema_resuelto = serializers.SerializerMethodField()
    
    class Meta:
        model = TemaSede
        fields = [
            'id', 'sede',
            'nombre_sede_display',
            'color_primary', 'color_primary_dark', 'color_primary_light', 'color_surface',
            'logo_principal', 'url_logo_principal',
            'tema_resuelto',
            'actualizado_por', 'actualizado_en',
        ]
        read_only_fields = ['id', 'sede', 'actualizado_por', 'actualizado_en',
                           'url_logo_principal', 'tema_resuelto']
    
    def get_url_logo_principal(self, obj):
        return obj.logo_principal.url if obj.logo_principal else ''
    
    def get_tema_resuelto(self, obj):
        """Retorna el tema final resuelto (org + override sede)."""
        from apps.branding.services import resolve_tema
        return resolve_tema(str(obj.sede_id))
    
    def validate(self, attrs):
        """Validar que al menos un campo tenga valor (no todo blank)."""
        override_fields = ['nombre_sede_display', 'color_primary', 'color_primary_dark', 
                          'color_primary_light', 'color_surface', 'logo_principal']
        if not any(attrs.get(f) not in (None, '') for f in override_fields):
            raise serializers.ValidationError(
                "Debe proporcionar al menos un valor para sobrescribir. "
                "Campos vacíos heredarán de la organización."
            )
        return attrs


# ==============================================================================
# SERIALIZERS PARA UPLOAD DE IMÁGENES
# ==============================================================================

class LogoUploadSerializer(serializers.Serializer):
    """Serializer para upload de logos."""
    logo = serializers.FileField(
        validators=[BrandingImageValidator('logo')],
        help_text='PNG/SVG, máx 500KB'
    )
    
    def validate_logo(self, file):
        """Validación adicional."""
        return file


class FaviconUploadSerializer(serializers.Serializer):
    """Serializer para upload de favicon."""
    favicon = serializers.FileField(
        validators=[BrandingImageValidator('favicon')],
        help_text='ICO/PNG 32x32, máx 50KB'
    )


class BgLoginUploadSerializer(serializers.Serializer):
    """Serializer para upload de fondo de login."""
    bg_login = serializers.FileField(
        validators=[BrandingImageValidator('bg_login')],
        help_text='JPG/PNG, máx 2MB'
    )


# ==============================================================================
# SERIALIZER PARA TEMA RESUELTO (API PÚBLICA)
# ==============================================================================

class TemaResueltoSerializer(serializers.Serializer):
    """Serializer para la API pública /api/branding/active/"""
    
    # Paleta
    colorPrimary = serializers.CharField()
    colorPrimaryDark = serializers.CharField()
    colorPrimaryLight = serializers.CharField()
    colorSurface = serializers.CharField()
    colorSurfaceCard = serializers.CharField()
    colorTextPrimary = serializers.CharField()
    colorTextSecondary = serializers.CharField()
    colorBorder = serializers.CharField()
    colorDanger = serializers.CharField()
    colorSuccess = serializers.CharField()
    colorWarning = serializers.CharField()
    
    # Tipografía
    fontFamily = serializers.CharField()
    fontSizeBase = serializers.CharField()
    
    # Identidad
    nombreCorto = serializers.CharField()
    nombreCompleto = serializers.CharField()
    nombreSistema = serializers.CharField()
    slogan = serializers.CharField()
    nombreSedeDisplay = serializers.CharField()
    
    # Modo
    modoOscuro = serializers.CharField()
    
    # URLs
    urlLogoPrincipal = serializers.CharField()
    urlLogoReducido = serializers.CharField()
    urlFavicon = serializers.CharField()
    urlBgLogin = serializers.CharField()
    
    # Metadatos de sede
    sedeId = serializers.CharField()
    sedeCodigo = serializers.CharField()
    sedeNombre = serializers.CharField()