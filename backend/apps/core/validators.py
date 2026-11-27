"""
Validadores Personalizados para SCGV
====================================

Validadores específicos para:
- DNI Venezolano (V/E/J/G/P)
- Teléfonos E.164 con prefijos permitidos para Venezuela
- Validación de archivos subidos (magic bytes, MIME type)
- Prevención de inyección SQL en parámetros de búsqueda
- Prevención de XSS en campos de texto
- Prevención de path traversal en rutas de archivos
- Prevención de XXE en parsing XML
"""

import re
import magic
import html
import os
from pathlib import Path
from django.core.exceptions import ValidationError
from django.utils.deconstruct import deconstructible
from django.utils.html import strip_tags
from defusedxml import ElementTree as SafeElementTree
from defusedxml import minidom as SafeMinidom
from defusedxml import cElementTree as SafeCElementTree


@deconstructible
class VenezuelanDNIValidator:
    """
    Validador para Documentos de Identidad Venezolanos.
    
    Formatos soportados:
    - V-12345678 (Venezolano - cédula)
    - E-12345678 (Extranjero - cédula)
    - J-12345678-9 (Jurídico - RIF)
    - G-12345678 (Gubernamental)
    - P-12345678 (Pasaporte)
    
    El validador acepta tanto el formato con guion (V-12345678) como sin guion (V12345678).
    """
    
    # Patrones por tipo de documento
    PATTERNS = {
        'V': r'^V[-]?\d{7,8}$',      # Venezolano: 7-8 dígitos
        'E': r'^E[-]?\d{7,8}$',      # Extranjero: 7-8 dígitos
        'J': r'^J[-]?\d{8,9}-?\d?$', # Jurídico: RIF (8-9 dígitos + dígito verificador opcional)
        'G': r'^G[-]?\d{7,8}$',      # Gubernamental: 7-8 dígitos
        'P': r'^P[-]?[A-Z0-9]{6,9}$', # Pasaporte: alfanumérico 6-9 chars
    }
    
    # Tipos válidos
    VALID_TYPES = {'V', 'E', 'J', 'G', 'P'}
    
    # Mensajes de error
    MESSAGES = {
        'invalid_format': "Formato de documento inválido. Use: V-12345678, E-12345678, J-12345678-9, G-12345678, P-ABC12345",
        'invalid_type': "Tipo de documento no válido. Debe ser uno de: V, E, J, G, P",
        'invalid_checksum': "El dígito de verificación del RIF es incorrecto",
    }
    
    def __init__(self, message=None):
        self.message = message
    
    def __call__(self, value):
        if not value:
            raise ValidationError(self.MESSAGES['invalid_format'], code='invalid_format')
        
        value = value.strip().upper()
        
        # Extraer tipo (primera letra)
        if len(value) < 2:
            raise ValidationError(self.MESSAGES['invalid_format'], code='invalid_format')
        
        tipo = value[0]
        
        if tipo not in self.VALID_TYPES:
            raise ValidationError(self.MESSAGES['invalid_type'], code='invalid_type')
        
        # Validar patrón según tipo
        pattern = self.PATTERNS.get(tipo)
        if not re.match(pattern, value):
            raise ValidationError(self.MESSAGES['invalid_format'], code='invalid_format')
        
        # Validación adicional para RIF (J) - dígito de control
        if tipo == 'J':
            self._validar_rif(value)
    
    def _validar_rif(self, rif: str):
        """Valida el dígito de control del RIF venezolano."""
        # Normalizar: quitar guiones
        rif_clean = rif.replace('-', '')
        
        # El RIF debe tener al menos 9 caracteres (J + 8 dígitos + dígito control)
        if len(rif_clean) < 10:
            return  # Formato básico ya validado por regex, no forzar dígito control si no está
        
        # Extraer dígitos (saltar la J inicial)
        digitos = rif_clean[1:]
        
        # Si el último carácter no es dígito, no validar checksum
        if not digitos[-1].isdigit():
            return
        
        # Algoritmo de validación RIF (mismo que CI pero con peso inicial 4)
        # Pesos: 4,3,2,7,6,5,4,3,2
        pesos = [4, 3, 2, 7, 6, 5, 4, 3, 2]
        
        # Tomar solo los primeros 9 dígitos para calcular
        if len(digitos) >= 10:
            base_digits = digitos[:9]
        else:
            base_digits = digitos[:-1]
        
        if len(base_digits) != 9:
            return
        
        try:
            suma = sum(int(d) * p for d, p in zip(base_digits, pesos))
            resto = suma % 11
            digito_calculado = 0 if resto <= 1 else 11 - resto
            digito_proporcionado = int(digitos[9]) if len(digitos) > 9 else int(digitos[-1])
            
            if digito_calculado != digito_proporcionado:
                raise ValidationError(
                    self.MESSAGES['invalid_checksum'],
                    code='invalid_checksum'
                )
        except (ValueError, IndexError):
            # Si hay error en parsing, no bloquear (regex ya validó formato básico)
            pass
    
    def __eq__(self, other):
        return isinstance(other, VenezuelanDNIValidator)


