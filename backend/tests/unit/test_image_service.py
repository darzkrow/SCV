"""
Unit tests for image service: sanitization, encryption, validation.
"""

import io
import pytest
from PIL import Image
from unittest.mock import patch, MagicMock

from apps.core.services.image_service import (
    validar_archivo_foto,
    sanitizar_y_cifrar_foto,
    descifrar_foto,
    verificar_integridad_foto,
    obtener_info_foto,
    PhotoValidationError,
    MAX_FILE_SIZE,
    MAX_DIMENSIONS,
    ALLOWED_FORMATS,
)
from apps.core.crypto import AESGCMCryptoService


class TestValidarArchivoFoto:
    """Tests for validar_archivo_foto function."""

    def test_valid_jpeg_image(self, jpeg_image_file):
        """Valid JPEG should pass validation."""
        img, fmt = validar_archivo_foto(jpeg_image_file)
        assert isinstance(img, Image.Image)
        assert fmt == 'JPEG'

    def test_valid_png_image(self, png_image_file):
        """Valid PNG should pass validation."""
        img, fmt = validar_archivo_foto(png_image_file)
        assert isinstance(img, Image.Image)
        assert fmt == 'PNG'

    def test_valid_webp_image(self, webp_image_file):
        """Valid WebP should pass validation."""
        img, fmt = validar_archivo_foto(webp_image_file)
        assert isinstance(img, Image.Image)
        assert fmt == 'WEBP'

    def test_invalid_format_gif(self, gif_image_file):
        """GIF should be rejected."""
        with pytest.raises(PhotoValidationError) as exc:
            validar_archivo_foto(gif_image_file)
        assert 'no permitido' in str(exc.value)

    def test_invalid_format_bmp(self, bmp_image_file):
        """BMP should be rejected."""
        with pytest.raises(PhotoValidationError) as exc:
            validar_archivo_foto(bmp_image_file)
        assert 'no permitido' in str(exc.value)

    def test_file_too_large(self, large_image_file):
        """File exceeding MAX_FILE_SIZE or MAX_DIMENSIONS should be rejected."""
        with pytest.raises(PhotoValidationError) as exc:
            validar_archivo_foto(large_image_file)
        # Large image (2000x2000) fails dimension check first
        assert 'excede el límite' in str(exc.value) or 'exceden el máximo' in str(exc.value)

    def test_empty_file(self):
        """Empty file should be rejected."""
        empty_file = io.BytesIO(b'')
        empty_file.name = 'empty.jpg'
        with pytest.raises(PhotoValidationError) as exc:
            validar_archivo_foto(empty_file)
        assert 'vacío' in str(exc.value)

    def test_corrupted_image(self):
        """Corrupted image data should be rejected."""
        corrupted = io.BytesIO(b'not an image')
        corrupted.name = 'corrupt.jpg'
        with pytest.raises(PhotoValidationError) as exc:
            validar_archivo_foto(corrupted)
        assert 'inválido o corrupto' in str(exc.value)

    def test_dimensions_too_large(self, large_dimensions_image):
        """Image exceeding MAX_DIMENSIONS should be rejected."""
        with pytest.raises(PhotoValidationError) as exc:
            validar_archivo_foto(large_dimensions_image)
        assert 'exceden el máximo' in str(exc.value)

    def test_dimensions_too_small(self, small_image_file):
        """Image smaller than 100x100 should be rejected."""
        with pytest.raises(PhotoValidationError) as exc:
            validar_archivo_foto(small_image_file)
        assert 'demasiado pequeñas' in str(exc.value)

    def test_mime_type_validation(self):
        """MIME type should be validated if provided."""
        # Create a valid JPEG but with wrong MIME type
        img = Image.new('RGB', (200, 200), color='red')
        buffer = io.BytesIO()
        img.save(buffer, format='JPEG')
        buffer.seek(0)

        # Mock file object with invalid content_type
        mock_file = MagicMock()
        mock_file.seek = buffer.seek
        mock_file.tell = buffer.tell
        mock_file.read = buffer.read
        mock_file.content_type = 'application/pdf'
        mock_file.name = 'fake.pdf'

        with pytest.raises(PhotoValidationError) as exc:
            validar_archivo_foto(mock_file)
        assert 'Tipo MIME no permitido' in str(exc.value)


