"""
Sistema centralizado de permisos y RBAC para SCGV.
Espejo 1-a-1 de frontend/src/config/permissions.ts.
"""
from typing import Iterable, Sequence
from rest_framework import permissions
from apps.tenants.models import Sede, UsuarioSede

PERMISOS_POR_ROL: dict[str, list[str]] = {
    'super_admin': [
        'visitantes.ver', 'visitantes.preregistrar', 'visitantes.crear', 'visitantes.checkin', 'visitantes.checkout', 'visitantes.foto',
        'carnets.ver', 'carnets.crear', 'carnets.editar', 'carnets.eliminar',
        'parking.ver', 'parking.ocupar', 'parking.liberar',
        'novedades.ver', 'novedades.crear', 'novedades.cerrar', 'novedades.pdf',
        'alertas.ver', 'alertas.resolver',
        'notificaciones.ver', 'notificaciones.enviar',
        'auditoria.ver', 'auditoria.exportar', 'auditoria.integridad',
        'incidentes.ver', 'incidentes.crear', 'incidentes.editar',
        'admin.usuarios.ver', 'admin.usuarios.crear', 'admin.usuarios.editar', 'admin.usuarios.eliminar',
        'admin.roles.ver', 'admin.roles.asignar', 'admin.roles.editar', 'admin.roles.eliminar',
        'admin.config.ver', 'admin.config.crear', 'admin.config.editar', 'admin.config.eliminar',
        'admin.departamentos.ver', 'admin.departamentos.crear', 'admin.departamentos.editar', 'admin.departamentos.eliminar',
        'admin.organizacion.ver', 'admin.organizacion.editar',
        'admin.sedes.ver', 'admin.sedes.crear', 'admin.sedes.editar', 'admin.sedes.eliminar',
        'dashboard.ver', 'reportes.ver',
    ],
    'auditor_global': [
        'visitantes.ver',
        'novedades.ver',
        'alertas.ver',
        'auditoria.ver', 'auditoria.exportar', 'auditoria.integridad', 'incidentes.ver',
        'dashboard.ver', 'reportes.ver',
    ],
    'por_sede': [],
    'admin_sede': [
        'visitantes.ver', 'visitantes.preregistrar', 'visitantes.crear', 'visitantes.checkin', 'visitantes.checkout', 'visitantes.foto',
        'carnets.ver', 'carnets.crear', 'carnets.editar',
        'parking.ver', 'parking.ocupar', 'parking.liberar',
        'novedades.ver', 'novedades.crear', 'novedades.cerrar', 'novedades.pdf',
        'alertas.ver', 'alertas.resolver',
        'notificaciones.ver', 'notificaciones.enviar',
        'auditoria.ver', 'auditoria.exportar', 'incidentes.ver', 'incidentes.crear', 'incidentes.editar',
        'admin.usuarios.ver', 'admin.usuarios.crear', 'admin.usuarios.editar',
        'admin.roles.ver', 'admin.roles.asignar', 'admin.roles.editar',
        'admin.config.ver', 'admin.config.crear', 'admin.config.editar',
        'admin.departamentos.ver', 'admin.departamentos.crear', 'admin.departamentos.editar',
        'dashboard.ver', 'reportes.ver',
    ],
    'recepcion': [
        'visitantes.ver', 'visitantes.preregistrar', 'visitantes.crear', 'visitantes.checkin', 'visitantes.checkout', 'visitantes.foto',
        'carnets.ver',
        'parking.ver', 'parking.ocupar',
        'alertas.ver',
        'notificaciones.ver', 'notificaciones.enviar',
        'dashboard.ver',
    ],
    'recepcion_lectura': [
        'visitantes.ver',
        'carnets.ver',
        'parking.ver',
        'alertas.ver',
        'dashboard.ver',
    ],
    'seguridad': [
        'visitantes.ver', 'visitantes.foto',
        'carnets.ver',
        'parking.ver', 'parking.ocupar', 'parking.liberar',
        'novedades.ver', 'novedades.crear', 'novedades.cerrar',
        'alertas.ver', 'alertas.resolver',
        'notificaciones.ver',
        'incidentes.ver', 'incidentes.crear',
        'dashboard.ver',
    ],
    'auditor_local': [
        'visitantes.ver',
        'novedades.ver',
        'alertas.ver',
        'auditoria.ver', 'auditoria.exportar', 'incidentes.ver',
        'dashboard.ver', 'reportes.ver',
    ],
    'anfitrion': [
        'visitantes.ver', 'visitantes.preregistrar',
        'dashboard.ver',
    ],
}


