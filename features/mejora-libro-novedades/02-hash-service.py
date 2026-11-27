# 🔐 HashService - Integridad Criptográfica para Libro de Novedades
## backend/apps/novedades/services/hash_service.py

import hashlib
import hmac
import base64
from django.conf import settings
from django.utils import timezone

class HashService:
    """
    Servicio centralizado para operaciones criptográficas del Libro de Novedades.
    Garantiza inmutabilidad, trazabilidad y validez legal (LMDFE Art. 16).
    """
    
    # Constantes
    HASH_ALGORITHM = 'sha256'
    HMAC_ALGORITHM = 'sha256'
    QR_TOKEN_VERSION = 1
    QR_TOKEN_TTL_DAYS = 365 * 10  # 10 años para validación offline
    
    @classmethod
    def compute_entry_hash(cls, entrada) -> str:
        """
        Calcula SHA-256 determinístico sobre campos de contenido inmutables.
        Debe coincidir exactamente con el almacenado en entrada.entry_hash.
        
        Campos incluidos (orden fijo):
        - turno_id (UUID)
        - numero_entrada (int)
        - tipo (str)
        - severidad (str)
        - guardia_id (UUID)
        - created_at (ISO 8601 UTC)
        - descripcion (str)
        """
        # Usar created_at en UTC para consistencia
        created_at_iso = entrada.created_at.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')
        
        payload = (
            f"{entrada.turno_id}|"
            f"{entrada.numero_entrada}|"
            f"{entrada.tipo}|"
            f"{entrada.severidad}|"
            f"{entrada.guardia_id}|"
            f"{created_at_iso}|"
            f"{entrada.descripcion}"
        )
        
        return hashlib.sha256(payload.encode('utf-8')).hexdigest()
    
    @classmethod
    def compute_seal_hash(cls, entradas) -> str:
        """
        Calcula hash acumulado tipo cadena Merkle para el turno completo.
        
        Algoritmo:
        seal_0 = hash(entrada_0)
        seal_i = SHA256(seal_{i-1} + hash(entrada_i))
        seal_final = seal_n
        
        Garantiza que cualquier alteración en cualquier entrada rompe la cadena.
        """
        if not entradas:
            return ""
        
        # Ordenar por numero_entrada para consistencia
        entradas_ordenadas = sorted(entradas, key=lambda e: e.numero_entrada)
        
        seal = cls.compute_entry_hash(entradas_ordenadas[0])
        for entrada in entradas_ordenadas[1:]:
            entry_hash = cls.compute_entry_hash(entrada)
            seal = hashlib.sha256((seal + entry_hash).encode('utf-8')).hexdigest()
        
        return seal
    
    @classmethod
    def compute_pdf_hmac(cls, pdf_bytes: bytes) -> str:
        """
        Calcula HMAC-SHA256 del PDF para validar integridad post-generación.
        Usa clave rotativa NOVEDADES_HMAC_KEY.
        """
        key = cls._get_hmac_key()
        return hmac.new(key, pdf_bytes, hashlib.sha256).hexdigest()
    
    @classmethod
    def verify_pdf_hmac(cls, pdf_bytes: bytes, expected_hmac: str) -> bool:
        """Verifica HMAC de PDF generado."""
        computed = cls.compute_pdf_hmac(pdf_bytes)
        return hmac.compare_digest(computed, expected_hmac)
    
    @classmethod
    def verify_entry_integrity(cls, entrada) -> bool:
        """
        Verifica que el entry_hash almacenado coincide con el contenido actual.
        Retorna True si íntegro, False si alterado.
        """
        expected = cls.compute_entry_hash(entrada)
        return hmac.compare_digest(entrada.entry_hash, expected)
    
    @classmethod
    def verify_turno_integrity(cls, turno) -> bool:
        """
        Verifica integridad completa del turno:
        1. Cada entrada tiene entry_hash válido
        2. seal_hash acumulado coincide
        """
        entradas = list(turno.entradas.all().order_by('numero_entrada'))
        
        # Verificar cada entrada individualmente
        for entrada in entradas:
            if not cls.verify_entry_integrity(entrada):
                return False
        
        # Verificar seal_hash acumulado
        expected_seal = cls.compute_seal_hash(entradas)
        return hmac.compare_digest(turno.seal_hash, expected_seal)
    
    @classmethod
    def _get_hmac_key(cls) -> bytes:
        """
        Obtiene clave HMAC desde settings.
        Soporta formato base64: 'base64:xxxx' o raw bytes.
        """
        key_setting = getattr(settings, 'NOVEDADES_HMAC_KEY', '')
        
        if key_setting.startswith('base64:'):
            return base64.b64decode(key_setting[7:])
        elif key_setting:
            return key_setting.encode('utf-8')
        else:
            # Fallback seguro - en producción DEBE configurarse
            return settings.SECRET_KEY.encode('utf-8')[:32]
    
    # === QR Token Firmado (JWT) para Validación Offline ===
    
    @classmethod
    def generate_qr_token(cls, turno) -> str:
        """
        Genera JWT firmado para QR de validación offline.
        Payload incluye: folio, sede, fecha, seal_hash, timestamp, versión.
        """
        import jwt
        from datetime import datetime, timedelta
        
        payload = {
            'v': cls.QR_TOKEN_VERSION,
            'folio': turno.numero_folio,
            'sede_id': str(turno.sede_id),
            'fecha': turno.fecha.isoformat(),
            'seal': turno.seal_hash,
            'ts': int(timezone.now().timestamp()),
            'exp': int((timezone.now() + timedelta(days=cls.QR_TOKEN_TTL_DAYS)).timestamp()),
            'iat': int(timezone.now().timestamp()),
        }
        
        # Firmar con clave privada Ed25519 (misma que JWT principal)
        private_key = getattr(settings, 'JWT_PRIVATE_KEY_HEX', None)
        if private_key:
            private_key_bytes = bytes.fromhex(private_key)
            return jwt.encode(payload, private_key_bytes, algorithm='EdDSA')
        else:
            # Fallback HS256 si no hay claves asimétricas
            return jwt.encode(payload, settings.SECRET_KEY, algorithm='HS256')
    
    @classmethod
    def verify_qr_token(cls, token: str) -> dict:
        """
        Verifica y decodifica JWT del QR.
        Retorna payload si válido, lanza excepción si inválido.
        """
        import jwt
        
        # Intentar con clave pública Ed25519 primero
        public_key = getattr(settings, 'JWT_PUBLIC_KEY_HEX', None)
        if public_key:
            public_key_bytes = bytes.fromhex(public_key)
            try:
                return jwt.decode(token, public_key_bytes, algorithms=['EdDSA'])
            except jwt.InvalidTokenError:
                pass
        
        # Fallback HS256
        try:
            return jwt.decode(token, settings.SECRET_KEY, algorithms=['HS256'])
        except jwt.InvalidTokenError as e:
            raise ValueError(f"Token QR inválido: {e}")
    
    @classmethod
    def verify_qr_offline(cls, token: str, expected_seal: str = None) -> dict:
        """
        Validación completa offline del QR.
        Verifica: firma, expiración, seal_hash coincide (si provisto).
        """
        payload = cls.verify_qr_token(token)
        
        # Verificar seal_hash si se proporciona
        if expected_seal and not hmac.compare_digest(payload.get('seal', ''), expected_seal):
            raise ValueError("Seal hash no coincide con el almacenado")
        
        return {
            'valido': True,
            'folio': payload.get('folio'),
            'sede_id': payload.get('sede_id'),
            'fecha': payload.get('fecha'),
            'seal': payload.get('seal'),
            'timestamp': payload.get('ts'),
        }


# === Funciones de Conveniencia para Modelos ===

def calcular_entry_hash(entrada) -> str:
    """Wrapper para uso en modelo EntradaNovedad.save()"""
    return HashService.compute_entry_hash(entrada)

def calcular_seal_hash_turno(turno) -> str:
    """Wrapper para uso en TurnoGuardia.cerrar_turno()"""
    entradas = list(turno.entradas.all().order_by('numero_entrada'))
    return HashService.compute_seal_hash(entradas)

def generar_qr_turno(turno) -> str:
    """Wrapper para generar QR token en cierre de turno"""
    return HashService.generate_qr_token(turno)