"""
Middleware for SCGV including Request ID tracking, Sede enforcement, and Security Headers.
"""
import logging
import re
import time
import uuid
from contextvars import ContextVar
from django.db import connection
from django.http import JsonResponse
from django.conf import settings
from .managers import current_sede_var

# Context variable for request ID tracking
request_id_var: ContextVar[str | None] = ContextVar('request_id', default=None)

logger = logging.getLogger('scgv.security')
access_logger = logging.getLogger('scgv.access')


class RequestIdMiddleware:
    """
    Middleware to extract or generate Request-ID for request correlation.
    
    - Extracts X-Request-Id header if present
    - Generates UUID v4 if not provided
    - Adds request_id to request.request_id
    - Adds X-Request-Id to response headers
    - Sets context variable for logging
    """
    
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Extract or generate request ID
        request_id = request.headers.get('X-Request-Id')
        if not request_id:
            request_id = str(uuid.uuid4())
        
        # Store on request object
        request.request_id = request_id
        
        # Set context variable for logging
        request_id_var.set(request_id)
        
        # Record start time for duration tracking
        request._start_time = time.perf_counter()
        
        # Process request
        response = self.get_response(request)
        
        # Add request ID to response headers
        response['X-Request-Id'] = request_id
        
        # Calculate and log duration
        duration_ms = (time.perf_counter() - request._start_time) * 1000
        
        # Log access info
        access_logger.info(
            f"{request.method} {request.path} - {response.status_code} - {duration_ms:.2f}ms",
            extra={
                'request_id': request_id,
                'method': request.method,
                'path': request.path,
                'status_code': response.status_code,
                'duration_ms': round(duration_ms, 2),
                'user_id': str(request.user.id) if request.user.is_authenticated else None,
                'sede_id': getattr(request, 'sede_id', None),
            }
        )
        
        # Clean up context variable
        request_id_var.set(None)
        
        return response


class SedeEnforcementMiddleware:
    """
    Middleware de aislamiento multi-tenant y defensa en profundidad:
    1. Extrae la sede activa de la cabecera X-Sede-Id o de los parámetros de ruta.
    2. Autentica JWT temprano si request.user aún es anónimo para validar acceso a sede.
    3. Valida la autorización del usuario para operar en esa sede.
    4. Fija la variable de contexto current_sede_var para el ORM de Django.
    5. Ejecuta select set_config('app.current_sede_id', '<uuid>', true) en PostgreSQL para activar RLS.
    """

    EXEMPT_PATHS = (
        '/api/auth/',
        '/api/health/',
        '/api/schema/',
        '/api/docs/',
        '/api/internal/',
        '/api/branding/',
        '/api/org/branding/',
        '/api/usuarios/',
        '/api/organizacion/',
        '/api/novedades/validate/',
        '/admin/',
        '/static/',
        '/metrics/',  # Prometheus metrics endpoint
    )

    URL_SEDE_RE = re.compile(r'^/api/sedes/([0-9a-fA-F-]{36})/')

    def __init__(self, get_response):
        self.get_response = get_response

    def _is_exempt(self, path: str) -> bool:
        return any(path.startswith(exempt) for exempt in self.EXEMPT_PATHS)

    def _resolve_user(self, request):
        if getattr(request, 'user', None) and request.user.is_authenticated:
            return request.user
        auth_header = request.headers.get('Authorization', '')
        if auth_header.startswith('Bearer '):
            try:
                from rest_framework_simplejwt.authentication import JWTAuthentication
                auth_result = JWTAuthentication().authenticate(request)
                if auth_result is not None:
                    user, _ = auth_result
                    request.user = user
                    return user
            except Exception:
                # Dejar que DRF retorne 401 limpiamente si el token es inválido/expirado
                return None
        return None

    def _error_response(self, code: str, message: str, status_code: int) -> JsonResponse:
        return JsonResponse({
            "error": {
                "code": code,
                "message": message,
                "details": []
            }
        }, status=status_code)

    def __call__(self, request):
        # Rutas exentas de selección de sede obligatoria
        if self._is_exempt(request.path):
            return self.get_response(request)

        sede_header_raw = request.headers.get('X-Sede-Id')
        sede_header = sede_header_raw.strip() if isinstance(sede_header_raw, str) else sede_header_raw
        url_match = self.URL_SEDE_RE.match(request.path)
        url_sede_id = url_match.group(1) if url_match else None

        user = self._resolve_user(request)

        if user and user.is_authenticated:
            sede_uuid = None
            if sede_header:
                try:
                    sede_uuid = uuid.UUID(sede_header)
                except (ValueError, TypeError):
                    return self._error_response(
                        "INVALID_SEDE_HEADER",
                        "La cabecera X-Sede-Id no contiene un UUID válido.",
                        400,
                    )

            if url_sede_id and sede_uuid and str(url_sede_id).lower() != str(sede_uuid).lower():
                if user.rol_global != 'super_admin':
                    return self._error_response(
                        "FORBIDDEN_SEDE",
                        "La sede de la URL no coincide con la cabecera X-Sede-Id.",
                        403,
                    )

            if user.rol_global == 'super_admin':
                target_sede = str(sede_uuid) if sede_uuid else url_sede_id
                if target_sede:
                    self._activate_sede(request, target_sede)
            elif user.rol_global == 'auditor_global':
                target_sede = str(sede_uuid) if sede_uuid else url_sede_id
                if target_sede:
                    from apps.tenants.models import Sede
                    qs = Sede.objects.filter(id=target_sede, activa=True)
                    if user.organizacion_id:
                        qs = qs.filter(organizacion_id=user.organizacion_id)
                    if not qs.exists():
                        return self._error_response(
                            "FORBIDDEN_SEDE",
                            "No tiene permisos para operar en la sede solicitada.",
                            403,
                        )
                    self._activate_sede(request, target_sede)
            else:
                if sede_uuid:
                    has_access = user.sedes_asignadas.filter(sede_id=sede_uuid, sede__activa=True).exists()
                    if not has_access:
                        logger.warning(
                            f"Acceso denegado: Usuario {user.username} intentó operar sede ajena {sede_header}",
                            extra={
                                'request_id': getattr(request, 'request_id', '-'),
                                'user_id': str(user.id),
                                'attempted_sede': sede_header,
                            }
                        )
                        return self._error_response(
                            "FORBIDDEN_SEDE",
                            "No tiene permisos para operar en la sede solicitada.",
                            403,
                        )
                    self._activate_sede(request, str(sede_uuid))
                else:
                    sedes_usuario = list(
                        user.sedes_asignadas.filter(sede__activa=True).values_list('sede_id', flat=True)
                    )
                    if len(sedes_usuario) == 1:
                        only_sede = str(sedes_usuario[0])
                        if url_sede_id and only_sede.lower() != str(url_sede_id).lower():
                            return self._error_response(
                                "FORBIDDEN_SEDE",
                                "No tiene permisos para operar en la sede solicitada.",
                                403,
                            )
                        self._activate_sede(request, only_sede)
                    else:
                        return self._error_response(
                            "SEDE_REQUIRED",
                            "Debe especificar la sede activa mediante la cabecera X-Sede-Id.",
                            400,
                        )

        try:
            response = self.get_response(request)
        finally:
            # Limpiar variable de contexto y sesión PostgreSQL al finalizar el ciclo de request
            current_sede_var.set(None)
            if connection.vendor == 'postgresql' and getattr(request, 'sede_id', None):
                try:
                    with connection.cursor() as cursor:
                        cursor.execute("SELECT set_config('app.current_sede_id', '', false);")
                except Exception:
                    pass
        return response

    def _activate_sede(self, request, sede_id_str):
        sede_id_str = str(sede_id_str)
        request.sede_id = sede_id_str
        current_sede_var.set(sede_id_str)

        # Inyección a nivel de sesión en PostgreSQL (persiste fuera de transacciones/autocommit)
        # y se limpia en el bloque finally de __call__.
        if connection.vendor == 'postgresql':
            with connection.cursor() as cursor:
                cursor.execute("SELECT set_config('app.current_sede_id', %s, false);", [sede_id_str])