def normalize_role(rol: str | None) -> str:
    """Normaliza alias heredados de roles (ej. 'auditor' -> 'auditor_local')."""
    if not rol:
        return ''
    if rol == 'auditor':
        return 'auditor_local'
    return rol


def get_sede_id_from_request(request, view=None) -> str | None:
    """Resuelve el sede_id desde kwargs de URL, atributo request.sede_id o cabecera X-Sede-Id."""
    if view is not None and hasattr(view, 'kwargs'):
        kw_sede = view.kwargs.get('sede_id')
        if kw_sede:
            return str(kw_sede)
    req_sede = getattr(request, 'sede_id', None)
    if req_sede:
        return str(req_sede)
    header_sede = request.headers.get('X-Sede-Id') if hasattr(request, 'headers') else None
    if header_sede:
        return str(header_sede)
    return None


def user_has_sede_access(user, sede_id) -> bool:
    """Verifica si el usuario puede operar o consultar la sede indicada."""
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    if not sede_id:
        return False
    if user.rol_global == 'super_admin':
        return True
    if user.rol_global == 'auditor_global':
        qs = Sede.objects.filter(id=sede_id, activa=True)
        if user.organizacion_id:
            qs = qs.filter(organizacion_id=user.organizacion_id)
        return qs.exists()
    if user.sedes_asignadas.filter(sede_id=sede_id, sede__activa=True).exists():
        return True
    sede_obj = Sede.objects.filter(id=sede_id, activa=True).first()
    if not sede_obj:
        return False
    for us in user.sedes_asignadas.select_related('sede').filter(sede__activa=True):
        if us.sede.organizacion_id != sede_obj.organizacion_id:
            continue
        alcance = getattr(us, 'tipo_alcance', 'SEDE') or 'SEDE'
        if alcance in ('GLOBAL', 'AREA_FUNCIONAL'):
            return True
        if alcance == 'ESTADO' and (us.estado_alcance or us.sede.estado) == sede_obj.estado:
            return True
        if alcance == 'SEDE' and str(sede_id) in get_descendant_sede_ids(str(us.sede_id)):
            return True
    return False


def get_role_permissions_from_db(rol: str, organizacion_id=None) -> list[str]:
    """Obtiene los permisos de un rol desde RolPermiso (org -> sistema) con fallback a PERMISOS_POR_ROL."""
    if not rol:
        return []
    from apps.tenants.models import RolPermiso
    if organizacion_id:
        org_rp = RolPermiso.objects.filter(organizacion_id=organizacion_id, rol=rol).first()
        if org_rp and isinstance(org_rp.permisos, list):
            return org_rp.permisos
    sys_rp = RolPermiso.objects.filter(organizacion__isnull=True, rol=rol).first()
    if sys_rp and isinstance(sys_rp.permisos, list):
        return sys_rp.permisos
    return PERMISOS_POR_ROL.get(rol, [])


def get_user_permissions(user, sede_id=None) -> set[str]:
    """
    Obtiene el conjunto de permisos efectivos del usuario (acotado a sede_id si se provee).
    Aplica la fórmula: (Permisos del Rol en BD | permisos_extra) - permisos_denegados.
    """
    if not user or not getattr(user, 'is_authenticated', False):
        return set()
    if user.rol_global == 'super_admin':
        return set(get_role_permissions_from_db('super_admin', getattr(user, 'organizacion_id', None)) or PERMISOS_POR_ROL['super_admin'])

    org_id = getattr(user, 'organizacion_id', None)
    permisos: set[str] = set(get_role_permissions_from_db(user.rol_global, org_id))

    if sede_id:
        us = user.sedes_asignadas.filter(sede_id=sede_id, sede__activa=True).first()
        if not us:
            sede_obj = Sede.objects.filter(id=sede_id, activa=True).first()
            if sede_obj:
                for cand in user.sedes_asignadas.select_related('sede').filter(sede__activa=True):
                    if cand.sede.organizacion_id != sede_obj.organizacion_id:
                        continue
                    alcance = getattr(cand, 'tipo_alcance', 'SEDE') or 'SEDE'
                    if alcance in ('GLOBAL', 'AREA_FUNCIONAL') or (
                        alcance == 'ESTADO' and (cand.estado_alcance or cand.sede.estado) == sede_obj.estado
                    ) or (alcance == 'SEDE' and str(sede_id) in get_descendant_sede_ids(str(cand.sede_id))):
                        us = cand
                        break
        if us:
            rol_perms = set(get_role_permissions_from_db(normalize_role(us.rol), org_id))
            extra = set(us.permisos_extra or [])
            denegados = set(us.permisos_denegados or [])
            permisos.update((rol_perms | extra) - denegados)
    else:
        for us in user.sedes_asignadas.filter(sede__activa=True):
            rol_perms = set(get_role_permissions_from_db(normalize_role(us.rol), org_id))
            extra = set(us.permisos_extra or [])
            denegados = set(us.permisos_denegados or [])
            permisos.update((rol_perms | extra) - denegados)

    return permisos


