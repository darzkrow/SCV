"""
Custom Throttle Classes for SCGV - Rate Limiting con Redis Backend
=================================================================

Implementa throttling distribuido usando Redis para:
- LoginRateThrottle: 5/min por IP + usuario
- PreRegistroThrottle: 20/min por IP
- CheckInThrottle: 30/min por usuario
- FileUploadThrottle: 10/min por usuario

Incluye respuesta personalizada con cabecera Retry-After.
"""

import time
import logging
from typing import Optional, Tuple
from django.conf import settings
from django.core.cache import cache
from rest_framework.throttling import BaseThrottle
from rest_framework.request import Request
from rest_framework.response import Response

logger = logging.getLogger('scgv.security')


class RedisThrottleBase(BaseThrottle):
    """
    Base class para throttles basados en Redis.
    
    Usa cache framework de Django (configurado con Redis) para
    almacenar contadores con TTL automático.
    """
    
    # Sobrescribir en subclases
    scope: str = 'default'
    rate: str = '100/minute'  # formato: "N/period"
    key_prefix: str = 'throttle'
    
    def __init__(self):
        super().__init__()
        self.enabled = True
        self._parse_rate()
    
    def _parse_rate(self):
        """Parsea rate string como '5/minute' -> (5, 60)"""
        if not self.rate:
            self.num_requests = 100
            self.duration = 60
            return
        
        try:
            num, period = self.rate.split('/')
            self.num_requests = int(num)
            period = period.lower()
            
            if period in ('second', 'seconds', 's'):
                self.duration = 1
            elif period in ('minute', 'minutes', 'm'):
                self.duration = 60
            elif period in ('hour', 'hours', 'h'):
                self.duration = 3600
            elif period in ('day', 'days', 'd'):
                self.duration = 86400
            else:
                self.duration = 60
        except (ValueError, AttributeError):
            self.num_requests = 100
            self.duration = 60
    
    def get_cache_key(self, request: Request, view) -> str:
        """Genera clave de cache única. Sobrescribir en subclases."""
        raise NotImplementedError
    
    def get_ident(self, request: Request) -> str:
        """Obtiene identificador único del cliente (IP + user agent hash)."""
        xff = request.META.get('HTTP_X_FORWARDED_FOR')
        if xff:
            ip = xff.split(',')[0].strip()
        else:
            ip = request.META.get('REMOTE_ADDR', 'unknown')
        
        # Incluir user agent para mayor granularidad (opcional)
        ua_hash = hash(request.META.get('HTTP_USER_AGENT', '')) % 10000
        return f"{ip}:{ua_hash}"
    
    def allow_request(self, request: Request, view) -> bool:
        """Verifica si la request está dentro del límite (fail-open si Redis cae)."""
        if not self.enabled:
            return True

        key = self.get_cache_key(request, view)
        if not key:
            return True

        try:
            current = cache.get(key, 0)
            if current is None:
                # Fail-open cuando IGNORE_EXCEPTIONS=True y Redis no responde
                return True

            if int(current) >= self.num_requests:
                self.throttled_request = request
                self.throttled_key = key
                return False

            if int(current) == 0:
                cache.set(key, 1, self.duration)
            else:
                try:
                    cache.incr(key)
                except ValueError:
                    # La clave expiró entre cache.get y cache.incr
                    cache.set(key, 1, self.duration)
        except Exception:
            return True

        return True

    def wait(self) -> Optional[int]:
        """Segundos hasta que se permita la siguiente request."""
        if not hasattr(self, 'throttled_key') or not self.throttled_key:
            return None

        ttl_fn = getattr(cache, 'ttl', None)
        if callable(ttl_fn):
            try:
                ttl = ttl_fn(self.throttled_key)
                if isinstance(ttl, int) and ttl > 0:
                    return ttl
            except Exception:
                pass
        return self.duration
    
    def get_retry_after(self) -> int:
        """Retorna segundos para cabecera Retry-After."""
        wait_time = self.wait()
        return wait_time if wait_time else self.duration


class LoginRateThrottle(RedisThrottleBase):
    """
    Throttle para endpoint de login: 5 requests/min por IP + usuario.
    
    Combina IP y username (si se proporciona en body) para evitar
    ataques de credential stuffing tanto por IP como por cuenta.
    """
    scope = 'login'
    rate = '5/minute'
    key_prefix = 'throttle_login'
    
    def get_cache_key(self, request: Request, view) -> str:
        ident = self.get_ident(request)
        
        # Si hay username en el body, incluirlo en la clave
        username = request.data.get('username') or request.data.get('email')
        if username:
            # Normalizar username para la clave
            username = str(username).strip().lower()[:50]
            return f"{self.key_prefix}:{ident}:user:{username}"
        
        return f"{self.key_prefix}:{ident}:ip"


