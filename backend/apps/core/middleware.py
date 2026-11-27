"""
Middleware for SCGV including Request ID tracking, Sede enforcement, and Security Headers.
"""
import logging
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
    2. Valida la autorización del usuario para operar en esa sede.
    3. Fija la variable de contexto current_sede_var para el ORM de Django.
    4. Ejecuta SET LOCAL app.current_sede_id = '<uuid>' en PostgreSQL para activar RLS.
    """
    
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Rutas exentas de selección de sede obligatoria
        exempt_paths = (
            '/api/auth/',
            '/api/health/',
            '/api/schema/',
            '/api/docs/',
            '/api/internal/',
            '/admin/',
            '/static/',
            '/metrics/',  # Prometheus metrics endpoint
        )
        if any(request.path.startswith(path) for path in exempt_paths):
            return self.get_response(request)

        sede_header = request.headers.get('X-Sede-Id')
        
        # Validar si el usuario está autenticado
        if request.user.is_authenticated:
            # Si el usuario es super_admin, se permite cualquier sede válida
            if request.user.rol_global == 'super_admin' and sede_header:
                self._activate_sede(request, sede_header)
            elif sede_header:
                try:
                    sede_uuid = uuid.UUID(sede_header)
                    # Verificar si el usuario está asignado a la sede
                    has_access = request.user.sedes_asignadas.filter(sede_id=sede_uuid).exists()
                    if not has_access:
                        logger.warning(
                            f"Acceso denegado: Usuario {request.user.username} intentó operar sede ajena {sede_header}",
                            extra={
                                'request_id': getattr(request, 'request_id', '-'),
                                'user_id': str(request.user.id),
                                'attempted_sede': sede_header,
                            }
                        )
                        return JsonResponse({
                            "error": {
                                "code": "FORBIDDEN_SEDE",
                                "message": "No tiene permisos para operar en la sede solicitada.",
                                "details": []
                            }
                        }, status=403)
                    self._activate_sede(request, str(sede_uuid))
                except (ValueError, TypeError):
                    return JsonResponse({
                        "error": {
                            "code": "INVALID_SEDE_HEADER",
                            "message": "La cabecera X-Sede-Id no contiene un UUID válido.",
                            "details": []
                        }
                    }, status=400)
            else:
                # Si el usuario solo tiene una sede asignada, asignar por defecto
                sedes_usuario = list(request.user.sedes_asignadas.values_list('sede_id', flat=True))
                if len(sedes_usuario) == 1:
                    self._activate_sede(request, str(sedes_usuario[0]))
                else:
                    return JsonResponse({
                        "error": {
                            "code": "SEDE_REQUIRED",
                            "message": "Debe especificar la sede activa mediante la cabecera X-Sede-Id.",
                            "details": []
                        }
                    }, status=400)

        response = self.get_response(request)
        # Limpiar variable de contexto al finalizar el ciclo de request
        current_sede_var.set(None)
        return response

    def _activate_sede(self, request, sede_id_str):
        request.sede_id = sede_id_str
        current_sede_var.set(sede_id_str)
        
        # Inyección transaccional en PostgreSQL para activar Row-Level Security
        if connection.vendor == 'postgresql':
            with connection.cursor() as cursor:
                cursor.execute("SET LOCAL app.current_sede_id = %s;", [sede_id_str])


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
    - Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=(), usb=()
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
        
        # Permissions-Policy (Feature Policy)
        response['Permissions-Policy'] = (
            "camera=(), microphone=(), geolocation=(), "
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