def user_has_permission(user, required_perms: str | Sequence[str], sede_id=None) -> bool:
    """Retorna True si el usuario tiene al menos uno de los permisos requeridos."""
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    if user.rol_global == 'super_admin':
        return True
    if isinstance(required_perms, str):
        perms_list: Iterable[str] = [required_perms]
    else:
        perms_list = required_perms
    user_perms = get_user_permissions(user, sede_id=sede_id)
    return any(p in user_perms for p in perms_list)


def user_is_admin_sede(user, sede_id=None) -> bool:
    """Retorna True si el usuario es super_admin o admin_sede (en la sede indicada si se especifica)."""
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    if user.rol_global == 'super_admin':
        return True
    qs = user.sedes_asignadas.filter(sede__activa=True, rol='admin_sede')
    if sede_id:
        qs = qs.filter(sede_id=sede_id)
    return qs.exists()


class HasSedeAccess(permissions.BasePermission):
    """Valida acceso del usuario a la sede solicitada y consistencia entre URL y X-Sede-Id."""
    message = "No tiene permisos para operar en la sede solicitada."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        kw_sede = view.kwargs.get('sede_id') if hasattr(view, 'kwargs') else None
        header_sede = request.headers.get('X-Sede-Id') if hasattr(request, 'headers') else None

        if kw_sede and header_sede and str(kw_sede).lower() != str(header_sede).lower():
            if request.user.rol_global != 'super_admin':
                self.message = "La sede de la ruta no coincide con la cabecera X-Sede-Id."
                return False

        sede_id = get_sede_id_from_request(request, view)
        if not sede_id:
            return request.user.rol_global in ('super_admin', 'auditor_global')

        return user_has_sede_access(request.user, sede_id)


class HasSedePermission(permissions.BasePermission):
    """
    Valida acceso a la sede y permisos granulares declarados en la vista:
    - require_super_admin = True
    - permission_map = {'get': [...], 'list': [...], ...}
    - required_permissions = [...]
    """
    message = "No tiene permisos suficientes para realizar esta acción."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        kw_sede = view.kwargs.get('sede_id') if hasattr(view, 'kwargs') else None
        header_sede = request.headers.get('X-Sede-Id') if hasattr(request, 'headers') else None

        if kw_sede and header_sede and str(kw_sede).lower() != str(header_sede).lower():
            if request.user.rol_global != 'super_admin':
                self.message = "La sede de la ruta no coincide con la cabecera X-Sede-Id."
                return False

        sede_id = get_sede_id_from_request(request, view)
        if kw_sede or sede_id:
            target_sede = str(kw_sede) if kw_sede else sede_id
            if not user_has_sede_access(request.user, target_sede):
                self.message = "No tiene permisos para operar en la sede solicitada."
                return False
        else:
            target_sede = None

        if getattr(view, 'require_super_admin', False):
            if request.user.rol_global != 'super_admin':
                self.message = "Esta acción requiere privilegios de super_admin."
                return False
            return True

        if request.user.rol_global == 'super_admin':
            return True

        perm_map = getattr(view, 'permission_map', None)
        required = None
        if isinstance(perm_map, dict):
            action = getattr(view, 'action', None)
            method = (request.method or '').lower()
            required = perm_map.get(action) if action and action in perm_map else perm_map.get(method)

        if required is None:
            required = getattr(view, 'required_permissions', None)

        if not required:
            return True

        return user_has_permission(request.user, required, sede_id=target_sede)


