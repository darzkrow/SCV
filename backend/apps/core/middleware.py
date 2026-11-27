import logging
import uuid
from django.db import connection
from django.http import JsonResponse
from .managers import current_sede_var

logger = logging.getLogger('scgv.security')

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
            '/admin/',
            '/static/',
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
                        logger.warning(f"Acceso denegado: Usuario {request.user.username} intentó operar sede ajena {sede_header}")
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