@deconstructible
class E164PhoneValidator:
    """
    Validador para números telefónicos en formato E.164.
    
    Formato: +[código país][número nacional]
    Ejemplos válidos para Venezuela:
    - +584121234567 (móvil)
    - +582121234567 (local Caracas)
    - +584141234567 (móvil Movistar)
    - +584241234567 (móvil Movilnet)
    - +584161234567 (móvil Digitel)
    
    Prefijos permitidos por defecto: +58 (Venezuela)
    """
    
    # Prefijos de país permitidos (por defecto solo Venezuela)
    DEFAULT_ALLOWED_PREFIXES = ['+58']
    
    # Prefijos móviles venezolanos válidos
    VENEZUELA_MOBILE_PREFIXES = {
        '412', '414', '416', '424', '426',  # Móviles principales
    }
    
    # Prefijos de área geográfica venezolanos válidos (principales)
    VENEZUELA_AREA_PREFIXES = {
        '212',  # Caracas
        '239',  # Anzoátegui
        '243',  # Barinas
        '248',  # Apure
        '251',  # Táchira
        '258',  # Mérida
        '261',  # Zulia
        '263',  # Zulia (interior)
        '265',  # Táchira
        '266',  # Táchira
        '267',  # Mérida
        '268',  # Trujillo
        '269',  # Trujillo
        '271',  # Carabobo
        '272',  # Carabobo
        '273',  # Lara
        '274',  # Yaracuy
        '275',  # Portuguesa
        '276',  # Cojedes
        '277',  # Guárico
        '278',  # Guárico
        '279',  # Guárico
        '281',  # Monagas
        '282',  # Sucre
        '283',  # Nueva Esparta
        '284',  # Delta Amacuro
        '285',  # Amazonas
        '286',  # Bolívar
        '287',  # Bolívar
        '291',  # Falcón
        '292',  # Falcón
        '293',  # Falcón
        '294',  # Falcón
        '295',  # Falcón
    }
    
    MESSAGES = {
        'invalid_format': "Formato de teléfono inválido. Use formato E.164: +584121234567",
        'invalid_prefix': "Prefijo de país no permitido. Solo se permite: +58 (Venezuela)",
        'invalid_length': "Número de teléfono con longitud inválida para el prefijo",
        'invalid_mobile_prefix': "Prefijo móvil venezolano no válido",
    }
    
    def __init__(self, allowed_prefixes=None, message=None):
        self.allowed_prefixes = allowed_prefixes or self.DEFAULT_ALLOWED_PREFIXES
        self.message = message
    
    def __call__(self, value):
        if not value:
            raise ValidationError(self.MESSAGES['invalid_format'], code='invalid_format')
        
        value = value.strip()
        
        # Debe empezar con +
        if not value.startswith('+'):
            raise ValidationError(self.MESSAGES['invalid_format'], code='invalid_format')
        
        # Validar prefijo de país permitido
        prefix_match = False
        matched_prefix = None
        for prefix in self.allowed_prefixes:
            if value.startswith(prefix):
                prefix_match = True
                matched_prefix = prefix
                break
        
        if not prefix_match:
            allowed = ', '.join(self.allowed_prefixes)
            raise ValidationError(
                f"Prefijo de país no permitido. Prefijos válidos: {allowed}",
                code='invalid_prefix'
            )
        
        # Extraer número nacional (sin el + y código de país)
        national_number = value[len(matched_prefix):]
        
        # Validar que solo contenga dígitos
        if not national_number.isdigit():
            raise ValidationError(self.MESSAGES['invalid_format'], code='invalid_format')
        
        # Validaciones específicas para Venezuela (+58)
        if matched_prefix == '+58':
            self._validar_venezuela(national_number)
        
        # Longitud general E.164 (máx 15 dígitos total incluyendo código país)
        if len(value) > 16:  # + + 15 dígitos
            raise ValidationError(self.MESSAGES['invalid_length'], code='invalid_length')
    
    def _validar_venezuela(self, national_number: str):
        """Validaciones específicas para números venezolanos."""
        # Venezuela: código país 58 + número nacional (9-10 dígitos típicamente)
        # Formato: +58 + [prefijo 3 dígitos] + [número 7 dígitos] = 11 dígitos total
        # O: +58 + [prefijo 3 dígitos] + [número 6 dígitos] = 10 dígitos (algunos locales)
        
        if len(national_number) < 9 or len(national_number) > 10:
            raise ValidationError(
                f"Número venezolano debe tener 9-10 dígitos (tiene {len(national_number)})",
                code='invalid_length'
            )
        
        # Extraer prefijo (primeros 3 dígitos)
        prefix = national_number[:3]
        
        # Validar que sea un prefijo conocido (móvil o geográfico)
        all_valid_prefixes = self.VENEZUELA_MOBILE_PREFIXES | self.VENEZUELA_AREA_PREFIXES
        if prefix not in all_valid_prefixes:
            raise ValidationError(
                f"Prefijo '{prefix}' no es un código de área/móvil venezolano válido",
                code='invalid_mobile_prefix'
            )
    
    def __eq__(self, other):
        return (
            isinstance(other, E164PhoneValidator) and
            self.allowed_prefixes == other.allowed_prefixes
        )