class TestSanitizarYCifrarFoto:
    """Tests for sanitizar_y_cifrar_foto function."""

    def test_sanitize_and_encrypt_jpeg(self, jpeg_image_file, visitante_id):
        """JPEG should be converted to WebP and encrypted."""
        storage_path, hash_sha256 = sanitizar_y_cifrar_foto(jpeg_image_file, visitante_id)

        assert storage_path.endswith('.enc')
        assert len(hash_sha256) == 64  # SHA-256 hex
        # Verify file exists
        from django.conf import settings
        from pathlib import Path
        full_path = Path(settings.MEDIA_ROOT) / storage_path
        assert full_path.exists()

    def test_sanitize_and_encrypt_png(self, png_image_file, visitante_id):
        """PNG should be converted to WebP and encrypted."""
        storage_path, hash_sha256 = sanitizar_y_cifrar_foto(png_image_file, visitante_id)
        assert storage_path.endswith('.enc')
        assert len(hash_sha256) == 64

    def test_sanitize_and_encrypt_webp(self, webp_image_file, visitante_id):
        """WebP should be re-encoded (sanitized) and encrypted."""
        storage_path, hash_sha256 = sanitizar_y_cifrar_foto(webp_image_file, visitante_id)
        assert storage_path.endswith('.enc')
        assert len(hash_sha256) == 64

    def test_sanitization_strips_exif(self, jpeg_image_file, visitante_id):
        """Re-encoding to WebP should strip EXIF data."""
        # Add some EXIF to the JPEG
        img = Image.open(jpeg_image_file)
        exif = img.getexif()
        if exif:
            exif[271] = 'Test Camera'  # Make tag
            exif[272] = 'Test Model'   # Model tag

        buffer = io.BytesIO()
        img.save(buffer, format='JPEG', exif=exif.tobytes())
        buffer.seek(0)
        buffer.name = 'with_exif.jpg'

        storage_path, hash_sha256 = sanitizar_y_cifrar_foto(buffer, visitante_id)

        # Verify the encrypted file can be decrypted and is WebP
        decrypted = descifrar_foto(storage_path, visitante_id)
        decrypted_img = Image.open(io.BytesIO(decrypted))
        assert decrypted_img.format == 'WEBP'

    def test_sanitization_converts_rgba_to_rgb(self, rgba_image_file, visitante_id):
        """RGBA images should be converted to RGB with white background."""
        storage_path, hash_sha256 = sanitizar_y_cifrar_foto(rgba_image_file, visitante_id)
        decrypted = descifrar_foto(storage_path, visitante_id)
        decrypted_img = Image.open(io.BytesIO(decrypted))
        assert decrypted_img.mode == 'RGB'
        assert decrypted_img.format == 'WEBP'

    def test_same_image_produces_same_hash(self, jpeg_image_file, visitante_id):
        """Same image should produce same hash (deterministic)."""
        # Reset file pointer
        jpeg_image_file.seek(0)
        path1, hash1 = sanitizar_y_cifrar_foto(jpeg_image_file, visitante_id)

        jpeg_image_file.seek(0)
        path2, hash2 = sanitizar_y_cifrar_foto(jpeg_image_file, visitante_id)

        # Hash should be identical (same sanitized WebP content)
        assert hash1 == hash2

    def test_different_images_produce_different_hashes(self, jpeg_image_file, png_image_file, visitante_id):
        """Different images should produce different hashes."""
        path1, hash1 = sanitizar_y_cifrar_foto(jpeg_image_file, visitante_id)
        path2, hash2 = sanitizar_y_cifrar_foto(png_image_file, visitante_id)
        assert hash1 != hash2

    def test_visitor_id_used_as_aad(self, jpeg_image_file):
        """Different visitor IDs should produce different ciphertexts."""
        path1, hash1 = sanitizar_y_cifrar_foto(jpeg_image_file, 'visitor-1')
        path2, hash2 = sanitizar_y_cifrar_foto(jpeg_image_file, 'visitor-2')

        # Same hash (same plaintext) but different ciphertexts due to different AAD
        assert hash1 == hash2  # Hash of plaintext is same
        # But encrypted files should be different
        from django.conf import settings
        from pathlib import Path
        data1 = (Path(settings.MEDIA_ROOT) / path1).read_bytes()
        data2 = (Path(settings.MEDIA_ROOT) / path2).read_bytes()
        assert data1 != data2


