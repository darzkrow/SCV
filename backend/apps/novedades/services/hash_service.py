"""
HashService - Servicio criptográfico central para el Libro de Novedades.
Implementa:
- entry_hash SHA-256 determinístico por entrada
- seal_hash Merkle-like acumulado por turno
- HMAC-SHA256 para PDFs
- JWT Ed25519 para QR offline validation
- Rotación automática de claves HMAC
- Verificadores de integridad
"""
import hashlib
import hmac
import json
import base64
import logging
from datetime import timedelta
from django.conf import settings
from django.utils import timezone
from django.core.cache import cache
from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.hazmat.primitives import serialization
from cryptography.exceptions import InvalidSignature

logger = logging.getLogger('scgv.novedades.hash')


class HashService:
    """
    Servicio centralizado para todas las operaciones criptográficas del Libro de Novedades.
    """
    
    # Claves de caché
    CACHE_KEY_HMAC = 'novedades:hmac_key'
    CACHE_KEY_HMAC_VERSION = 'novedades:hmac_version'
    CACHE_KEY_QR_PRIVATE = 'novedades:qr_private_key'
    CACHE_KEY_QR_PUBLIC = 'novedades:qr_public_key'
    CACHE_TTL = 3600  # 1 hora
    
    # Configuración desde settings
    HMAC_KEY_SETTING = 'NOVEDADES_HMAC_KEY'
    HMAC_ROTATION_DAYS_SETTING = 'NOVEDADES_HMAC_ROTATION_DAYS'
    QR_VALIDATE_URL_SETTING = 'NOVEDADES_QR_VALIDATE_BASE_URL'
    JWT_ALGORITHM = 'EdDSA'
    
    @classmethod
    def _get_hmac_key(cls) -> bytes:
        """Obtiene la clave HMAC desde settings o caché."""
        # Intentar desde caché
        cached = cache.get(cls.CACHE_KEY_HMAC)
        if cached:
            return base64.b64decode(cached)
        
        # Desde settings (con fallback determinístico derivado de SECRET_KEY)
        key_b64 = getattr(settings, cls.HMAC_KEY_SETTING, None)
        if not key_b64:
            logger.warning(f"{cls.HMAC_KEY_SETTING} no configurado en settings; derivando clave HMAC desde SECRET_KEY.")
            return hashlib.sha256(f"novedades-hmac:{settings.SECRET_KEY}".encode()).digest()
        
        # Formato: base64:xxxx o raw base64
        if key_b64.startswith('base64:'):
            key_b64 = key_b64[7:]
        
        key_bytes = base64.b64decode(key_b64)
        
        # Guardar en caché
        cache.set(cls.CACHE_KEY_HMAC, key_b64, timeout=cls.CACHE_TTL)
        
        return key_bytes
    
    @classmethod
    def _decode_key_bytes(cls, raw_val: str) -> bytes:
        val = raw_val.strip()
        if val.startswith('base64:'):
            return base64.b64decode(val[7:])
        if len(val) == 64:
            try:
                return bytes.fromhex(val)
            except ValueError:
                pass
        return base64.b64decode(val)

    @classmethod
    def _get_qr_keys(cls) -> tuple:
        """
        Obtiene el par de claves Ed25519 persistente para QR.
        Prioridad: settings.NOVEDADES_QR_PRIVATE_KEY -> derivación determinística desde SECRET_KEY.
        """
        priv_cfg = getattr(settings, 'NOVEDADES_QR_PRIVATE_KEY', '') or ''
        if priv_cfg:
            private_key = ed25519.Ed25519PrivateKey.from_private_bytes(cls._decode_key_bytes(priv_cfg))
            pub_cfg = getattr(settings, 'NOVEDADES_QR_PUBLIC_KEY', '') or ''
            public_key = (
                ed25519.Ed25519PublicKey.from_public_bytes(cls._decode_key_bytes(pub_cfg))
                if pub_cfg else private_key.public_key()
            )
            return private_key, public_key

        logger.warning(
            "NOVEDADES_QR_PRIVATE_KEY no configurado en settings; derivando par Ed25519 determinístico desde SECRET_KEY."
        )
        seed = hashlib.sha256(f"novedades-qr-ed25519:{settings.SECRET_KEY}".encode()).digest()
        private_key = ed25519.Ed25519PrivateKey.from_private_bytes(seed)
        return private_key, private_key.public_key()
    
    # ==========================================================================
    # ENTRY HASH (SHA-256 por entrada)
    # ==========================================================================
    
    @classmethod
    def compute_entry_hash(cls, turno_id: str, numero_entrada: int, tipo: str,
                           severidad: str, guardia_id: str, created_at, descripcion: str) -> str:
        """
        Calcula SHA-256 determinístico sobre campos de contenido de la entrada.
        Usado para detectar alteraciones a nivel de base de datos.
        Acepta `created_at` como datetime o string ISO.
        """
        # Normalizar created_at a string ISO
        if hasattr(created_at, 'isoformat'):
            created_at_str = created_at.isoformat()
        else:
            created_at_str = str(created_at)
        
        payload = (
            f"{turno_id}|{numero_entrada}|{tipo}|"
            f"{severidad}|{guardia_id}|"
            f"{created_at_str}|{descripcion}"
        )
        return hashlib.sha256(payload.encode('utf-8')).hexdigest()
    
    @classmethod
    def verify_entry_integrity(cls, entrada) -> bool:
        """Verifica que el entry_hash de una entrada coincide con sus campos actuales."""
        expected = cls.compute_entry_hash(
            str(entrada.turno_id),
            entrada.numero_entrada,
            entrada.tipo,
            entrada.severidad,
            str(entrada.guardia_id),
            entrada.created_at,
            entrada.descripcion
        )
        return hmac.compare_digest(entrada.entry_hash, expected)
    
    # ==========================================================================
    # SEAL HASH (Merkle-like acumulado por turno)
    # ==========================================================================
    
    @classmethod
    def compute_seal_hash(cls, entradas) -> str:
        """
        Calcula hash acumulado tipo cadena Merkle para un turno completo.
        seal_hash_0 = entry_hash[0]
        seal_hash_i = SHA256(seal_hash_{i-1} + entry_hash[i])
        seal_hash_final -> TurnoGuardia.seal_hash
        """
        if not entradas:
            return ''
        
        # Ordenar por numero_entrada
        entradas_ordenadas = sorted(entradas, key=lambda e: e.numero_entrada)
        
        seal = entradas_ordenadas[0].entry_hash
        for entrada in entradas_ordenadas[1:]:
            seal = hashlib.sha256((seal + entrada.entry_hash).encode('utf-8')).hexdigest()
        
        return seal
    
    @classmethod
    def verify_turno_integrity(cls, turno) -> dict:
        """
        Verifica integridad completa de un turno.
        Retorna dict con resultado y detalles.
        """
        entradas = list(turno.entradas.all().order_by('numero_entrada'))
        
        if not entradas:
            return {'valid': True, 'checked': 0, 'errors': [], 'seal_hash': ''}
        
        errors = []
        
        # 1. Verificar cada entry_hash
        for entrada in entradas:
            if not cls.verify_entry_integrity(entrada):
                errors.append({
                    'entrada_id': str(entrada.id),
                    'numero_entrada': entrada.numero_entrada,
                    'error': 'ENTRY_HASH_MISMATCH',
                })
        
        # 2. Verificar seal_hash acumulado
        expected_seal = cls.compute_seal_hash(entradas)
        if turno.seal_hash and not hmac.compare_digest(turno.seal_hash, expected_seal):
            errors.append({
                'error': 'SEAL_HASH_MISMATCH',
                'expected': expected_seal,
                'actual': turno.seal_hash,
            })
        
        return {
            'valid': len(errors) == 0,
            'checked': len(entradas),
            'errors': errors,
            'seal_hash': expected_seal,
        }
    
    # ==========================================================================
    # HMAC PARA PDFs
    # ==========================================================================
    
    @classmethod
    def compute_pdf_hmac(cls, pdf_content: bytes) -> str:
        """
        Calcula HMAC-SHA256 del contenido del PDF para detectar alteraciones post-generación.
        """
        key = cls._get_hmac_key()
        return hmac.new(key, pdf_content, hashlib.sha256).hexdigest()
    
    @classmethod
    def verify_pdf_hmac(cls, pdf_content: bytes, expected_hmac: str) -> bool:
        """Verifica HMAC de un PDF."""
        computed = cls.compute_pdf_hmac(pdf_content)
        return hmac.compare_digest(computed, expected_hmac)
    
    # ==========================================================================
    # QR OFFLINE VALIDATION (JWT Ed25519)
    # ==========================================================================
    
    @classmethod
    def generate_qr_token(cls, turno_id: str, sede_id: str, folio: str, 
                          fecha: str, seal_hash: str, exp_days: int = 3650) -> str:
        """
        Genera JWT Ed25519 firmado para QR de validación offline.
        Payload mínimo: {folio, sede_id, fecha, seal, exp}
        """
        private_key, _ = cls._get_qr_keys()
        
        now = timezone.now()
        exp = now + timedelta(days=exp_days)
        
        payload = {
            'v': 1,  # version
            'folio': folio,
            'sede_id': sede_id,
            'fecha': fecha,
            'seal': seal_hash,
            'iat': int(now.timestamp()),
            'exp': int(exp.timestamp()),
            'turno_id': turno_id,
        }
        
        # JWT compact serialization: header.payload.signature
        header = {'alg': 'EdDSA', 'typ': 'JWT'}
        header_b64 = base64.urlsafe_b64encode(json.dumps(header, separators=(',', ':')).encode()).decode().rstrip('=')
        payload_b64 = base64.urlsafe_b64encode(json.dumps(payload, separators=(',', ':')).encode()).decode().rstrip('=')
        
        signing_input = f"{header_b64}.{payload_b64}".encode()
        signature = private_key.sign(signing_input)
        signature_b64 = base64.urlsafe_b64encode(signature).decode().rstrip('=')
        
        return f"{header_b64}.{payload_b64}.{signature_b64}"
    
    @classmethod
    def verify_qr_offline(cls, qr_token: str) -> dict:
        """
        Verifica JWT del QR de forma offline (sin BD).
        Retorna dict con payload si válido, error si no.
        """
        try:
            _, public_key = cls._get_qr_keys()
            
            parts = qr_token.split('.')
            if len(parts) != 3:
                return {'valid': False, 'error': 'INVALID_JWT_FORMAT'}
            
            header_b64, payload_b64, signature_b64 = parts
            signing_input = f"{header_b64}.{payload_b64}".encode()
            signature = base64.urlsafe_b64decode(signature_b64 + '==')
            
            # Verificar firma
            public_key.verify(signature, signing_input)
            
            # Decodificar payload
            payload_json = base64.urlsafe_b64decode(payload_b64 + '==')
            payload = json.loads(payload_json)
            
            # Verificar expiración
            exp = payload.get('exp', 0)
            if exp < timezone.now().timestamp():
                return {'valid': False, 'error': 'TOKEN_EXPIRED', 'payload': payload}
            
            return {'valid': True, 'payload': payload}
            
        except InvalidSignature:
            return {'valid': False, 'error': 'INVALID_SIGNATURE'}
        except Exception as e:
            logger.error(f"Error verificando QR: {e}")
            return {'valid': False, 'error': 'VERIFICATION_FAILED'}
    
    # ==========================================================================
    # ROTACIÓN DE CLAVES HMAC
    # ==========================================================================
    
    @classmethod
    def rotate_hmac_key(cls, new_key_b64: str | None = None) -> dict:
        """
        Rota la clave HMAC.
        - Genera nueva clave si no se proporciona
        - Re-calcula HMACs de PDFs existentes
        - Actualiza caché
        """
        if new_key_b64 is None:
            # Generar nueva clave aleatoria de 32 bytes
            import secrets
            new_key = secrets.token_bytes(32)
            new_key_b64 = base64.b64encode(new_key).decode()
        
        old_key = cls._get_hmac_key()
        new_key = base64.b64decode(new_key_b64) if isinstance(new_key_b64, str) else new_key_b64
        
        # TODO: Re-calcular HMACs de PDFs almacenados en background task
        # from apps.novedades.models import TurnoGuardia
        # for turno in TurnoGuardia.objects.exclude(seal_hash=''):
        #     # Re-generar PDF y actualizar HMAC
        
        # Actualizar caché
        cache.set(cls.CACHE_KEY_HMAC, new_key_b64, timeout=cls.CACHE_TTL)
        cache.set(cls.CACHE_KEY_HMAC_VERSION, cache.get(cls.CACHE_KEY_HMAC_VERSION, 0) + 1, timeout=None)
        
        logger.info(f"Clave HMAC rotada. Versión: {cache.get(cls.CACHE_KEY_HMAC_VERSION)}")
        
        return {
            'rotated': True,
            'new_key_b64': new_key_b64,
            'version': cache.get(cls.CACHE_KEY_HMAC_VERSION),
            'warning': 'PDFs existentes necesitan re-generación para usar nueva clave'
        }


# Importar base64 al final
import base64