# Instancias listas para usar en modelos
venezuelan_dni_validator = VenezuelanDNIValidator()
e164_phone_validator = E164PhoneValidator()


def normalizar_dni_venezolano(dni: str) -> str:
    """
    Normaliza un DNI venezolano al formato estándar: TIPO-NÚMERO
    
    Args:
        dni: DNI en cualquier formato válido
        
    Returns:
        str: DNI normalizado (ej: V-12345678, J-12345678-9)
    """
    if not dni:
        return ''
    
    dni = dni.strip().upper().replace(' ', '')
    tipo = dni[0]
    
    if tipo in {'V', 'E', 'G'}:
        # Formato: V-XXXXXXXX
        numero = dni[1:].replace('-', '')
        return f"{tipo}-{numero}"
    elif tipo == 'J':
        # RIF: J-XXXXXXXX-X
        clean = dni[1:].replace('-', '')
        if len(clean) >= 9:
            return f"J-{clean[:8]}-{clean[8]}"
        return f"J-{clean}"
    elif tipo == 'P':
        # Pasaporte: P-XXXXXXXX
        numero = dni[1:].replace('-', '')
        return f"P-{numero}"
    
    return dni


def normalizar_telefono_e164(telefono: str) -> str:
    """
    Normaliza un teléfono al formato E.164 estándar.
    
    Args:
        telefono: Teléfono en cualquier formato
        
    Returns:
        str: Teléfono en formato E.164 (ej: +584121234567)
    """
    if not telefono:
        return ''
    
    # Limpiar espacios, guiones, paréntesis
    clean = re.sub(r'[\s\-\(\)]', '', telefono.strip())
    
    # Si ya empieza con +, validar y retornar
    if clean.startswith('+'):
        return clean
    
    # Si empieza con 00, convertir a +
    if clean.startswith('00'):
        clean = '+' + clean[2:]
        return clean
    
    # Si empieza con 58 (Venezuela sin +), agregar +
    if clean.startswith('58'):
        clean = '+' + clean
        return clean
    
    # Si empieza con 0 (formato nacional Venezuela), quitar 0 y agregar +58
    if clean.startswith('0'):
        clean = '+58' + clean[1:]
        return clean
    
    # Asumir que es número nacional venezolano y agregar +58
    return '+58' + clean