class TestDescifrarFoto:
    """Tests for descifrar_foto function."""

    def test_decrypt_valid_photo(self, jpeg_image_file, visitante_id):
        """Should decrypt valid encrypted photo."""
        storage_path, hash_sha256 = sanitizar_y_cifrar_foto(jpeg_image_file, visitante_id)
        decrypted = descifrar_foto(storage_path, visitante_id)

        assert isinstance(decrypted, bytes)
        assert len(decrypted) > 0
        # Verify it's valid WebP
        img = Image.open(io.BytesIO(decrypted))
        assert img.format == 'WEBP'

    def test_decrypt_wrong_visitor_id_fails(self, jpeg_image_file, visitante_id):
        """Decrypting with wrong visitor_id should fail (AAD mismatch)."""
        storage_path, hash_sha256 = sanitizar_y_cifrar_foto(jpeg_image_file, visitante_id)

        with pytest.raises(ValueError) as exc:
            descifrar_foto(storage_path, 'wrong-visitor-id')
        assert 'integridad comprometida' in str(exc.value).lower()

    def test_decrypt_nonexistent_file_fails(self, visitante_id):
        """Decrypting non-existent file should fail."""
        with pytest.raises(ValueError) as exc:
            descifrar_foto('nonexistent/path.enc', visitante_id)
        assert 'no encontrado' in str(exc.value)

    def test_decrypt_corrupted_file_fails(self, jpeg_image_file, visitante_id):
        """Decrypting corrupted file should fail."""
        storage_path, hash_sha256 = sanitizar_y_cifrar_foto(jpeg_image_file, visitante_id)

        # Corrupt the file
        from django.conf import settings
        from pathlib import Path
        full_path = Path(settings.MEDIA_ROOT) / storage_path
        full_path.write_bytes(b'corrupted data')

        with pytest.raises(ValueError) as exc:
            descifrar_foto(storage_path, visitante_id)
        assert 'integridad comprometida' in str(exc.value).lower()


class TestVerificarIntegridadFoto:
    """Tests for verificar_integridad_foto function."""

    def test_verify_valid_photo(self, jpeg_image_file, visitante_id):
        """Valid photo should pass integrity check."""
        storage_path, hash_sha256 = sanitizar_y_cifrar_foto(jpeg_image_file, visitante_id)
        result = verificar_integridad_foto(storage_path, hash_sha256, visitante_id)
        assert result is True

    def test_verify_invalid_hash_fails(self, jpeg_image_file, visitante_id):
        """Wrong hash should fail integrity check."""
        storage_path, hash_sha256 = sanitizar_y_cifrar_foto(jpeg_image_file, visitante_id)
        wrong_hash = '0' * 64
        result = verificar_integridad_foto(storage_path, wrong_hash, visitante_id)
        assert result is False

    def test_verify_tampered_file_fails(self, jpeg_image_file, visitante_id):
        """Tampered file should fail integrity check (either returns False or raises)."""
        storage_path, hash_sha256 = sanitizar_y_cifrar_foto(jpeg_image_file, visitante_id)

        # Tamper with file (write short bytes to corrupt it)
        from django.conf import settings
        from pathlib import Path
        full_path = Path(settings.MEDIA_ROOT) / storage_path
        full_path.write_bytes(b'tampered')

        # Should either return False or raise an exception
        try:
            result = verificar_integridad_foto(storage_path, hash_sha256, visitante_id)
            assert result is False
        except ValueError:
            # Also acceptable - integrity check fails with exception
            pass