class PreRegistroThrottle(RedisThrottleBase):
    """
    Throttle para pre-registro de visitantes: 20 requests/min por IP.
    
    Previene abuso del endpoint de pre-registro público.
    """
    scope = 'pre_registro'
    rate = '20/minute'
    key_prefix = 'throttle_pre_registro'
    
    def get_cache_key(self, request: Request, view) -> str:
        ident = self.get_ident(request)
        return f"{self.key_prefix}:{ident}"


class CheckInThrottle(RedisThrottleBase):
    """
    Throttle para check-in/check-out: 30 requests/min por usuario autenticado.
    
    Limita operaciones de acceso físico por usuario real (no solo IP).
    """
    scope = 'checkin'
    rate = '30/minute'
    key_prefix = 'throttle_checkin'
    
    def get_cache_key(self, request: Request, view) -> str:
        if request.user and request.user.is_authenticated:
            return f"{self.key_prefix}:user:{request.user.id}"
        
        # Fallback a IP si no hay usuario autenticado
        ident = self.get_ident(request)
        return f"{self.key_prefix}:ip:{ident}"


class FileUploadThrottle(RedisThrottleBase):
    """
    Throttle para subida de archivos/fotos: 10 requests/min por usuario.
    
    Previene abuso de almacenamiento y DoS por subida masiva.
    """
    scope = 'file_upload'
    rate = '10/minute'
    key_prefix = 'throttle_file_upload'
    
    def get_cache_key(self, request: Request, view) -> str:
        if request.user and request.user.is_authenticated:
            return f"{self.key_prefix}:user:{request.user.id}"
        
        ident = self.get_ident(request)
        return f"{self.key_prefix}:ip:{ident}"


class AnonAPIThrottle(RedisThrottleBase):
    """
    Throttle genérico para API anónimas: 60 requests/min por IP.
    """
    scope = 'anon_api'
    rate = '60/minute'
    key_prefix = 'throttle_anon_api'
    
    def get_cache_key(self, request: Request, view) -> str:
        ident = self.get_ident(request)
        return f"{self.key_prefix}:{ident}"


class AuthenticatedAPIThrottle(RedisThrottleBase):
    """
    Throttle genérico para API autenticadas: 300 requests/min por usuario.
    """
    scope = 'auth_api'
    rate = '300/minute'
    key_prefix = 'throttle_auth_api'
    
    def get_cache_key(self, request: Request, view) -> str:
        if request.user and request.user.is_authenticated:
            return f"{self.key_prefix}:user:{request.user.id}"
        
        ident = self.get_ident(request)
        return f"{self.key_prefix}:ip:{ident}"


# =============================================================================
# Throttle Response Mixin - Para respuestas personalizadas con Retry-After
# =============================================================================

class ThrottleResponseMixin:
    """
    Mixin para personalizar respuesta de throttling con Retry-After header.
    
    Usage:
        class MyView(ThrottleResponseMixin, APIView):
            throttle_classes = [LoginRateThrottle]
    """
    
    def throttled(self, request: Request, wait: int) -> Response:
        """Override para agregar Retry-After header."""
        from rest_framework.exceptions import Throttled
        
        retry_after = wait
        raise Throttled(detail={
            'error': {
                'code': 'RATE_LIMIT_EXCEEDED',
                'message': f'Demasiadas solicitudes. Intente de nuevo en {retry_after} segundos.',
                'details': [{'field': 'rate_limit', 'retry_after': retry_after}]
            }
        }, wait=retry_after)


def get_throttle_classes_for_view(view_name: str) -> list:
    """
    Helper para obtener throttle classes apropiadas según el endpoint.
    
    Usage en views:
        throttle_classes = get_throttle_classes_for_view('login')
    """
    throttle_map = {
        'login': [LoginRateThrottle],
        'pre_registro': [PreRegistroThrottle],
        'checkin': [CheckInThrottle],
        'checkout': [CheckInThrottle],
        'file_upload': [FileUploadThrottle],
        'foto': [FileUploadThrottle],
        'anon': [AnonAPIThrottle],
        'auth': [AuthenticatedAPIThrottle],
    }
    return throttle_map.get(view_name, [AuthenticatedAPIThrottle])