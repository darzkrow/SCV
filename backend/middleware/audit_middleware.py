# Middleware para registrar auditoría de operaciones CRUD en Django

from django.utils.deprecation import MiddlewareMixin
from django.conf import settings
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.urls import resolve
from apps.audit.models import Auditoria

class AuditMiddleware(MiddlewareMixin):
    """Middleware que llama a `log_audit` tras operaciones POST, PUT, PATCH y DELETE.
    Se asume que existe una función `log_audit` en `apps.core.audit` que crea la instancia de Auditoria.
    """

    def process_view(self, request, view_func, view_args, view_kwargs):
        # Guardar información necesaria para usar en process_response
        request._audit_info = {
            "method": request.method,
            "path": request.path,
            "resolver_match": resolve(request.path),
        }
        return None

    def process_response(self, request, response):
        info = getattr(request, "_audit_info", None)
        if not info:
            return response
        method = info["method"]
        if method not in ("POST", "PUT", "PATCH", "DELETE"):
            return response
        # Intentar obtener la instancia del modelo afectado
        obj = None
        entidad = None
        entidad_id = None
        try:
            view = info["resolver_match"].func
            # Los viewsets de DRF tienen attribute .queryset o .get_object()
            if hasattr(view, "get_object"):
                obj = view(request, *request.resolver_match.args, **request.resolver_match.kwargs).get_object()
                if obj:
                    entidad = obj._meta.verbose_name or obj._meta.model_name
                    entidad_id = str(obj.pk)
        except Exception:
            pass
        
        # Acción descriptiva
        action_map = {"POST": "create", "PUT": "update", "PATCH": "update", "DELETE": "delete"}
        action = action_map.get(method, method.lower())
        
        # Solo auditar si tenemos entidad y entidad_id
        if entidad and entidad_id:
            try:
                from apps.core.audit import log_audit
                from apps.core.audit import AuditAction, AuditEntity
                user = request.user if request.user.is_authenticated else None
                # Mapear acción a AuditAction
                action_enum = getattr(AuditAction, action.upper(), action)
                # Mapear entidad a AuditEntity si existe
                entidad_enum = getattr(AuditEntity, entidad.upper(), entidad)
                log_audit(request, action_enum, entidad_enum, entidad_id, user=user)
            except Exception as e:
                if settings.DEBUG:
                    print(f"[AuditMiddleware] Error al registrar auditoría: {e}")
        return response