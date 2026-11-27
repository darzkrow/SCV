# 🛡️ Permisos RBAC Granulares para Libro de Novedades
## backend/apps/novedades/permissions.py

from rest_framework import permissions
from rest_framework.exceptions import PermissionDenied


class HasNovedadesRole(permissions.BasePermission):
    """
    Permiso base que verifica roles autorizados para el módulo de novedades.
    Roles válidos: seguridad, admin_sede, super_admin, auditor
    """
    
    ROLES_PERMITIDOS = ['seguridad', 'admin_sede', 'super_admin', 'auditor']
    ROLES_ESCRITURA = ['seguridad', 'admin_sede']
    ROLES_CIERRE_TURNO = ['admin_sede', 'super_admin']
    ROLES_SOLO_LECTURA = ['auditor', 'super_admin']  # super_admin solo lectura cross-sede
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        # Verificar rol global o por sede
        user_roles = self._get_user_roles(request.user)
        
        # Verificar si tiene algún rol permitido
        if not any(role in self.ROLES_PERMITIDOS for role in user_roles):
            return False
        
        return True
    
    def has_object_permission(self, request, view, obj):
        """Verificar permisos a nivel de objeto (turno/entrada)"""
        user_roles = self._get_user_roles(request.user)
        
        # super_admin cross-sede: solo lectura
        if 'super_admin' in user_roles and request.method in ('GET', 'HEAD', 'OPTIONS'):
            return True
        
        # Para escritura, verificar rol y sede
        if request.method not in ('GET', 'HEAD', 'OPTIONS'):
            if not any(role in self.ROLES_ESCRITURA for role in user_roles):
                return False
            
            # Verificar que el objeto pertenece a la sede del usuario
            if not self._user_has_sede_access(request.user, obj):
                return False
        
        return True
    
    def _get_user_roles(self, user):
        """Obtiene roles del usuario (global + por sede activa)"""
        roles = []
        
        # Rol global
        if user.rol_global:
            roles.append(user.rol_global)
        
        # Rol por sede activa (desde request.sede_id o header X-Sede-Id)
        if hasattr(user, 'sedes_asignadas'):
            sede_id = getattr(request, 'sede_id', None) or request.headers.get('X-Sede-Id')
            if sede_id:
                try:
                    usuario_sede = user.sedes_asignadas.get(sede_id=sede_id)
                    roles.append(usuario_sede.rol)
                except:
                    pass
        
        return roles
    
    def _user_has_sede_access(self, user, obj):
        """Verifica si el usuario tiene acceso a la sede del objeto"""
        # Determinar sede del objeto
        if hasattr(obj, 'turno'):
            obj_sede_id = obj.turno.sede_id
        elif hasattr(obj, 'sede'):
            obj_sede_id = obj.sede_id
        elif hasattr(obj, 'sede_id'):
            obj_sede_id = obj.sede_id
        else:
            return False
        
        # Verificar asignación de usuario a sede
        return user.sedes_asignadas.filter(sede_id=obj_sede_id).exists()


class CanCreateNovedad(permissions.BasePermission):
    """Solo seguridad y admin_sede pueden CREAR entradas de novedad"""
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        user_roles = self._get_user_roles(request.user)
        return any(role in ['seguridad', 'admin_sede'] for role in user_roles)
    
    def _get_user_roles(self, user):
        roles = []
        if user.rol_global:
            roles.append(user.rol_global)
        return roles


class CanCloseTurno(permissions.BasePermission):
    """Solo admin_sede y super_admin pueden CERRAR turnos"""
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        user_roles = self._get_user_roles(request.user)
        return any(role in ['admin_sede', 'super_admin'] for role in user_roles)
    
    def has_object_permission(self, request, view, obj):
        """Verificar que el supervisor puede cerrar ESTE turno"""
        if request.user.rol_global == 'super_admin':
            return True
        
        # admin_sede solo puede cerrar turnos de su sede
        return obj.sede_id in request.user.sedes_asignadas.values_list('sede_id', flat=True)
    
    def _get_user_roles(self, user):
        roles = []
        if user.rol_global:
            roles.append(user.rol_global)
        return roles


class CanGeneratePDF(permissions.BasePermission):
    """admin_sede y super_admin pueden generar PDF"""
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        user_roles = self._get_user_roles(request.user)
        return any(role in ['admin_sede', 'super_admin'] for role in user_roles)
    
    def _get_user_roles(self, user):
        roles = []
        if user.rol_global:
            roles.append(user.rol_global)
        return roles


class IsPublicQRValidation(permissions.BasePermission):
    """
    Endpoint /validate/ es PÚBLICO - sin autenticación requerida.
    Permite validación offline del QR por cualquier persona.
    """
    
    def has_permission(self, request, view):
        return True  # Siempre permitir
    
    def has_object_permission(self, request, view, obj):
        return True


class CanViewEstadisticas(permissions.BasePermission):
    """admin_sede y super_admin pueden ver estadísticas"""
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        user_roles = self._get_user_roles(request.user)
        return any(role in ['admin_sede', 'super_admin'] for role in user_roles)
    
    def _get_user_roles(self, user):
        roles = []
        if user.rol_global:
            roles.append(user.rol_global)
        return roles


# === Mixin para ViewSets con permisos por acción ===

class NovedadesPermissionMixin:
    """
    Mixin para aplicar permisos granulares por acción en ViewSets.
    """
    
    permission_classes_by_action = {
        'list': [HasNovedadesRole],
        'retrieve': [HasNovedadesRole],
        'create': [CanCreateNovedad],
        'update': [CanCreateNovedad],  # Solo para Fe de Erratas (nueva entrada)
        'partial_update': [CanCreateNovedad],
        'destroy': [],  # Nunca permitido - solo purga automática
        'cerrar_turno': [CanCloseTurno],
        'generate_pdf': [CanGeneratePDF],
        'validate_qr': [IsPublicQRValidation],
        'estadisticas': [CanViewEstadisticas],
        'subir_adjunto': [CanCreateNovedad],  # Solo quienes pueden crear novedad
    }
    
    def get_permissions(self):
        """Retorna permisos según la acción"""
        action = getattr(self, 'action', None)
        permission_classes = self.permission_classes_by_action.get(
            action, 
            [HasNovedadesRole]  # Default
        )
        return [permission() for permission in permission_classes]