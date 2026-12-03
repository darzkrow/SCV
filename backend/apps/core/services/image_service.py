"""
Servicio de Sanitización y Cifrado de Fotografías Biométricas
=============================================================

Este módulo implementa el procesamiento seguro de imágenes faciales:
- Re-codificación a WebP (elimina EXIF, metadata, payloads incrustados)
- Validación de tamaño (máx 3MB), dimensiones (máx 1280x720), formato (JPEG/PNG/WEBP)
- Cifrado AES-256-GCM en reposo con verificación de integridad SHA-256
"""

import hashlib
import io
import os
from pathlib import Path
from typing import Tuple, Optional

from PIL import Image, ImageFile
from django.conf import settings
from django.core.exceptions import ValidationError

from apps.core.crypto import AESGCMCryptoService

# Permitir carga de imágenes truncadas para detectar archivos corruptos y limitar píxeles anti-DecompressionBomb
setattr(ImageFile, 'LOAD_TRUNCATED_IMAGES', True)
Image.MAX_IMAGE_PIXELS = 2_000_000

# Constantes de validación
MAX_FILE_SIZE = 3 * 1024 * 1024      # 3 MB
MAX_DIMENSIONS = (1280, 720)         # Ancho x Alto máximos
ALLOWED_FORMATS = {'JPEG', 'PNG', 'WEBP'}
ALLOWED_MIME_TYPES = {'image/jpeg', 'image/png', 'image/webp'}
WEBP_QUALITY = 85                    # Calidad WebP (0-100, balance calidad/tamaño)


class PhotoValidationError(ValidationError):
    """Excepción específica para errores de validación de fotos."""
    pass


def validar_archivo_foto(file_obj) -> Tuple[Image.Image, str]:
    """
    Valida un archivo de imagen subido y devuelve el objeto PIL Image y el formato detectado.
    
    Args:
        file_obj: Archivo subido (InMemoryUploadedFile, TemporaryUploadedFile, o file-like)
        
    Returns:
        Tuple[Image.Image, str]: (imagen PIL validada, formato detectado en mayúsculas)
        
    Raises:
        PhotoValidationError: Si el archivo no pasa las validaciones
    """
    # 1. Validar tamaño del archivo
    file_obj.seek(0, os.SEEK_END)
    file_size = file_obj.tell()
    file_obj.seek(0)
    
    if file_size > MAX_FILE_SIZE:
        raise PhotoValidationError(
            f"Tamaño de archivo excede el límite de {MAX_FILE_SIZE // (1024*1024)} MB. "
            f"Archivo: {file_size / (1024*1024):.2f} MB"
        )
    
    if file_size == 0:
        raise PhotoValidationError("El archivo está vacío")
    
    # 2. Validar tipo MIME (si está disponible)
    content_type = getattr(file_obj, 'content_type', None)
    if content_type and content_type not in ALLOWED_MIME_TYPES:
        raise PhotoValidationError(
            f"Tipo MIME no permitido: {content_type}. Permitidos: {', '.join(ALLOWED_MIME_TYPES)}"
        )
    
    # 3. Abrir cabecera con PIL y validar formato + dimensiones ANTES de decodificar píxeles (anti-DecompressionBomb)
    try:
        file_obj.seek(0)
        img = Image.open(file_obj)
    except Image.DecompressionBombError as e:
        raise PhotoValidationError(f"Imagen rechazada por exceso de píxeles: {str(e)}")
    except Exception as e:
        raise PhotoValidationError(f"Archivo de imagen inválido o corrupto: {str(e)}")

    detected_format = img.format
    if detected_format not in ALLOWED_FORMATS:
        raise PhotoValidationError(
            f"Formato de imagen no permitido: {detected_format}. "
            f"Permitidos: {', '.join(ALLOWED_FORMATS)}"
        )

    width, height = img.size
    max_w, max_h = MAX_DIMENSIONS
    if width > max_w or height > max_h:
        raise PhotoValidationError(
            f"Dimensiones exceden el máximo permitido ({max_w}x{max_h}). "
            f"Imagen: {width}x{height}"
        )
    if width < 100 or height < 100:
        raise PhotoValidationError(
            f"Dimensiones demasiado pequeñas para foto biométrica (mín 100x100). "
            f"Imagen: {width}x{height}"
        )

    # 4. Decodificar píxeles solo después de validar cabecera y dimensiones
    try:
        img.load()
    except Image.DecompressionBombError as e:
        raise PhotoValidationError(f"Imagen rechazada por exceso de píxeles: {str(e)}")
    except Exception as e:
        raise PhotoValidationError(f"Archivo de imagen inválido o corrupto: {str(e)}")

    return img, detected_format


