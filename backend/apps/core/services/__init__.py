"""
Servicios Core de SCGV
======================

Módulos de servicio reutilizables:
- image_service: Sanitización, validación y cifrado de fotos biométricas
- redis_client: Cliente Redis centralizado con connection pooling
"""

from apps.core.services.image_service import (
    validar_archivo_foto,
    sanitizar_y_cifrar_foto,
    descifrar_foto,
    verificar_integridad_foto,
    obtener_info_foto,
    PhotoValidationError,
)

from apps.core.redis_client import (
    get_redis_client,
    get_redis_client_for_testing,
    redis_zadd,
    redis_zrem,
    redis_zrange,
    redis_zcard,
    redis_set,
    redis_get,
    redis_delete,
    redis_incr,
    redis_expire,
    redis_keys,
    redis_scan_iter,
)

__all__ = [
    'validar_archivo_foto',
    'sanitizar_y_cifrar_foto',
    'descifrar_foto',
    'verificar_integridad_foto',
    'obtener_info_foto',
    'PhotoValidationError',
    'get_redis_client',
    'get_redis_client_for_testing',
    'redis_zadd',
    'redis_zrem',
    'redis_zrange',
    'redis_zcard',
    'redis_set',
    'redis_get',
    'redis_delete',
    'redis_incr',
    'redis_expire',
    'redis_keys',
    'redis_scan_iter',
]