def require_permissions(*perms: str):
    """Factory de clase de permiso DRF para APIViews simples."""
    class _RequirePermissions(HasSedePermission):
        def has_permission(self, request, view):
            if not super().has_permission(request, view):
                return False
            sede_id = get_sede_id_from_request(request, view)
            return user_has_permission(request.user, list(perms), sede_id=sede_id)

    return _RequirePermissions


def get_descendant_sede_ids(sede_id: str) -> list[str]:
    """
    Retorna la lista de sede_id incluyendo la sede raíz y todas sus sub-sedes hijas
    (por sede_principal_id), cacheada en Redis por 1 hora.
    """
    from django.core.cache import cache
    from apps.tenants.models import Sede

    cache_key = f"territorio:sede_tree:{sede_id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    result: list[str] = []
    queue = [str(sede_id)]
    seen: set[str] = set()
    while queue:
        curr = queue.pop(0)
        if curr in seen:
            continue
        seen.add(curr)
        result.append(curr)
        children = list(
            Sede.objects.filter(sede_principal_id=curr, activa=True).values_list('id', flat=True)
        )
        for ch in children:
            ch_s = str(ch)
            if ch_s not in seen:
                queue.append(ch_s)

    cache.set(cache_key, result, timeout=3600)
    return result


def resolve_user_scope(user, sede_id: str | None = None) -> dict:
    """
    Resuelve el alcance efectivo (GLOBAL, ESTADO, SEDE, AREA_FUNCIONAL, OFICINA_LOCAL)
    para el usuario y sede/contexto activo.
    """
    if not user or not getattr(user, 'is_authenticated', False):
        return {'tipo_alcance': 'NONE'}
    if user.rol_global in ('super_admin', 'auditor_global'):
        return {'tipo_alcance': 'GLOBAL'}

    qs = user.sedes_asignadas.select_related('sede', 'area', 'sede_unidad').filter(sede__activa=True)
    asig = qs.filter(sede_id=sede_id).first() if sede_id else qs.first()
    if not asig:
        return {'tipo_alcance': 'NONE'}

    alcance = getattr(asig, 'tipo_alcance', 'SEDE') or 'SEDE'
    if alcance == 'GLOBAL':
        return {'tipo_alcance': 'GLOBAL'}
    if alcance == 'ESTADO':
        return {
            'tipo_alcance': 'ESTADO',
            'estado': asig.estado_alcance or asig.sede.estado,
        }
    if alcance == 'AREA_FUNCIONAL' and asig.area_id:
        return {
            'tipo_alcance': 'AREA_FUNCIONAL',
            'area_id': str(asig.area_id),
        }
    if alcance == 'OFICINA_LOCAL' and asig.sede_unidad_id:
        return {
            'tipo_alcance': 'OFICINA_LOCAL',
            'sede_unidad_id': str(asig.sede_unidad_id),
        }
    return {
        'tipo_alcance': 'SEDE',
        'sede_ids': get_descendant_sede_ids(str(asig.sede_id)),
    }


def apply_scope_filter(qs, user, sede_id: str | None = None, sede_field: str = 'sede_id', unidad_field: str = 'sede_unidad_id'):
    """Inyecta el filtro de alcance territorial/funcional sobre un QuerySet."""
    scope = resolve_user_scope(user, sede_id=sede_id)
    tipo = scope['tipo_alcance']
    if tipo == 'GLOBAL':
        return qs
    if tipo == 'NONE':
        return qs.none()
    if tipo == 'ESTADO':
        sede_rel = sede_field[:-3] if sede_field.endswith('_id') else sede_field
        return qs.filter(**{f"{sede_rel}__estado": scope['estado']})
    if tipo == 'SEDE':
        return qs.filter(**{f"{sede_field}__in": scope['sede_ids']})
    if tipo == 'AREA_FUNCIONAL':
        unidad_rel = unidad_field[:-3] if unidad_field.endswith('_id') else unidad_field
        return qs.filter(**{f"{unidad_rel}__area_id": scope['area_id']})
    if tipo == 'OFICINA_LOCAL':
        return qs.filter(**{unidad_field: scope['sede_unidad_id']})
    return qs.none()
