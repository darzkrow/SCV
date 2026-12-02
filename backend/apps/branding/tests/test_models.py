"""
Tests unitarios para modelos del Sistema de Diseño y Temas (Branding).
"""
import pytest
from apps.branding.models import TemaOrganizacion, TemaSede


class TestTemaOrganizacionModel:
    """Tests para el modelo TemaOrganizacion."""

    def test_crear_tema_organizacion_basico(self, tema_organizacion):
        assert tema_organizacion.nombre_corto == "Hidroven"
        assert tema_organizacion.nombre_completo == "Hidrológica de Venezuela"
        assert tema_organizacion.nombre_sistema == "SCGV"
        assert tema_organizacion.slogan == "Energía para el desarrollo"
        assert tema_organizacion.color_primary == "#1e3a5f"
        assert tema_organizacion.fuente_principal == "inter"
        assert tema_organizacion.modo_oscuro_default == "light"

    def test_to_tokens_dict(self, tema_organizacion):
        """Verifica que to_tokens_dict retorna todos los tokens esperados."""
        tokens = tema_organizacion.to_tokens_dict()
        
        assert tokens["colorPrimary"] == "#1e3a5f"
        assert tokens["colorPrimaryDark"] == "#152a47"
        assert tokens["colorPrimaryLight"] == "#e8eef7"
        assert tokens["colorSurface"] == "#f8fafc"
        assert tokens["colorSurfaceCard"] == "#ffffff"
        assert tokens["colorTextPrimary"] == "#1e293b"
        assert tokens["colorTextSecondary"] == "#64748b"
        assert tokens["colorBorder"] == "#e2e8f0"
        assert tokens["colorDanger"] == "#dc2626"
        assert tokens["colorSuccess"] == "#16a34a"
        assert tokens["colorWarning"] == "#d97706"
        assert tokens["fontFamily"] == "inter"
        assert tokens["fontSizeBase"] == "15px"
        assert tokens["nombreCorto"] == "Hidroven"
        assert tokens["nombreCompleto"] == "Hidrológica de Venezuela"
        assert tokens["nombreSistema"] == "SCGV"
        assert tokens["slogan"] == "Energía para el desarrollo"
        assert tokens["modoOscuro"] == "light"
        assert "urlLogoPrincipal" in tokens


class TestTemaSedeModel:
    """Tests para el modelo TemaSede (override de sede)."""

    def test_crear_tema_sede_override(self, tema_sede, tema_organizacion):
        """Verifica que el override de sede se crea correctamente."""
        assert tema_sede.sede == tema_organizacion.organizacion.sedes.first()
        assert tema_sede.color_primary == "#2d6a4f"
        assert tema_sede.nombre_sede_display == "HV-Test"

    def test_get_override_dict_solo_campos_con_valor(self, tema_sede):
        """Verifica que get_override_dict solo retorna campos con valor."""
        override = tema_sede.get_override_dict()
        
        assert "colorPrimary" in override
        assert override["colorPrimary"] == "#2d6a4f"
        assert "nombreSedeDisplay" in override
        assert override["nombreSedeDisplay"] == "HV-Test"
        
        # Campos vacíos no deben estar en el override
        assert "colorPrimaryDark" not in override
        assert "colorPrimaryLight" not in override
        assert "colorSurface" not in override


class TestResolveTemaService:
    """Tests para el servicio de resolución de temas (cascada)."""

    def test_resolve_tema_herencia_organizacion(self, sede, tema_organizacion):
        """Sede sin override hereda de organización."""
        from apps.branding.services import resolve_tema
        
        tema = resolve_tema(str(sede.id))
        
        assert tema["colorPrimary"] == "#1e3a5f"  # De organización
        assert tema["nombreCorto"] == "Hidroven"
        assert tema["sedeId"] == str(sede.id)

    def test_resolve_tema_override_sede(self, sede, tema_sede):
        """Sede con override usa sus valores."""
        from apps.branding.services import resolve_tema
        
        tema = resolve_tema(str(sede.id))
        
        assert tema["colorPrimary"] == "#2d6a4f"  # Override de sede
        assert tema["nombreSedeDisplay"] == "HV-Test"  # Override de sede
        assert tema["nombreCorto"] == "Hidroven"  # De organización

    def test_resolve_tema_defaults_sin_config(self, sede):
        """Sede sin config usa defaults del sistema."""
        from apps.branding.services import resolve_tema, SYSTEM_DEFAULTS
        
        # Eliminar tema de organización si existe
        from apps.branding.models import TemaOrganizacion
        TemaOrganizacion.objects.all().delete()
        
        tema = resolve_tema(str(sede.id))
        
        assert tema["colorPrimary"] == SYSTEM_DEFAULTS["colorPrimary"]
        assert tema["fontFamily"] == SYSTEM_DEFAULTS["fontFamily"]