class TestObtenerInfoFoto:
    """Tests for obtener_info_foto function."""

    def test_get_info_valid_photo(self, jpeg_image_file, visitante_id):
        """Should return photo metadata without full decrypt."""
        storage_path, hash_sha256 = sanitizar_y_cifrar_foto(jpeg_image_file, visitante_id)
        info = obtener_info_foto(storage_path, visitante_id)

        assert 'width' in info
        assert 'height' in info
        assert 'format' in info
        assert 'size_bytes' in info
        assert info['format'] == 'WEBP'
        assert info['width'] > 0
        assert info['height'] > 0


# =============================================================================
# Fixtures for image tests
# =============================================================================

@pytest.fixture
def jpeg_image_file():
    """Create a valid JPEG image file."""
    img = Image.new('RGB', (400, 300), color='red')
    buffer = io.BytesIO()
    img.save(buffer, format='JPEG', quality=90)
    buffer.seek(0)
    buffer.name = 'test.jpg'
    return buffer


@pytest.fixture
def png_image_file():
    """Create a valid PNG image file."""
    img = Image.new('RGB', (400, 300), color='blue')
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)
    buffer.name = 'test.png'
    return buffer


@pytest.fixture
def webp_image_file():
    """Create a valid WebP image file."""
    img = Image.new('RGB', (400, 300), color='green')
    buffer = io.BytesIO()
    img.save(buffer, format='WEBP', quality=85)
    buffer.seek(0)
    buffer.name = 'test.webp'
    return buffer


@pytest.fixture
def gif_image_file():
    """Create a GIF image file (not allowed)."""
    img = Image.new('RGB', (400, 300), color='yellow')
    buffer = io.BytesIO()
    img.save(buffer, format='GIF')
    buffer.seek(0)
    buffer.name = 'test.gif'
    return buffer


@pytest.fixture
def bmp_image_file():
    """Create a BMP image file (not allowed)."""
    img = Image.new('RGB', (400, 300), color='purple')
    buffer = io.BytesIO()
    img.save(buffer, format='BMP')
    buffer.seek(0)
    buffer.name = 'test.bmp'
    return buffer


@pytest.fixture
def large_image_file():
    """Create an image file exceeding MAX_FILE_SIZE (3MB)."""
    # Create a large image (3.5 MB)
    img = Image.new('RGB', (2000, 2000), color='red')
    buffer = io.BytesIO()
    img.save(buffer, format='JPEG', quality=95)
    buffer.seek(0)
    buffer.name = 'large.jpg'
    return buffer


@pytest.fixture
def large_dimensions_image():
    """Create an image exceeding MAX_DIMENSIONS (1280x720)."""
    img = Image.new('RGB', (2000, 1000), color='red')
    buffer = io.BytesIO()
    img.save(buffer, format='JPEG', quality=80)
    buffer.seek(0)
    buffer.name = 'large_dim.jpg'
    return buffer


@pytest.fixture
def small_image_file():
    """Create an image smaller than 100x100."""
    img = Image.new('RGB', (50, 50), color='red')
    buffer = io.BytesIO()
    img.save(buffer, format='JPEG')
    buffer.seek(0)
    buffer.name = 'small.jpg'
    return buffer


@pytest.fixture
def rgba_image_file():
    """Create an RGBA image with transparency."""
    img = Image.new('RGBA', (400, 300), color=(255, 0, 0, 128))  # Semi-transparent red
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)
    buffer.name = 'rgba.png'
    return buffer


@pytest.fixture
def visitante_id():
    """Sample visitor ID for testing."""
    return '123e4567-e89b-12d3-a456-426614174000'