def sanitizar_y_cifrar_foto(file_obj, visitante_id: str, entidad_tipo: str = 'visitante_foto') -> Tuple[str, str]:
    """
    Sanitiza una foto (re-codifica a WebP, strip EXIF, validaciones) y la cifra.
    
    Flujo:
    1. Validar archivo original (tamaño, formato, dimensiones)
    2. Re-codificar a WebP (elimina EXIF, metadata, posibles payloads maliciosos)
    3. Calcular hash SHA-256 de la imagen sanitizada (para integridad)
    4. Cifrar con AES-256-GCM
    5. Guardar archivo cifrado en storage
    
    Args:
        file_obj: Archivo de imagen subido
        visitante_id: UUID del visitante (usado como AAD en el cifrado)
        
    Returns:
        Tuple[str, str]: (ruta_relativa_archivo_cifrado, hash_sha256_hex)
        
    Raises:
        PhotoValidationError: Si validaciones fallan
    """
    # 1. Validar y obtener imagen PIL
    img, original_format = validar_archivo_foto(file_obj)
    
    # 2. Convertir a RGB si necesario (WebP no soporta todos los modos)
    if img.mode in ('RGBA', 'LA', 'P'):
        # Crear fondo blanco para transparencias
        background = Image.new('RGB', img.size, (255, 255, 255))
        if img.mode == 'P':
            img = img.convert('RGBA')
        if img.mode in ('RGBA', 'LA'):
            background.paste(img, mask=img.split()[-1])  # -1 es canal alfa
            img = background
        else:
            img = img.convert('RGB')
    elif img.mode != 'RGB':
        img = img.convert('RGB')
    
    # 3. Re-codificar a WebP en memoria (sanitización: elimina EXIF, chunks extra, etc.)
    webp_buffer = io.BytesIO()
    img.save(webp_buffer, format='WEBP', quality=WEBP_QUALITY, method=6)
    webp_data = webp_buffer.getvalue()
    
    # Verificar que el WebP resultante no exceda límite (debería ser menor)
    if len(webp_data) > MAX_FILE_SIZE:
        # Si por alguna razón creció, reducir calidad
        webp_buffer = io.BytesIO()
        img.save(webp_buffer, format='WEBP', quality=70, method=6)
        webp_data = webp_buffer.getvalue()
        
        if len(webp_data) > MAX_FILE_SIZE:
            raise PhotoValidationError(
                "La imagen sanitizada excede el tamaño máximo permitido tras compresión"
            )
    
    # 4. Calcular hash SHA-256 de la imagen SANITIZADA (WebP)
    hash_sha256 = hashlib.sha256(webp_data).hexdigest()
    
    # 5. Cifrar con AES-256-GCM usando ID de entidad como AAD (Authenticated Additional Data)
    encrypted_data = AESGCMCryptoService.cifrar(webp_data, associated_data=visitante_id)

    # 6. Guardar en tabla PostgreSQL ficherobyte
    import uuid as _uuid
    from apps.core.models import FicheroByte

    entidad_uuid = _uuid.UUID(visitante_id)
    defaults = {
        'mime_type': 'image/webp',
        'tamano_bytes': len(webp_data),
        'hash_sha256': hash_sha256,
        'contenido_cifrado': encrypted_data,
    }
    if entidad_tipo == 'visitante_foto':
        fichero, _ = FicheroByte.objects.update_or_create(
            entidad_tipo=entidad_tipo,
            entidad_id=entidad_uuid,
            defaults=defaults,
        )
    else:
        fichero = FicheroByte.objects.create(
            entidad_tipo=entidad_tipo,
            entidad_id=entidad_uuid,
            **defaults,
        )

    return f"db://ficherobyte/{fichero.id}", hash_sha256