# ==============================================================================
# VALIDADORES DE SEGURADA ADICIONALES
# ==============================================================================

# Tipos MIME permitidos para subida de fotos/archivos
ALLOWED_IMAGE_MIME_TYPES = {
    'image/jpeg': b'\xff\xd8\xff',      # JPEG
    'image/png': b'\x89PNG\r\n\x1a\n',  # PNG
    'image/webp': b'RIFF',              # WebP (starts with RIFF)
    'image/heic': b'ftypheic',          # HEIC
    'image/heif': b'ftypheif',          # HEIF
}

# Magic bytes para verificación adicional
MAGIC_BYTES_MAP = {
    'image/jpeg': [b'\xff\xd8\xff'],
    'image/png': [b'\x89PNG\r\n\x1a\n'],
    'image/webp': [b'RIFF'],  # WebP files start with RIFF, need further check
    'image/heic': [b'ftypheic', b'ftypmif1'],
    'image/heif': [b'ftypheif', b'ftypmif1'],
}

# Extensiones permitidas (coinciden con MIME types)
ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp', '.heic', '.heif'}

# Tamaño máximo de archivo (5 MB)
MAX_FILE_SIZE = 5 * 1024 * 1024


@deconstructible
class FileUploadValidator:
    """
    Validador seguro para subida de archivos/imágenes.
    
    Verifica:
    1. Tamaño máximo
    2. Extensión permitida
    3. Magic bytes (file signature) - previene archivos con extensión falsa
    4. MIME type real via python-magic
    5. Dimensiones razonables (opcional, requiere Pillow)
    """
    
    MESSAGES = {
        'max_size': f"El archivo supera el tamaño máximo permitido de {MAX_FILE_SIZE // (1024*1024)} MB.",
        'invalid_extension': "Extensión de archivo no permitida. Use: JPG, PNG, WebP, HEIC.",
        'invalid_mime': "Tipo MIME no permitido. Solo imágenes: JPEG, PNG, WebP, HEIC.",
        'magic_bytes_mismatch': "El contenido del archivo no coincide con su extensión (posible archivo malicioso).",
        'corrupted_file': "El archivo está corrupto o no es una imagen válida.",
        'empty_file': "El archivo está vacío.",
    }
    
    def __init__(self, max_size: int = MAX_FILE_SIZE, allowed_types: set = None, message=None):
        self.max_size = max_size
        self.allowed_types = allowed_types or ALLOWED_IMAGE_MIME_TYPES
        self.message = message
    
    def __call__(self, file):
        """Valida un archivo subido (django UploadedFile o similar)."""
        # 1. Verificar archivo vacío
        if not file or file.size == 0:
            raise ValidationError(self.MESSAGES['empty_file'], code='empty_file')
        
        # 2. Verificar tamaño
        if file.size > self.max_size:
            raise ValidationError(self.MESSAGES['max_size'], code='max_size')
        
        # 3. Verificar extensión
        ext = Path(file.name).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise ValidationError(self.MESSAGES['invalid_extension'], code='invalid_extension')
        
        # 4. Verificar magic bytes (leer primeros bytes)
        file.seek(0)
        header = file.read(12)  # Leer suficiente para magic bytes
        file.seek(0)
        
        if not self._validate_magic_bytes(header, ext):
            raise ValidationError(self.MESSAGES['magic_bytes_mismatch'], code='magic_bytes_mismatch')
        
        # 5. Verificar MIME type con python-magic (content-based)
        file.seek(0)
        mime_type = magic.from_buffer(file.read(2048), mime=True)
        file.seek(0)
        
        if mime_type not in self.allowed_types:
            raise ValidationError(self.MESSAGES['invalid_mime'], code='invalid_mime')
        
        # 6. Verificación adicional para WebP (RIFF container)
        if mime_type == 'image/webp':
            file.seek(0)
            riff_header = file.read(16)
            file.seek(0)
            if not (riff_header.startswith(b'RIFF') and b'WEBP' in riff_header):
                raise ValidationError(self.MESSAGES['magic_bytes_mismatch'], code='magic_bytes_mismatch')
    
    def _validate_magic_bytes(self, header: bytes, ext: str) -> bool:
        """Valida magic bytes según extensión esperada."""
        ext_to_magic = {
            '.jpg': [b'\xff\xd8\xff'],
            '.jpeg': [b'\xff\xd8\xff'],
            '.png': [b'\x89PNG\r\n\x1a\n'],
            '.webp': [b'RIFF'],  # Verificación adicional en __call__
            '.heic': [b'ftypheic', b'ftypmif1'],
            '.heif': [b'ftypheif', b'ftypmif1'],
        }
        
        expected_magic = ext_to_magic.get(ext, [])
        if not expected_magic:
            return False
        
        for magic_bytes in expected_magic:
            if header.startswith(magic_bytes):
                return True
        
        return False
    
    def __eq__(self, other):
        return (
            isinstance(other, FileUploadValidator) and
            self.max_size == other.max_size and
            self.allowed_types == other.allowed_types
        )