class SecurityHeadersMiddleware:
    """
    Middleware para agregar cabeceras de seguridad adicionales en todas las respuestas.
    
    Complementa las cabeceras configuradas en nginx, asegurando que también se apliquen
    a las respuestas de la API Django directamente (útil en desarrollo y defensa en profundidad).
    
    Cabeceras agregadas:
    - X-Permitted-Cross-Domain-Policies: none
    - Cross-Origin-Embedder-Policy: require-corp
    - Cross-Origin-Opener-Policy: same-origin
    - Cross-Origin-Resource-Policy: same-origin
    - Permissions-Policy: camera=(self), microphone=(), geolocation=(), payment=(), usb=()
    - Content-Security-Policy: Política restrictiva para API
    """
    
    def __init__(self, get_response):
        self.get_response = get_response
        # Solo aplicar en producción o cuando se configure explícitamente
        self.enabled = getattr(settings, 'SECURITY_HEADERS_ENABLED', not settings.DEBUG)
    
    def __call__(self, request):
        response = self.get_response(request)
        
        if self.enabled:
            self._add_security_headers(response, request)
        
        return response
    
    def _add_security_headers(self, response, request):
        """Agrega cabeceras de seguridad a la respuesta."""
        # Cabeceras de política cross-origin
        response['X-Permitted-Cross-Domain-Policies'] = 'none'
        response['Cross-Origin-Embedder-Policy'] = 'require-corp'
        response['Cross-Origin-Opener-Policy'] = 'same-origin'
        response['Cross-Origin-Resource-Policy'] = 'same-origin'
        
        # Permissions-Policy (Feature Policy) - camera=(self) requerida por Recepción y Garita
        response['Permissions-Policy'] = (
            "camera=(self), microphone=(), geolocation=(), "
            "payment=(), usb=(), accelerometer=(), "
            "gyroscope=(), magnetometer=()"
        )
        
        # Content-Security-Policy para API (más estricta que la del frontend)
        # Las APIs no necesitan scripts, styles, fonts, etc.
        csp = (
            "default-src 'none'; "
            "frame-ancestors 'none'; "
            "base-uri 'none'; "
            "form-action 'none'; "
            "object-src 'none';"
        )
        
        # Para endpoints que sirven HTML (admin, docs), permitir más
        if request.path.startswith('/admin/') or request.path.startswith('/api/docs/') or request.path.startswith('/api/schema/'):
            csp = (
                "default-src 'self'; "
                "script-src 'self'; "
                "style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data: blob:; "
                "connect-src 'self'; "
                "font-src 'self'; "
                "frame-ancestors 'none'; "
                "base-uri 'self'; "
                "form-action 'self'; "
                "object-src 'none';"
            )
        
        response['Content-Security-Policy'] = csp
        
        # Asegurar cabeceras básicas (defensa en profundidad)
        response['X-Content-Type-Options'] = 'nosniff'
        response['X-Frame-Options'] = 'DENY'
        response['X-XSS-Protection'] = '1; mode=block'
        response['Referrer-Policy'] = 'strict-origin-when-cross-origin'