def descifrar_foto(storage_path: str, visitante_id: str) -> bytes:
    """
    Descifra una foto almacenada y devuelve los bytes de la imagen WebP.
    
    Args:
        storage_path: Ruta relativa del archivo cifrado
        visitante_id: UUID del visitante (usado como AAD para verificación)
        
    Returns:
        bytes: Datos de la imagen WebP descifrada
        
    Raises:
        ValueError: Si el archivo no existe, está corrupto o el tag de autenticación falla
    """
    if storage_path.startswith('db://ficherobyte/'):
        from apps.core.models import FicheroByte
        fichero_id = storage_path.split('db://ficherobyte/', 1)[1].strip()
        try:
            fichero = FicheroByte.objects.get(id=fichero_id, entidad_id=visitante_id)
        except (FicheroByte.DoesNotExist, ValueError, ValidationError):
            raise ValueError(f"Fichero no encontrado en BD: {storage_path}")
        encrypted_data = bytes(fichero.contenido_cifrado)
    else:
        # Fallback retrocompatible para archivos legacy en disco con contención anti-Path-Traversal
        def _resolve_contained(base_dir: Path, rel_path: str) -> Path:
            base_resolved = base_dir.resolve()
            candidate = (base_resolved / rel_path).resolve()
            if not candidate.is_relative_to(base_resolved):
                raise ValueError("Ruta de foto inválida (fuera del directorio permitido).")
            return candidate

        full_path = _resolve_contained(Path(settings.MEDIA_ROOT), storage_path)
        if not full_path.exists():
            fotos_path = getattr(settings, 'FOTOS_STORAGE_PATH', settings.MEDIA_ROOT / 'fotos')
            full_path = _resolve_contained(Path(fotos_path), storage_path)

        if not full_path.exists():
            raise ValueError(f"Archivo de foto no encontrado: {storage_path}")

        with open(full_path, 'rb') as f:
            encrypted_data = f.read()
    
    try:
        decrypted_data = AESGCMCryptoService.descifrar(
            encrypted_data, 
            associated_data=visitante_id
        )
    except Exception as e:
        raise ValueError(f"Fallo al descifrar foto (integridad comprometida): {str(e)}")
    
    # Verificar que el resultado sea una imagen WebP válida
    try:
        img = Image.open(io.BytesIO(decrypted_data))
        img.load()
        if img.format != 'WEBP':
            raise ValueError("Datos descifrados no son una imagen WebP válida")
    except Exception as e:
        raise ValueError(f"Datos descifrados corruptos: {str(e)}")
    
    return decrypted_data


def verificar_integridad_foto(storage_path: str, expected_hash: str, visitante_id: str) -> bool:
    """
    Verifica la integridad de una foto cifrada comparando su hash SHA-256.
    
    Args:
        storage_path: Ruta relativa del archivo cifrado
        expected_hash: Hash SHA-256 esperado (hex)
        visitante_id: UUID del visitante
        
    Returns:
        bool: True si el hash coincide
    """
    decrypted = descifrar_foto(storage_path, visitante_id)
    actual_hash = hashlib.sha256(decrypted).hexdigest()
    return actual_hash == expected_hash


def obtener_info_foto(storage_path: str, visitante_id: str) -> dict:
    """
    Obtiene información de una foto sin descifrarla completamente (solo headers).
    
    Args:
        storage_path: Ruta relativa del archivo cifrado
        visitante_id: UUID del visitante
        
    Returns:
        dict: {'width': int, 'height': int, 'format': str, 'size_bytes': int}
    """
    decrypted = descifrar_foto(storage_path, visitante_id)
    img = Image.open(io.BytesIO(decrypted))
    return {
        'width': img.width,
        'height': img.height,
        'format': img.format,
        'size_bytes': len(decrypted),
    }