# Instancia lista para usar
file_upload_validator = FileUploadValidator()


# ==============================================================================
# PREVENCIÓN DE INYECCIÓN SQL EN PARÁMETROS DE BÚSQUEDA
# ==============================================================================

# Patrones peligrosos de SQL injection
SQL_INJECTION_PATTERNS = [
    # Comentarios SQL
    r'(--|\#|/\*|\*/)',
    # Union attacks
    r'\bunion\s+select\b',
    r'\bunion\s+all\s+select\b',
    # Subqueries sospechosas
    r'\bselect\s+.*\bfrom\b',
    r'\binsert\s+into\b',
    r'\bupdate\s+.*\bset\b',
    r'\bdelete\s+from\b',
    r'\bdrop\s+(table|database)\b',
    r'\balter\s+(table|database)\b',
    r'\bcreate\s+(table|database)\b',
    r'\btruncate\s+table\b',
    # Funciones peligrosas
    r'\b(sleep|benchmark|pg_sleep)\s*\(',
    r'\b(load_file|into\s+outfile|into\s+dumpfile)\b',
    # Bypass de autenticación
    r'\bor\s+1\s*=\s*1',
    r'\band\s+1\s*=\s*1',
    r"'\s*or\s*'1'\s*=\s*'1",
    r'"\s*or\s*"1"\s*=\s*"1',
    # Information schema
    r'\binformation_schema\b',
    r'\bsys\.(tables|databases|columns)\b',
    # Stacked queries
    r';\s*(select|insert|update|delete|drop|alter|create)\b',
]

# Compilar patrones para rendimiento
SQL_INJECTION_REGEX = [re.compile(pattern, re.IGNORECASE) for pattern in SQL_INJECTION_PATTERNS]


@deconstructible
class SQLInjectionValidator:
    """
    Validador para detectar intentos de inyección SQL en parámetros de búsqueda.
    
    Uso: Aplicar a campos de búsqueda, filtros, parámetros de query string.
    NO aplicar a campos que legítimamente puedan contener SQL (ej: campos de código).
    """
    
    MESSAGES = {
        'sql_injection_detected': "Se detectó un patrón potencialmente malicioso en la entrada.",
        'suspicious_pattern': "La entrada contiene patrones no permitidos.",
    }
    
    def __init__(self, message=None, strict=True):
        self.message = message
        self.strict = strict  # Si True, lanza error; si False, solo loggea
    
    def __call__(self, value: str):
        if not value:
            return
        
        value_str = str(value)
        detected_patterns = []
        
        for pattern in SQL_INJECTION_REGEX:
            if pattern.search(value_str):
                detected_patterns.append(pattern.pattern)
        
        if detected_patterns:
            # Log de seguridad
            import logging
            sec_logger = logging.getLogger('scgv.security')
            sec_logger.warning(
                f"Intento de SQL injection detectado: {value_str[:200]}",
                extra={
                    'detected_patterns': detected_patterns,
                    'input_preview': value_str[:200],
                }
            )
            
            if self.strict:
                raise ValidationError(
                    self.MESSAGES['sql_injection_detected'],
                    code='sql_injection_detected'
                )
    
    def __eq__(self, other):
        return isinstance(other, SQLInjectionValidator) and self.strict == other.strict


