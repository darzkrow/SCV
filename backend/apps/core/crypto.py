import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings

class AESGCMCryptoService:
    """
    Servicio de cifrado simétrico autenticado AES-256-GCM.
    Utilizado para cifrar en reposo fotografías biométricas faciales y datos sensibles.
    """
    @classmethod
    def get_key(cls) -> bytes:
        hex_key = getattr(settings, 'FOTOS_ENCRYPTION_KEY', '') or ''
        if len(hex_key) == 64:
            return bytes.fromhex(hex_key)
        if not settings.DEBUG:
            raise RuntimeError(
                "FOTOS_ENCRYPTION_KEY debe ser 64 caracteres hex (32 bytes AES-256) en producción."
            )
        return bytes.fromhex('0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef')

    @classmethod
    def cifrar(cls, raw_data: bytes, associated_data: str = "") -> bytes:
        """
        Cifra datos en bruto usando AES-256-GCM.
        Estructura del payload cifrado: [12 bytes IV / Nonce] + [Ciphertext + Tag de 16 bytes]
        """
        aesgcm = AESGCM(cls.get_key())
        nonce = os.urandom(12) # 96 bits nonce recomendado para GCM
        aad = associated_data.encode('utf-8') if associated_data else None
        ciphertext = aesgcm.encrypt(nonce, raw_data, aad)
        return nonce + ciphertext

    @classmethod
    def descifrar(cls, encrypted_payload: bytes, associated_data: str = "") -> bytes:
        """
        Descifra un payload generado por cifrar().
        Lanza excepción si el tag de autenticación no coincide (datos alterados).
        """
        if len(encrypted_payload) < 28:
            raise ValueError("El payload cifrado es demasiado corto para contener IV y Tag.")
        
        nonce = encrypted_payload[:12]
        ciphertext = encrypted_payload[12:]
        aad = associated_data.encode('utf-8') if associated_data else None
        
        aesgcm = AESGCM(cls.get_key())
        return aesgcm.decrypt(nonce, ciphertext, aad)
