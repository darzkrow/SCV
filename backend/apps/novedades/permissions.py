"""
Permisos RBAC granulares para el Libro de Novedades.
6 clases especializadas + Mixin por acción en ViewSets.
"""
from rest_framework import permissions
from apps.tenants.models import UsuarioSede


class HasNovedadesRole(permissions.BasePermission):
    """
    Permiso base: usuario debe tener rol en la sede que permita operar novedades.
    Roles válidos lectura: seguridad, admin_sede, super_admin, auditor_local, auditor_global, recepcion, recepcion_lectura
    o cualquier rol con permiso 'novedades.ver'.
    """
    ROLES_LECTURA = [
        'seguridad', 'admin_sede', 'super_admin', 'auditor_local', 'auditor_global',
        'recepcion', 'recepcion_lectura',
    ]
    ROLES_ESCRITURA = ['seguridad', 'admin_sede', 'super_admin']

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        # Super admin global siempre tiene acceso
        if request.user.rol_global in ['super_admin', 'auditor_global']:
            return True

        # Verificar rol en la sede
        sede_id = view.kwargs.get('sede_id')
        if not sede_id:
            return False

        from apps.core.permissions import get_user_permissions, normalize_role
        try:
            usuario_sede = UsuarioSede.objects.get(usuario=request.user, sede_id=sede_id)
        except UsuarioSede.DoesNotExist:
            return False

        rol_norm = normalize_role(usuario_sede.rol)
        perms = get_user_permissions(request.user, sede_id)

        # Para métodos seguros (GET, HEAD, OPTIONS)
        if request.method in permissions.SAFE_METHODS:
            return rol_norm in self.ROLES_LECTURA or 'novedades.ver' in perms

        # Para escritura
        return rol_norm in self.ROLES_ESCRITURA or 'novedades.crear' in perms


class HasCronogramaRole(permissions.BasePermission):
    """Permiso específico para Cronograma de Guardia (seguridad, admin_sede, auditores)."""
    ROLES_LECTURA = ['seguridad', 'admin_sede', 'super_admin', 'auditor_local', 'auditor_global']
    ROLES_ESCRITURA = ['seguridad', 'admin_sede', 'super_admin']

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.rol_global in ['super_admin', 'auditor_global']:
            return True
        sede_id = view.kwargs.get('sede_id')
        if not sede_id:
            return False
        try:
            usuario_sede = UsuarioSede.objects.get(usuario=request.user, sede_id=sede_id)
        except UsuarioSede.DoesNotExist:
            return False
        if request.method in permissions.SAFE_METHODS:
            return usuario_sede.rol in self.ROLES_LECTURA
        return usuario_sede.rol in self.ROLES_ESCRITURA


class CanCreateNovedad(permissions.BasePermission):
    """
    Permiso para crear nuevas entradas de novedad.
    Roles: seguridad, admin_sede
    """
    message = "Solo el personal de seguridad y administradores de sede pueden crear novedades."
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        if request.user.rol_global == 'super_admin':
            return True
        
        sede_id = view.kwargs.get('sede_id')
        if not sede_id:
            return False
        
        try:
            usuario_sede = UsuarioSede.objects.get(usuario=request.user, sede_id=sede_id)
            return usuario_sede.rol in ['seguridad', 'admin_sede']
        except UsuarioSede.DoesNotExist:
            return False


class CanCloseTurno(permissions.BasePermission):
    """
    Permiso para cerrar/firmar un turno.
    Roles: admin_sede, super_admin
    """
    message = "Solo administradores de sede pueden cerrar turnos."
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        if request.user.rol_global == 'super_admin':
            return True
        
        sede_id = view.kwargs.get('sede_id')
        if not sede_id:
            return False
        
        try:
            usuario_sede = UsuarioSede.objects.get(usuario=request.user, sede_id=sede_id)
            return usuario_sede.rol in ['admin_sede']
        except UsuarioSede.DoesNotExist:
            return False
    
    def has_object_permission(self, request, view, obj):
        # Solo si el turno no está cerrado ya
        if obj.is_closed:
            self.message = "El turno ya está cerrado y no puede modificarse."
            return False
        return True


class CanGeneratePDF(permissions.BasePermission):
    """
    Permiso para generar PDF del libro de novedades.
    Roles: admin_sede, super_admin
    """
    message = "Solo administradores de sede pueden generar PDFs oficiales."
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        if request.user.rol_global == 'super_admin':
            return True
        
        sede_id = view.kwargs.get('sede_id')
        if not sede_id:
            return False
        
        try:
            usuario_sede = UsuarioSede.objects.get(usuario=request.user, sede_id=sede_id)
            return usuario_sede.rol in ['admin_sede']
        except UsuarioSede.DoesNotExist:
            return False
    
    def has_object_permission(self, request, view, obj):
        # Solo turnos cerrados pueden generar PDF
        if not obj.is_closed:
            self.message = "Solo turnos cerrados pueden generar PDF."
            return False
        return True


class CanViewEstadisticas(permissions.BasePermission):
    """
    Permiso para ver estadísticas del libro de novedades.
    Roles: admin_sede, super_admin, auditor_local, auditor_global
    """
    message = "No tiene permisos para ver estadísticas."
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        if request.user.rol_global in ['super_admin', 'auditor_global']:
            return True
        
        sede_id = view.kwargs.get('sede_id')
        if not sede_id:
            return False
        
        try:
            usuario_sede = UsuarioSede.objects.get(usuario=request.user, sede_id=sede_id)
            return usuario_sede.rol in ['admin_sede', 'auditor_local']
        except UsuarioSede.DoesNotExist:
            return False


class IsPublicQRValidation(permissions.BasePermission):
    """
    Permiso para validación pública de QR (sin autenticación).
    Endpoint: GET /api/novedades/validate/{folio}/
    """
    def has_permission(self, request, view):
        # Siempre permitido - endpoint público
        return True


class NovedadesPermissionMixin:
    """
    Mixin para aplicar permisos por acción en ViewSets.
    Mapea acciones a clases de permiso específicas.
    """
    permission_classes_by_action = {
        'create': [CanCreateNovedad],
        'cerrar': [CanCloseTurno],
        'close_turno': [CanCloseTurno],
        'pdf': [CanGeneratePDF],
        'generate_pdf': [CanGeneratePDF],
        'stats': [CanViewEstadisticas],
        'validate_qr': [IsPublicQRValidation],
        'activo': [HasNovedadesRole],
        'list': [HasNovedadesRole],
        'retrieve': [HasNovedadesRole],
        'partial_update': [CanCreateNovedad],  # Fe de erratas
    }
    
    def get_permissions(self):
        action = getattr(self, 'action', None)
        permission_classes = self.permission_classes_by_action.get(
            action, [HasNovedadesRole]
        )
        return [permission() for permission in permission_classes]