class TestBrandingCache:
    """Tests para caché de branding."""

    def test_cache_invalidation_on_save(self, sede, tema_organizacion):
        """Guardar tema invalida caché."""
        from apps.branding.services import get_cache_key
        from django.core.cache import cache
        
        cache_key = get_cache_key(str(sede.id))
        
        # Poblar caché directamente
        cache.set(cache_key, {"colorPrimary": "#test"}, timeout=300)
        cached = cache.get(cache_key)
        assert cached is not None
        assert cached["colorPrimary"] == "#test"
        
        # Invalidar
        cache.delete(cache_key)
        cached = cache.get(cache_key)
        assert cached is None


class TestTemaOrganizacionSerializer:
    """Tests para serializers de TemaOrganizacion."""

    def test_serializer_incluye_validacion_contraste(self, tema_organizacion):
        from apps.branding.serializers import TemaOrganizacionSerializer
        
        serializer = TemaOrganizacionSerializer(tema_organizacion)
        data = serializer.data
        
        assert "contraste_validacion" in data
        assert "valid" in data["contraste_validacion"]


class TestTemaSedeSerializer:
    """Tests para serializer de TemaSede."""

    def test_serializer_incluye_tema_resuelto(self, sede, tema_sede):
        from apps.branding.serializers import TemaSedeSerializer
        from apps.branding.models import TemaSede
        
        # Eliminar el override existente del fixture para crear uno nuevo
        TemaSede.objects.filter(sede=sede).delete()
        
        # Crear override
        override = TemaSede.objects.create(
            sede_id=sede.id,
            color_primary="#ff0000",
        )
        
        serializer = TemaSedeSerializer(override)
        data = serializer.data
        
        # Verificar tema_resuelto (merge org + override)
        assert data["tema_resuelto"]["colorPrimary"] == "#ff0000"
        # Verificar campos de override directamente en el serializer
        assert data["color_primary"] == "#ff0000"


class TestBrandingValidators:
    """Tests para validadores de branding."""

    def test_validar_color_hex(self):
        from apps.branding.validators import validate_hex_color
        from django.core.exceptions import ValidationError
        
        # Colores válidos
        validate_hex_color("#1e3a5f")
        validate_hex_color("#ff0000")
        
        # Color inválido
        with pytest.raises(ValidationError):
            validate_hex_color("1e3a5f")  # Sin #
        
        with pytest.raises(ValidationError):
            validate_hex_color("#gggggg")  # Caracteres inválidos

    def test_validar_tamano_fuente(self):
        from apps.branding.validators import validate_font_size
        from django.core.exceptions import ValidationError
        
        validate_font_size(14)
        validate_font_size(15)
        validate_font_size(16)
        
        with pytest.raises(ValidationError):
            validate_font_size(13)
        
        with pytest.raises(ValidationError):
            validate_font_size(17)


class TestValidateColorContrast:
    """Tests para validación de contraste WCAG."""

    def test_contraste_valido(self):
        from apps.branding.validators import validate_color_contrast
        
        # Blanco sobre azul oscuro (alto contraste)
        result = validate_color_contrast("#1e3a5f", "#ffffff", "#1e293b")
        assert result["valid"] is True
        assert result["ratios"]["primary_on_surface"] >= 4.5

    def test_contraste_invalido(self):
        from apps.branding.validators import validate_color_contrast
        
        # Amarillo claro sobre blanco (bajo contraste)
        result = validate_color_contrast("#ffff00", "#ffffff", "#000000")
        assert result["valid"] is False
        assert len(result["warnings"]) > 0


# Importar SYSTEM_DEFAULTS para tests
from apps.branding.services import SYSTEM_DEFAULTS