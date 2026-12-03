"""
Validadores para el módulo Branding:
- Validación MIME real (magic bytes, no solo extensión)
- Sanitización SVG (bleach)
- Validación de contraste WCAG 2.1 AA
"""
from typing import Any
import xml.etree.ElementTree as ET
import magic
import bleach
from defusedxml import DefusedXmlException
from defusedxml import ElementTree as DefusedET
from django.core.exceptions import ValidationError
from django.utils.deconstruct import deconstructible
from PIL import Image
import io
import re


# ==============================================================================
# CONFIGURACIÓN DE TIPOS PERMITIDOS
# ==============================================================================

ALLOWED_IMAGE_TYPES: dict[str, dict[str, Any]] = {
    'logo': {
        'mime_types': ['image/png', 'image/svg+xml'],
        'max_size_kb': 500,
        'extensions': ['.png', '.svg'],
    },
    'logo_reducido': {
        'mime_types': ['image/png', 'image/svg+xml'],
        'max_size_kb': 200,
        'extensions': ['.png', '.svg'],
    },
    'favicon': {
        'mime_types': ['image/x-icon', 'image/png'],
        'max_size_kb': 50,
        'extensions': ['.ico', '.png'],
    },
    'bg_login': {
        'mime_types': ['image/jpeg', 'image/png'],
        'max_size_mb': 2,
        'extensions': ['.jpg', '.jpeg', '.png'],
    },
}

# Configuración bleach para SVG
SVG_ALLOWED_TAGS = [
    'svg', 'g', 'path', 'rect', 'circle', 'ellipse', 'line', 'polyline', 'polygon',
    'text', 'tspan', 'defs', 'use', 'symbol', 'marker', 'clipPath', 'mask',
    'linearGradient', 'radialGradient', 'stop', 'pattern', 'image',
    'title', 'desc', 'metadata', 'view', 'switch'
]

SVG_ALLOWED_ATTRIBUTES = {
    '*': ['id', 'class', 'transform', 'fill', 'stroke', 'stroke-width',
          'stroke-linecap', 'stroke-linejoin', 'stroke-dasharray', 'opacity',
          'fill-opacity', 'stroke-opacity', 'filter', 'mask', 'clip-path'],
    'svg': ['xmlns', 'viewBox', 'width', 'height', 'version', 'preserveAspectRatio'],
    'path': ['d', 'pathLength'],
    'circle': ['cx', 'cy', 'r'],
    'ellipse': ['cx', 'cy', 'rx', 'ry'],
    'rect': ['x', 'y', 'width', 'height', 'rx', 'ry'],
    'line': ['x1', 'y1', 'x2', 'y2'],
    'polyline': ['points'],
    'polygon': ['points'],
    'text': ['x', 'y', 'dx', 'dy', 'text-anchor', 'font-family', 'font-size', 'font-weight'],
    'tspan': ['x', 'y', 'dx', 'dy'],
    'linearGradient': ['id', 'x1', 'y1', 'x2', 'y2', 'gradientUnits', 'gradientTransform'],
    'radialGradient': ['id', 'cx', 'cy', 'r', 'fx', 'fy', 'gradientUnits', 'gradientTransform'],
    'stop': ['offset', 'stop-color', 'stop-opacity'],
    'use': ['href', 'xlink:href', 'x', 'y', 'width', 'height'],
    'image': ['href', 'xlink:href', 'x', 'y', 'width', 'height', 'preserveAspectRatio'],
}

SVG_ALLOWED_STYLES = [
    'fill', 'stroke', 'stroke-width', 'opacity', 'fill-opacity', 'stroke-opacity',
    'filter', 'mask', 'clip-path', 'font-family', 'font-size', 'font-weight',
    'text-anchor', 'display', 'visibility', 'cursor', 'pointer-events'
]


# ==============================================================================
# VALIDADOR DE CONTRASTE WCAG 2.1 AA
# ==============================================================================

def hex_to_rgb(hex_color: str) -> tuple:
    """Convierte color hex a tupla RGB (0-255)."""
    hex_color = hex_color.lstrip('#')
    if len(hex_color) == 3:
        hex_color = ''.join([c*2 for c in hex_color])
    return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))


