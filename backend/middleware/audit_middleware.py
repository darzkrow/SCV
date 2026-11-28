# Middleware para registrar auditoría de operaciones CRUD en Django

from django.utils.deprecation import MiddlewareMixin
from django.conf import settings
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.urls import resolve
from backend.apps.audit.models import Auditoria

class AuditMiddleware(MiddlewareMixin):
    """Middleware que llama a `log_audit` tras operaciones POST, PUT, PATCH y DELETE.
    Se asume que existe una función `log_audit(request, action, obj)` en
    `backend.apps.audit.utils` que crea la instancia de Auditoria.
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
        try:
            view = info["resolver_match"].func
            # Los viewsets de DRF tienen attribute .queryset o .get_object()
            if hasattr(view, "get_object"):
                obj = view(request, *request.resolver_match.args, **request.resolver_match.kwargs).get_object()
            else:
                obj = None
        except Exception:
            obj = None
        # Acción descriptiva
        action_map = {"POST": "create", "PUT": "update", "PATCH": "update", "DELETE": "delete"}
        action = action_map.get(method, method.lower())
        try:
            from backend.apps.audit.utils import log_audit
            user = request.user if request.user.is_authenticated else None
            log_audit(request, action, obj, user=user)
        except Exception as e:
            if settings.DEBUG:
                print(f"[AuditMiddleware] Error al registrar auditoría: {e}")
        return response