# Instancias para diferentes niveles de strictness
sql_injection_validator_strict = SQLInjectionValidator(strict=True)
sql_injection_validator_monitor = SQLInjectionValidator(strict=False)  # Solo log


def sanitize_search_query(query: str) -> str:
    """
    Sanitiza una query de búsqueda removiendo patrones SQL peligrosos.
    
    Retorna la query limpia (sin patrones peligrosos) o string vacío si es muy sospechosa.
    """
    if not query:
        return ''
    
    cleaned = query
    removed_count = 0
    
    for pattern in SQL_INJECTION_REGEX:
        matches = pattern.findall(cleaned)
        if matches:
            removed_count += len(matches)
            cleaned = pattern.sub('', cleaned)
    
    # Limpiar espacios múltiples
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    
    # Si se removió mucho, la query era mayormente maliciosa
    if removed_count > 3 or len(cleaned) < len(query) * 0.3:
        import logging
        logging.getLogger('scgv.security').warning(
            f"Query de búsqueda muy sospechosa, descartada: {query[:200]}"
        )
        return ''
    
    return cleaned


# ==============================================================================
# PREVENCIÓN DE XSS EN CAMPOS DE TEXTO
# ==============================================================================

# Patrones XSS comunes
XSS_PATTERNS = [
    # Script tags
    r'<script[^>]*>.*?</script>',
    r'<script[^>]*>',
    # Event handlers
    r'on\w+\s*=\s*["\'][^"\']*["\']',
    r'on\w+\s*=\s*[^"\'\s>]+',
    # JavaScript protocol
    r'javascript\s*:',
    r'vbscript\s*:',
    r'data\s*:\s*text/html',
    # Iframe/embed/object
    r'<iframe[^>]*>',
    r'<embed[^>]*>',
    r'<object[^>]*>',
    # Meta refresh
    r'<meta[^>]*http-equiv\s*=\s*["\']refresh["\']',
    # Style expression (IE)
    r'expression\s*\(',
    # Import/behavior
    r'@import',
    r'behavior\s*:',
]

XSS_REGEX = [re.compile(pattern, re.IGNORECASE | re.DOTALL) for pattern in XSS_PATTERNS]


@deconstructible
class XSSValidator:
    """
    Validador para detectar y prevenir XSS en campos de texto.
    
    Uso: Aplicar a campos de texto libre (comentarios, descripciones, nombres, etc.)
    """
    
    MESSAGES = {
        'xss_detected': "Se detectó contenido potencialmente malicioso (scripts, event handlers, etc.).",
        'html_not_allowed': "No se permite HTML en este campo.",
    }
    
    def __init__(self, message=None, allow_safe_html=False, strict=True):
        self.message = message
        self.allow_safe_html = allow_safe_html
        self.strict = strict
    
    def __call__(self, value: str):
        if not value:
            return
        
        value_str = str(value)
        detected = []
        
        # Verificar patrones XSS
        for pattern in XSS_REGEX:
            if pattern.search(value_str):
                detected.append(pattern.pattern)
        
        # Si no se permite HTML, verificar tags
        if not self.allow_safe_html and re.search(r'<[^>]+>', value_str):
            detected.append('html_tags')
        
        if detected:
            import logging
            sec_logger = logging.getLogger('scgv.security')
            sec_logger.warning(
                f"Intento de XSS detectado: {value_str[:200]}",
                extra={
                    'detected_patterns': detected,
                    'input_preview': value_str[:200],
                }
            )
            
            if self.strict:
                raise ValidationError(
                    self.MESSAGES['xss_detected'],
                    code='xss_detected'
                )
    
    def __eq__(self, other):
        return (
            isinstance(other, XSSValidator) and
            self.allow_safe_html == other.allow_safe_html and
            self.strict == other.strict
        )


