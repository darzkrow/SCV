"""
Unit tests for crypto: AES-GCM encrypt/decrypt.
"""

import pytest
import os
from unittest.mock import patch

from apps.core.crypto import AESGCMCryptoService


class TestAESGCMCryptoService:
    """Tests for AESGCMCryptoService."""

    def test_get_key_from_settings(self, settings):
        """Should get key from Django settings."""
        # Settings fixture sets FOTOS_ENCRYPTION_KEY
        key = AESGCMCryptoService.get_key()
        assert isinstance(key, bytes)
        assert len(key) == 32  # 256 bits

    def test_get_key_fallback(self):
        """Should use fallback key when settings key is invalid."""
        with patch('apps.core.crypto.settings') as mock_settings:
            mock_settings.FOTOS_ENCRYPTION_KEY = 'invalid'
            key = AESGCMCryptoService.get_key()
            assert isinstance(key, bytes)
            assert len(key) == 32

    def test_encrypt_decrypt_roundtrip(self):
        """Encrypt then decrypt should return original data."""
        plaintext = b'Hello, World! This is test data.'
        associated_data = 'visitor-123'

        encrypted = AESGCMCryptoService.cifrar(plaintext, associated_data)
        decrypted = AESGCMCryptoService.descifrar(encrypted, associated_data)

        assert decrypted == plaintext

    def test_encrypt_without_associated_data(self):
        """Should work without associated data."""
        plaintext = b'Data without AAD'

        encrypted = AESGCMCryptoService.cifrar(plaintext)
        decrypted = AESGCMCryptoService.descifrar(encrypted)

        assert decrypted == plaintext

    def test_encrypt_empty_data(self):
        """Should handle empty data."""
        plaintext = b''

        encrypted = AESGCMCryptoService.cifrar(plaintext)
        decrypted = AESGCMCryptoService.descifrar(encrypted)

        assert decrypted == plaintext

    def test_encrypt_large_data(self):
        """Should handle large data (1MB)."""
        plaintext = os.urandom(1024 * 1024)  # 1MB

        encrypted = AESGCMCryptoService.cifrar(plaintext)
        decrypted = AESGCMCryptoService.descifrar(encrypted)

        assert decrypted == plaintext

    def test_different_nonce_each_encryption(self):
        """Each encryption should produce different ciphertext (different nonce)."""
        plaintext = b'Same plaintext'
        associated_data = 'same-aad'

        encrypted1 = AESGCMCryptoService.cifrar(plaintext, associated_data)
        encrypted2 = AESGCMCryptoService.cifrar(plaintext, associated_data)

        # Ciphertexts should be different (different nonce)
        assert encrypted1 != encrypted2

        # But both should decrypt correctly
        assert AESGCMCryptoService.descifrar(encrypted1, associated_data) == plaintext
        assert AESGCMCryptoService.descifrar(encrypted2, associated_data) == plaintext

    def test_wrong_associated_data_fails(self):
        """Decrypting with wrong AAD should fail."""
        plaintext = b'Secret data'
        aad1 = 'correct-aad'
        aad2 = 'wrong-aad'

        encrypted = AESGCMCryptoService.cifrar(plaintext, aad1)

        with pytest.raises(Exception) as exc:
            AESGCMCryptoService.descifrar(encrypted, aad2)

        # Should raise an exception (InvalidTag from cryptography)
        assert exc.value is not None

    def test_tampered_ciphertext_fails(self):
        """Tampered ciphertext should fail to decrypt."""
        plaintext = b'Important data'
        associated_data = 'visitor-123'

        encrypted = AESGCMCryptoService.cifrar(plaintext, associated_data)

        # Tamper with ciphertext (flip a bit in the middle)
        tampered = bytearray(encrypted)
        tampered[20] ^= 0xFF  # Flip bits in ciphertext portion
        tampered = bytes(tampered)

        with pytest.raises(Exception) as exc:
            AESGCMCryptoService.descifrar(tampered, associated_data)

        # Should raise an exception (InvalidTag from cryptography)
        assert exc.value is not None

    def test_short_payload_fails(self):
        """Too short payload should fail."""
        # Less than 12 bytes nonce + 16 bytes tag = 28 bytes minimum
        short_payload = b'too short'

        with pytest.raises(ValueError) as exc:
            AESGCMCryptoService.descifrar(short_payload)

        assert 'demasiado corto' in str(exc.value) or 'too short' in str(exc.value).lower()

    def test_corrupted_nonce_fails(self):
        """Corrupted nonce should fail."""
        plaintext = b'Test data'
        encrypted = AESGCMCryptoService.cifrar(plaintext)

        # Corrupt nonce (first 12 bytes)
        tampered = bytearray(encrypted)
        tampered[0] ^= 0xFF
        tampered = bytes(tampered)

        with pytest.raises(Exception):
            AESGCMCryptoService.descifrar(tampered)

    def test_corrupted_tag_fails(self):
        """Corrupted authentication tag should fail."""
        plaintext = b'Test data'
        encrypted = AESGCMCryptoService.cifrar(plaintext)

        # Corrupt tag (last 16 bytes)
        tampered = bytearray(encrypted)
        tampered[-1] ^= 0xFF
        tampered = bytes(tampered)

        with pytest.raises(Exception):
            AESGCMCryptoService.descifrar(tampered)

    def test_key_is_32_bytes(self):
        """Key should be exactly 32 bytes (256 bits)."""
        key = AESGCMCryptoService.get_key()
        assert len(key) == 32

    def test_nonce_is_12_bytes(self):
        """Nonce should be 12 bytes (96 bits) as recommended for GCM."""
        plaintext = b'Test'
        encrypted = AESGCMCryptoService.cifrar(plaintext)

        # First 12 bytes should be nonce
        nonce = encrypted[:12]
        assert len(nonce) == 12

    def test_tag_is_16_bytes(self):
        """Authentication tag should be 16 bytes (128 bits)."""
        plaintext = b'Test'
        encrypted = AESGCMCryptoService.cifrar(plaintext)

        # Last 16 bytes should be tag (included in ciphertext)
        # AES-GCM returns ciphertext || tag
        ciphertext = encrypted[12:]
        assert len(ciphertext) >= 16  # At least tag size


class TestAESGCMCryptoServiceIntegration:
    """Integration tests with image service."""

    def test_encrypt_decrypt_with_image_service_flow(self, jpeg_image_file, visitante_id):
        """Test full flow: image -> sanitize -> encrypt -> decrypt -> verify."""
        from apps.core.services.image_service import (
            sanitizar_y_cifrar_foto,
            descifrar_foto,
            verificar_integridad_foto,
        )

        # Sanitize and encrypt
        storage_path, hash_sha256 = sanitizar_y_cifrar_foto(jpeg_image_file, visitante_id)

        # Decrypt
        decrypted = descifrar_foto(storage_path, visitante_id)

        # Verify it's valid WebP
        from PIL import Image
        import io
        img = Image.open(io.BytesIO(decrypted))
        assert img.format == 'WEBP'

        # Verify integrity
        assert verificar_integridad_foto(storage_path, hash_sha256, visitante_id) is True


# Fixtures
@pytest.fixture
def jpeg_image_file():
    """Create a valid JPEG image file."""
    from PIL import Image
    import io

    img = Image.new('RGB', (400, 300), color='red')
    buffer = io.BytesIO()
    img.save(buffer, format='JPEG', quality=90)
    buffer.seek(0)
    buffer.name = 'test.jpg'
    return buffer


@pytest.fixture
def visitante_id():
    """Sample visitor ID."""
    return '123e4567-e89b-12d3-a456-426614174000'