def get_relative_luminance(hex_color: str) -> float:
    """
    Calcula la luminancia relativa según WCAG 2.1.
    Fórmula: L = 0.2126 * R + 0.7152 * G + 0.0722 * B
    """
    r, g, b = hex_to_rgb(hex_color)
    
    # Convertir a sRGB lineal
    def to_linear(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    
    r_lin = to_linear(r)
    g_lin = to_linear(g)
    b_lin = to_linear(b)
    
    return 0.2126 * r_lin + 0.7152 * g_lin + 0.0722 * b_lin


def get_contrast_ratio(hex1: str, hex2: str) -> float:
    """Calcula la relación de contraste entre dos colores."""
    lum1 = get_relative_luminance(hex1)
    lum2 = get_relative_luminance(hex2)
    lighter = max(lum1, lum2)
    darker = min(lum1, lum2)
    return (lighter + 0.05) / (darker + 0.05)


def is_wcag_aa(hex_fg: str, hex_bg: str, large_text: bool = False) -> bool:
    """
    Verifica si la combinación cumple WCAG 2.1 AA.
    - Texto normal: ratio >= 4.5:1
    - Texto grande (>=18px o >=14px bold): ratio >= 3:1
    """
    ratio = get_contrast_ratio(hex_fg, hex_bg)
    threshold = 3.0 if large_text else 4.5
    return ratio >= threshold


def validate_color_contrast(color_primary: str, color_surface: str = '#ffffff', 
                           color_text_primary: str = '#1e293b') -> dict:
    """
    Valida contraste WCAG AA para la paleta principal.
    Retorna dict con resultados y warnings.
    """
    results = {
        'valid': True,
        'warnings': [],
        'ratios': {}
    }
    
    # Primary sobre surface (botones, links)
    ratio_primary = get_contrast_ratio(color_primary, color_surface)
    results['ratios']['primary_on_surface'] = round(ratio_primary, 2)
    if not is_wcag_aa(color_primary, color_surface):
        results['valid'] = False
        results['warnings'].append(
            f"Color primario ({color_primary}) sobre fondo ({color_surface}) "
            f"ratio {ratio_primary:.2f}:1 < 4.5:1 (WCAG AA)"
        )
    
    # Texto primario sobre surface
    ratio_text = get_contrast_ratio(color_text_primary, color_surface)
    results['ratios']['text_on_surface'] = round(ratio_text, 2)
    if not is_wcag_aa(color_text_primary, color_surface):
        results['valid'] = False
        results['warnings'].append(
            f"Texto primario ({color_text_primary}) sobre fondo ({color_surface}) "
            f"ratio {ratio_text:.2f}:1 < 4.5:1 (WCAG AA)"
        )
    
    return results


# ==============================================================================
# VALIDADORES DE ARCHIVOS (MIME + MAGIC BYTES)
# ==============================================================================

@deconstructible
class BrandingImageValidator:
    """
    Validador para imágenes de branding.
    Verifica MIME type real (magic bytes), tamaño y dimensiones.
    """
    
    def __init__(self, image_type: str = 'logo'):
        if image_type not in ALLOWED_IMAGE_TYPES:
            raise ValueError(f"Tipo de imagen no válido: {image_type}")
        self.config = ALLOWED_IMAGE_TYPES[image_type]
        self.image_type = image_type
    
    def __call__(self, file):
        # 1. Verificar tamaño
        self._validate_size(file)
        
        # 2. Verificar MIME type real (magic bytes)
        mime_type = self._get_mime_type(file)
        allowed_mimes: list[str] = list(self.config['mime_types'])
        if mime_type not in allowed_mimes:
            raise ValidationError(
                f'Tipo de archivo no permitido. Tipos válidos: {", ".join(allowed_mimes)}. '
                f'Detectado: {mime_type}'
            )
        
        # 3. Validaciones específicas por tipo
        if mime_type == 'image/svg+xml':
            self._validate_svg(file)
        elif mime_type in ['image/png', 'image/jpeg', 'image/x-icon']:
            self._validate_raster(file, mime_type)
        
        # Resetear puntero del archivo
        file.seek(0)
    
    def _validate_size(self, file):
        file.seek(0, 2)  # Al final
        size = file.tell()
        file.seek(0)
        
        max_bytes = self.config.get('max_size_kb', 0) * 1024
        if 'max_size_mb' in self.config:
            max_bytes = self.config['max_size_mb'] * 1024 * 1024
        
        if size > max_bytes:
            max_str = f"{self.config.get('max_size_kb', 0)}KB" if 'max_size_kb' in self.config else f"{self.config.get('max_size_mb', 0)}MB"
            raise ValidationError(f'Archivo demasiado grande. Máximo: {max_str}. Actual: {size/1024:.1f}KB')
    
    def _get_mime_type(self, file) -> str:
        """Detecta MIME type real usando python-magic (magic bytes)."""
        file.seek(0)
        header = file.read(2048)
        file.seek(0)
        mime = magic.from_buffer(header, mime=True)
        return mime
    
    def _validate_svg(self, file):
        """Valida XML seguro (sin XXE/DTD) y lista blanca estricta de elementos/atributos SVG."""
        file.seek(0)
        raw_bytes = file.read()
        file.seek(0)

        try:
            content = raw_bytes.decode('utf-8')
        except UnicodeDecodeError as exc:
            raise ValidationError('SVG debe estar codificado en UTF-8 válido.') from exc

        try:
            root = DefusedET.fromstring(raw_bytes)
        except (DefusedXmlException, ET.ParseError) as exc:
            raise ValidationError('SVG inválido o contiene entidades XML no permitidas.') from exc

        if root.tag.split('}')[-1].lower() != 'svg':
            raise ValidationError('El archivo SVG debe tener <svg> como elemento raíz.')

        allowed_tags_lower = {t.lower(): t for t in SVG_ALLOWED_TAGS}
        xlink_prefix = '{http://www.w3.org/1999/xlink}'

        for elem in root.iter():
            local_tag = elem.tag.split('}')[-1] if isinstance(elem.tag, str) else ''
            canonical_tag = allowed_tags_lower.get(local_tag.lower())
            if not canonical_tag:
                raise ValidationError(f'SVG contiene elemento no permitido: <{local_tag}>.')

            allowed_attrs = set(SVG_ALLOWED_ATTRIBUTES.get('*', [])) | set(
                SVG_ALLOWED_ATTRIBUTES.get(canonical_tag, [])
            )
            for raw_attr, attr_val in elem.attrib.items():
                if raw_attr.startswith(xlink_prefix):
                    attr_name = f"xlink:{raw_attr[len(xlink_prefix):]}"
                else:
                    attr_name = raw_attr.split('}')[-1]

                attr_lower = attr_name.lower()
                if attr_lower.startswith('on') or attr_lower == 'style' or attr_name not in allowed_attrs:
                    raise ValidationError(f'SVG contiene atributo no permitido: {attr_name}.')

                normalized_val = re.sub(r'[\s\x00-\x1f]+', '', str(attr_val)).lower()
                if any(bad in normalized_val for bad in ('javascript:', 'vbscript:', 'data:text/html')):
                    raise ValidationError('SVG contiene esquema de URI no permitido.')

                if attr_name in ('href', 'xlink:href'):
                    allowed_href = (
                        normalized_val.startswith('#')
                        or normalized_val.startswith('data:image/png;base64,')
                        or normalized_val.startswith('data:image/jpeg;base64,')
                        or normalized_val.startswith('data:image/webp;base64,')
                    )
                    if not allowed_href:
                        raise ValidationError('SVG contiene referencia externa no permitida.')

        # Defensa en profundidad con bleach
        clean_svg = bleach.clean(
            content,
            tags=SVG_ALLOWED_TAGS,
            attributes=SVG_ALLOWED_ATTRIBUTES,
            strip=True,
            strip_comments=True
        )
        if len(clean_svg) < len(content) * 0.5:
            raise ValidationError('SVG contiene elementos no permitidos que fueron removidos.')

        if 'viewBox' not in root.attrib and 'viewBox' not in clean_svg:
            raise ValidationError('SVG debe tener atributo viewBox para escalabilidad.')
    
    def _validate_raster(self, file, mime_type):
        """Valida imágenes raster (PNG, JPEG, ICO) con Pillow."""
        file.seek(0)
        try:
            img = Image.open(file)
            img.verify()  # Verifica integridad
            file.seek(0)
            img = Image.open(file)
            
            # Verificar dimensiones razonables
            max_dim = 2000
            if img.width > max_dim or img.height > max_dim:
                raise ValidationError(f'Dimensiones demasiado grandes. Máximo {max_dim}px.')
            
            # Para favicon, verificar que sea cuadrado
            if self.image_type == 'favicon' and img.width != img.height:
                raise ValidationError('Favicon debe ser cuadrado (width = height).')
                
        except Exception as e:
            raise ValidationError(f'Archivo de imagen inválido o corrupto: {str(e)}')
        finally:
            file.seek(0)


# ==============================================================================
# VALIDADORES DE CAMPOS DE MODELO
# ==============================================================================

def validate_hex_color(value: str):
    """Valida que sea un color hex válido (#RRGGBB)."""
    if not re.match(r'^#[0-9a-fA-F]{6}$', value):
        raise ValidationError('Color debe ser formato hex #RRGGBB (ej. #1e3a5f).')


def validate_font_size(value: int):
    """Valida tamaño de fuente base (14-16px)."""
    if value < 14 or value > 16:
        raise ValidationError('Tamaño base debe estar entre 14 y 16px.')


# Importar regex al final
import re