def sanitize_html(text: str, allow_basic_formatting: bool = False) -> str:
    """
    Sanitiza texto removiendo HTML/JavaScript peligroso.
    
    Args:
        text: Texto a sanitizar
        allow_basic_formatting: Si True, permite <b>, <i>, <u>, <br>, <p>
    
    Returns:
        Texto seguro sin XSS
    """
    if not text:
        return ''
    
    # Primero, remover patrones XSS conocidos
    cleaned = text
    for pattern in XSS_REGEX:
        cleaned = pattern.sub('', cleaned)
    
    if allow_basic_formatting:
        # Permitir solo tags seguros básicos
        # Usar strip_tags con tags permitidos (requiere implementación custom o bleach)
        # Por simplicidad, usamos escape y luego restauramos tags seguros
        import html
        cleaned = html.escape(cleaned)
        # Restaurar tags seguros básicos
        safe_tags = {'b', 'i', 'u', 'br', 'p', 'strong', 'em'}
        for tag in safe_tags:
            cleaned = cleaned.replace(f'<{tag}>', f'<{tag}>')
            cleaned = cleaned.replace(f'</{tag}>', f'</{tag}>')
    else:
        # Escape completo
        import html
        cleaned = html.escape(cleaned)
    
    return cleaned


# Instancias listas para usar
xss_validator_strict = XSSValidator(strict=True)
xss_validator_allow_basic = XSSValidator(allow_safe_html=True, strict=True)
xss_validator_monitor = XSSValidator(strict=False)  # Solo log


# ==============================================================================
# PREVENCIÓN DE PATH TRAVERSAL EN RUTAS DE ARCHIVOS
# ==============================================================================

# Patrones de path traversal
PATH_TRAVERSAL_PATTERNS = [
    r'\.\./',           # Unix-style
    r'\.\.\\',          # Windows-style
    r'\.\.%2f',         # URL encoded /
    r'\.\.%5c',         # URL encoded \
    r'%2e%2e%2f',       # Double URL encoded
    r'%2e%2e%5c',
    r'..%c0%af',        # Unicode bypass
    r'..%c1%9c',
]

PATH_TRAVERSAL_REGEX = [re.compile(pattern, re.IGNORECASE) for pattern in PATH_TRAVERSAL_PATTERNS]


@deconstructible
class PathTraversalValidator:
    """
    Validador para prevenir path traversal en rutas de archivos.
    
    Uso: Aplicar a cualquier campo que acepte rutas de archivos o directorios.
    """
    
    MESSAGES = {
        'path_traversal_detected': "Se detectó intento de path traversal (../, ..\\, etc.).",
        'absolute_path_not_allowed': "No se permiten rutas absolutas.",
        'invalid_path': "Ruta de archivo inválida.",
    }
    
    def __init__(self, message=None, allow_absolute=False, strict=True):
        self.message = message
        self.allow_absolute = allow_absolute
        self.strict = strict
    
    def __call__(self, value: str):
        if not value:
            return
        
        value_str = str(value).strip()
        detected = []
        
        # Verificar path traversal patterns
        for pattern in PATH_TRAVERSAL_REGEX:
            if pattern.search(value_str):
                detected.append(pattern.pattern)
        
        # Verificar ruta absoluta
        if not self.allow_absolute:
            if os.path.isabs(value_str) or value_str.startswith('/') or re.match(r'^[A-Za-z]:[\\/]', value_str):
                detected.append('absolute_path')
        
        # Verificar null bytes
        if '\x00' in value_str:
            detected.append('null_byte')
        
        if detected:
            import logging
            sec_logger = logging.getLogger('scgv.security')
            sec_logger.warning(
                f"Intento de path traversal detectado: {value_str}",
                extra={
                    'detected_patterns': detected,
                    'input': value_str,
                }
            )
            
            if self.strict:
                raise ValidationError(
                    self.MESSAGES['path_traversal_detected'],
                    code='path_traversal_detected'
                )
    
    def __eq__(self, other):
        return (
            isinstance(other, PathTraversalValidator) and
            self.allow_absolute == other.allow_absolute and
            self.strict == other.strict
        )


def sanitize_file_path(path: str, base_dir: str = None) -> str:
    """
    Sanitiza una ruta de archivo, resolviéndola relativa a base_dir.
    
    Args:
        path: Ruta a sanitizar
        base_dir: Directorio base permitido (resuelve y verifica que esté dentro)
    
    Returns:
        Ruta segura normalizada
    
    Raises:
        ValidationError: Si la ruta escapa del base_dir o es inválida
    """
    if not path:
        return ''
    
    # Normalizar
    path = path.strip().replace('\\', '/')
    
    # Remover null bytes
    path = path.replace('\x00', '')
    
    # Resolver path relativo
    try:
        resolved = Path(path).resolve()
    except (ValueError, OSError):
        raise ValidationError("Ruta inválida", code='invalid_path')
    
    # Si hay base_dir, verificar que esté dentro
    if base_dir:
        try:
            base_resolved = Path(base_dir).resolve()
            resolved.relative_to(base_resolved)
        except ValueError:
            raise ValidationError("La ruta escapa del directorio permitido", code='path_traversal')
    
    return str(resolved)


# Instancias listas para usar
path_traversal_validator = PathTraversalValidator(strict=True)
path_traversal_validator_monitor = PathTraversalValidator(strict=False)


# ==============================================================================
# PREVENCIÓN DE XXE (XML EXTERNAL ENTITY) EN PARSING XML
# ==============================================================================

def parse_xml_safely(xml_string: str, resolve_entities: bool = False):
    """
    Parsea XML de forma segura usando defusedxml (previene XXE).
    
    Args:
        xml_string: String XML a parsear
        resolve_entities: Si True, resuelve entidades (NO recomendado para XML externo)
    
    Returns:
        ElementTree.Element root
    
    Raises:
        ValidationError: Si el XML es malicioso o malformado
    """
    if not xml_string or not xml_string.strip():
        raise ValidationError("XML vacío", code='empty_xml')
    
    # Verificar tamaño
    if len(xml_string) > 10 * 1024 * 1024:  # 10 MB max
        raise ValidationError("XML demasiado grande", code='xml_too_large')
    
    try:
        # defusedxml previene XXE por defecto
        # Usar fromstring directamente (defusedxml parchea ET.fromstring)
        root = SafeElementTree.fromstring(xml_string)
        return root
    except SafeElementTree.ParseError as e:
        raise ValidationError(f"XML malformado: {str(e)}", code='xml_parse_error')
    except Exception as e:
        # defusedxml lanza excepciones específicas para XXE attempts
        import logging
        logging.getLogger('scgv.security').warning(
            f"Intento de XXE detectado: {str(e)}",
            extra={'xml_preview': xml_string[:500]}
        )
        raise ValidationError("XML contiene entidades externas prohibidas (XXE)", code='xxe_detected')


def parse_xml_safely_minidom(xml_string: str):
    """Versión con minidom para compatibilidad."""
    if not xml_string or not xml_string.strip():
        raise ValidationError("XML vacío", code='empty_xml')
    
    try:
        # defusedxml minidom también previene XXE
        dom = SafeMinidom.parseString(xml_string, forbid_dtd=True)
        return dom
    except Exception as e:
        import logging
        logging.getLogger('scgv.security').warning(
            f"Error parseando XML (posible XXE): {str(e)}",
            extra={'xml_preview': xml_string[:500]}
        )
        raise ValidationError("XML inválido o contiene entidades prohibidas", code='xml_parse_error')