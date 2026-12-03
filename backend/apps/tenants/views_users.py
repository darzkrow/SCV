"""
Vistas para gestión de Usuarios, Roles, Configuración y Departamentos.
"""
import logging
from django.db import transaction
from django.db import models
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.viewsets import ViewSet
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated

from .models import Organizacion, Sede, Departamento, Usuario, UsuarioSede, ConfiguracionSede, RolPermiso
from .serializers import (
    UsuarioSerializer, UsuarioCreateSerializer, UsuarioUpdateSerializer, UsuarioListSerializer,
    UsuarioSedeSerializer, UsuarioSedeCreateSerializer,
    ConfiguracionSedeSerializer, ConfiguracionSedeCreateSerializer,
    OrganizacionSerializer, OrganizacionCreateSerializer,
    DepartamentoSerializer, DepartamentoCreateSerializer,
    RolPermisoSerializer,
)
from apps.core.audit import log_audit, AuditAction, AuditEntity
from apps.core.permissions import HasSedePermission, user_is_admin_sede

logger = logging.getLogger('scgv.tenants')


# ==============================================================================
# USUARIO VIEWS
# ==============================================================================

class UsuarioViewSet(ViewSet):
    """
    ViewSet para gestión de Usuarios (CRUD completo).
    
    Endpoints:
    - GET    /api/usuarios/                    -> list (super_admin, admin_sede)
    - POST   /api/usuarios/                    -> create (super_admin)
    - GET    /api/usuarios/{id}/               -> retrieve
    - PATCH  /api/usuarios/{id}/               -> partial_update (super_admin, admin_sede own)
    - DELETE /api/usuarios/{id}/               -> destroy (super_admin)
    """
    
    def _get_admin_sede_ids(self, request):
        if not request.user or not request.user.is_authenticated:
            return []
        return list(
            request.user.sedes_asignadas.filter(sede__activa=True, rol='admin_sede').values_list('sede_id', flat=True)
        )

    def get_queryset(self, request):
        if request.user.rol_global == 'super_admin':
            return Usuario.objects.select_related('organizacion').all()
        admin_sede_ids = self._get_admin_sede_ids(request)
        if admin_sede_ids:
            return Usuario.objects.filter(
                sedes_asignadas__sede_id__in=admin_sede_ids
            ).distinct()
        return Usuario.objects.none()
    
    def list(self, request):
        """Lista usuarios con filtros y paginación."""
        admin_sede_ids = self._get_admin_sede_ids(request)
        if request.user.rol_global != 'super_admin' and not admin_sede_ids:
            return Response({
                "error": {"code": "FORBIDDEN", "message": "No tiene permisos para listar usuarios.", "details": []}
            }, status=status.HTTP_403_FORBIDDEN)

        queryset = self.get_queryset(request).order_by('-creado_en')
        
        # Filtros
        q = request.query_params.get('q')
        if q:
            queryset = queryset.filter(
                models.Q(username__icontains=q) |
                models.Q(email__icontains=q) |
                models.Q(nombre_completo__icontains=q)
            )
        
        rol_global = request.query_params.get('rol_global')
        if rol_global:
            queryset = queryset.filter(rol_global=rol_global)
        
        is_active = request.query_params.get('is_active')
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active.lower() == 'true')
        
        # Paginación
        from apps.core.query_params import parse_pagination_params
        try:
            page, page_size = parse_pagination_params(request.query_params, default_size=20, max_size=100)
        except ValueError:
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": "Parámetros de paginación inválidos.", "details": []}
            }, status=status.HTTP_400_BAD_REQUEST)
        start = (page - 1) * page_size
        end = start + page_size
        
        total = queryset.count()
        usuarios = queryset[start:end]
        
        serializer = UsuarioListSerializer(usuarios, many=True)
        
        return Response({
            "data": serializer.data,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": (total + page_size - 1) // page_size,
            }
        })
    
    def create(self, request):
        """Crea un nuevo usuario (super_admin o admin_sede limitado a sus sedes)."""
        admin_sede_ids = {str(sid) for sid in self._get_admin_sede_ids(request)}
        if request.user.rol_global != 'super_admin':
            if not admin_sede_ids:
                return Response({
                    "error": {"code": "FORBIDDEN", "message": "No tiene permisos para crear usuarios.", "details": []}
                }, status=status.HTTP_403_FORBIDDEN)
            req_rol_global = request.data.get('rol_global', 'por_sede')
            if req_rol_global != 'por_sede':
                return Response({
                    "error": {"code": "FORBIDDEN", "message": "Un administrador de sede solo puede crear usuarios por sede.", "details": []}
                }, status=status.HTTP_403_FORBIDDEN)
            req_sedes = request.data.get('sedes') or []
            if not req_sedes:
                return Response({
                    "error": {"code": "VALIDATION_ERROR", "message": "Debe asignar al menos una sede administrada.", "details": []}
                }, status=status.HTTP_400_BAD_REQUEST)
            for s in req_sedes:
                sid = str(s.get('sede_id', '')) if isinstance(s, dict) else ''
                if sid not in admin_sede_ids:
                    return Response({
                        "error": {"code": "FORBIDDEN", "message": "No puede asignar sedes que no administra.", "details": []}
                    }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = UsuarioCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Error de validación en los campos enviados.",
                    "details": [
                        {"field": k, "issue": v if isinstance(v, list) else [str(v)]}
                        for k, v in serializer.errors.items()
                    ]
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            with transaction.atomic():
                usuario = serializer.save(organizacion=request.user.organizacion)
                
                log_audit(
                    request,
                    action=AuditAction.USER_CREATE,
                    entidad=AuditEntity.USUARIO,
                    entidad_id=str(usuario.id),
                    datos_nuevos={
                        'username': usuario.username,
                        'email': usuario.email,
                        'rol_global': usuario.rol_global,
                    }
                )
                
                response_serializer = UsuarioSerializer(usuario)
                return Response({"data": response_serializer.data}, status=status.HTTP_201_CREATED)
                
        except Exception as e:
            logger.exception(f"Error creando usuario: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al crear el usuario.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def retrieve(self, request, pk=None):
        """Obtiene detalle de un usuario."""
        admin_sede_ids = self._get_admin_sede_ids(request)
        if request.user.rol_global != 'super_admin' and not admin_sede_ids:
            return Response({
                "error": {"code": "FORBIDDEN", "message": "No tiene permisos para ver usuarios.", "details": []}
            }, status=status.HTTP_403_FORBIDDEN)
        try:
            usuario = self.get_queryset(request).get(id=pk)
        except Usuario.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Usuario no encontrado.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = UsuarioSerializer(usuario)
        return Response({"data": serializer.data})
    
    def partial_update(self, request, pk=None):
        """Actualiza un usuario (super_admin, admin_sede sobre usuarios de sus sedes, o propio usuario)."""
        admin_sede_ids: set[str] | None = None
        if request.user.rol_global == 'super_admin':
            try:
                usuario = Usuario.objects.get(id=pk)
            except Usuario.DoesNotExist:
                return Response({
                    "error": {"code": "NOT_FOUND", "message": "Usuario no encontrado.", "details": []}
                }, status=status.HTTP_404_NOT_FOUND)
        else:
            if 'is_staff' in request.data or 'is_superuser' in request.data:
                return Response({
                    "error": {"code": "FORBIDDEN", "message": "Solo super_admin puede modificar is_staff o is_superuser.", "details": []}
                }, status=status.HTTP_403_FORBIDDEN)
            admin_sede_ids = {str(sid) for sid in self._get_admin_sede_ids(request)}
            is_self = str(request.user.id) == str(pk)
            if admin_sede_ids:
                try:
                    usuario = self.get_queryset(request).get(id=pk)
                except Usuario.DoesNotExist:
                    if is_self:
                        usuario = request.user
                    else:
                        return Response({
                            "error": {"code": "NOT_FOUND", "message": "Usuario no encontrado.", "details": []}
                        }, status=status.HTTP_404_NOT_FOUND)
                if usuario.rol_global == 'super_admin':
                    return Response({
                        "error": {"code": "FORBIDDEN", "message": "No puede modificar un super_admin.", "details": []}
                    }, status=status.HTTP_403_FORBIDDEN)
                if request.data.get('rol_global') and request.data.get('rol_global') != usuario.rol_global:
                    return Response({
                        "error": {"code": "FORBIDDEN", "message": "No tiene permisos para cambiar rol_global.", "details": []}
                    }, status=status.HTTP_403_FORBIDDEN)
                if 'sedes' in request.data and isinstance(request.data.get('sedes'), list):
                    for s in request.data['sedes']:
                        sid = str(s.get('sede_id', '')) if isinstance(s, dict) else ''
                        if sid not in admin_sede_ids:
                            return Response({
                                "error": {"code": "FORBIDDEN", "message": "No puede asignar sedes que no administra.", "details": []}
                            }, status=status.HTTP_403_FORBIDDEN)
            elif is_self:
                usuario = request.user
                forbidden_fields = {'rol_global', 'is_active', 'is_staff', 'sedes'}
                if any(f in request.data for f in forbidden_fields):
                    return Response({
                        "error": {"code": "FORBIDDEN", "message": "No tiene permisos para modificar privilegios.", "details": []}
                    }, status=status.HTTP_403_FORBIDDEN)
            else:
                return Response({
                    "error": {"code": "FORBIDDEN", "message": "Solo puede actualizar su propio usuario.", "details": []}
                }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = UsuarioUpdateSerializer(
            usuario,
            data=request.data,
            partial=True,
            context={'request': request, 'allowed_sede_ids': admin_sede_ids},
        )
        if not serializer.is_valid():
            return Response({
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Error de validación en los campos enviados.",
                    "details": [
                        {"field": k, "issue": v if isinstance(v, list) else [str(v)]}
                        for k, v in serializer.errors.items()
                    ]
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            with transaction.atomic():
                usuario_anterior = {
                    'email': usuario.email,
                    'nombre_completo': usuario.nombre_completo,
                    'rol_global': usuario.rol_global,
                    'is_active': usuario.is_active,
                }
                
                usuario = serializer.save()
                
                log_audit(
                    request,
                    action=AuditAction.USER_UPDATE,
                    entidad=AuditEntity.USUARIO,
                    entidad_id=str(usuario.id),
                    datos_anteriores=usuario_anterior,
                    datos_nuevos={
                        'email': usuario.email,
                        'nombre_completo': usuario.nombre_completo,
                        'rol_global': usuario.rol_global,
                        'is_active': usuario.is_active,
                    }
                )
                
                response_serializer = UsuarioSerializer(usuario)
                return Response({"data": response_serializer.data})
                
        except Exception as e:
            logger.exception(f"Error actualizando usuario: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al actualizar el usuario.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def destroy(self, request, pk=None):
        """Elimina un usuario (solo super_admin)."""
        if request.user.rol_global != 'super_admin':
            return Response({
                "error": {"code": "FORBIDDEN", "message": "Solo super_admin puede eliminar usuarios.", "details": []}
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            usuario = Usuario.objects.get(id=pk)
        except Usuario.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Usuario no encontrado.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        # No permitir eliminar super_admin
        if usuario.rol_global == 'super_admin':
            return Response({
                "error": {"code": "FORBIDDEN", "message": "No se puede eliminar un super_admin.", "details": []}
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            with transaction.atomic():
                log_audit(
                    request,
                    action=AuditAction.USER_DELETE,
                    entidad=AuditEntity.USUARIO,
                    entidad_id=str(usuario.id),
                    datos_anteriores={
                        'username': usuario.username,
                        'email': usuario.email,
                    }
                )
                usuario.delete()
                
                return Response({"data": {"message": "Usuario eliminado correctamente."}}, status=status.HTTP_200_OK)
                
        except Exception as e:
            logger.exception(f"Error eliminando usuario: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al eliminar el usuario.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def reset_password(self, request, pk=None):
        """Restablece la contraseña de un usuario (super_admin o admin_sede de sus sedes)."""
        from django.contrib.auth.password_validation import validate_password
        from django.core.exceptions import ValidationError as DjangoValidationError

        if request.user.rol_global == 'super_admin':
            try:
                usuario = Usuario.objects.get(id=pk)
            except Usuario.DoesNotExist:
                return Response({
                    "error": {"code": "NOT_FOUND", "message": "Usuario no encontrado.", "details": []}
                }, status=status.HTTP_404_NOT_FOUND)
        else:
            admin_sede_ids = self._get_admin_sede_ids(request)
            if not admin_sede_ids:
                return Response({
                    "error": {"code": "FORBIDDEN", "message": "No tiene permisos para restablecer contraseñas.", "details": []}
                }, status=status.HTTP_403_FORBIDDEN)
            try:
                usuario = self.get_queryset(request).get(id=pk)
            except Usuario.DoesNotExist:
                return Response({
                    "error": {"code": "NOT_FOUND", "message": "Usuario no encontrado.", "details": []}
                }, status=status.HTTP_404_NOT_FOUND)
            if usuario.rol_global == 'super_admin':
                return Response({
                    "error": {"code": "FORBIDDEN", "message": "No puede restablecer la contraseña de un Super Administrador.", "details": []}
                }, status=status.HTTP_403_FORBIDDEN)

        new_password = (request.data.get('new_password') or '').strip()
        try:
            validate_password(new_password, user=usuario)
        except DjangoValidationError as exc:
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": " ".join(exc.messages), "details": list(exc.messages)}
            }, status=status.HTTP_400_BAD_REQUEST)

        usuario.set_password(new_password)
        usuario.save(update_fields=['password'])

        log_audit(
            request,
            action=AuditAction.USER_UPDATE,
            entidad=AuditEntity.USUARIO,
            entidad_id=str(usuario.id),
            datos_nuevos={'action': 'reset_password', 'username': usuario.username},
        )
        return Response({"data": {"message": f"Contraseña de {usuario.username} restablecida correctamente."}}, status=status.HTTP_200_OK)


# ==============================================================================
# USUARIO SEDE VIEWS (ROLES)
# ==============================================================================

class UsuarioSedeViewSet(ViewSet):
    """
    ViewSet para gestión de Roles de Usuario por Sede.
    
    Endpoints:
    - GET    /api/usuarios/{usuario_id}/sedes/           -> list
    - POST   /api/usuarios/{usuario_id}/sedes/           -> create (super_admin, admin_sede)
    - PATCH  /api/usuarios/{usuario_id}/sedes/{id}/      -> partial_update
    - DELETE /api/usuarios/{usuario_id}/sedes/{id}/      -> destroy
    """
    
    def get_usuario(self, request, usuario_id):
        try:
            if request.user.rol_global == 'super_admin':
                return Usuario.objects.get(id=usuario_id)
            admin_sede_ids = list(
                request.user.sedes_asignadas.filter(sede__activa=True, rol='admin_sede').values_list('sede_id', flat=True)
            )
            if not admin_sede_ids:
                return None
            # admin_sede solo puede ver usuarios de sus sedes administradas
            usuario = Usuario.objects.filter(
                id=usuario_id,
                sedes_asignadas__sede_id__in=admin_sede_ids
            ).first()
            if not usuario:
                raise Usuario.DoesNotExist()
            return usuario
        except Usuario.DoesNotExist:
            return None
    
    def list(self, request, usuario_id=None):
        """Lista roles de usuario en sedes."""
        if not user_is_admin_sede(request.user):
            return Response({
                "error": {"code": "FORBIDDEN", "message": "No tiene permisos para ver roles por sede.", "details": []}
            }, status=status.HTTP_403_FORBIDDEN)
        usuario = self.get_usuario(request, usuario_id)
        if not usuario:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Usuario no encontrado.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Filtrar sedes según permisos
        if request.user.rol_global == 'super_admin':
            qs = usuario.sedes_asignadas.select_related('sede').filter(sede__activa=True)
        else:
            sede_ids = request.user.sedes_asignadas.filter(
                sede__activa=True, rol='admin_sede'
            ).values_list('sede_id', flat=True)
            qs = usuario.sedes_asignadas.filter(sede_id__in=sede_ids).select_related('sede')
        
        serializer = UsuarioSedeSerializer(qs, many=True)
        return Response({"data": serializer.data})
    
    def create(self, request, usuario_id=None):
        """Asigna rol de usuario en sede."""
        if not user_is_admin_sede(request.user):
            return Response({
                "error": {"code": "FORBIDDEN", "message": "No tiene permisos para asignar roles en esta sede.", "details": []}
            }, status=status.HTTP_403_FORBIDDEN)
        usuario = self.get_usuario(request, usuario_id)
        if not usuario:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Usuario no encontrado.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Verificar permisos
        if request.user.rol_global != 'super_admin':
            usuario_sede = request.user.sedes_asignadas.filter(
                sede_id=request.data.get('sede'), rol='admin_sede'
            ).first()
            if not usuario_sede:
                return Response({
                    "error": {"code": "FORBIDDEN", "message": "No tiene permisos para asignar roles en esta sede.", "details": []}
                }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = UsuarioSedeCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Error de validación en los campos enviados.",
                    "details": [
                        {"field": k, "issue": v if isinstance(v, list) else [str(v)]}
                        for k, v in serializer.errors.items()
                    ]
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            with transaction.atomic():
                # Inyectar usuario desde la URL
                usuario_sede = serializer.save(usuario=usuario)
                
                log_audit(
                    request,
                    action=AuditAction.ROLE_ASSIGN,
                    entidad=AuditEntity.USUARIO,
                    entidad_id=str(usuario.id),
                    datos_nuevos={
                        'sede_id': str(usuario_sede.sede.id),
                        'rol': usuario_sede.rol,
                    }
                )
                
                response_serializer = UsuarioSedeSerializer(usuario_sede)
                return Response({"data": response_serializer.data}, status=status.HTTP_201_CREATED)
                
        except Exception as e:
            logger.exception(f"Error asignando rol: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al asignar rol.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def partial_update(self, request, usuario_id=None, pk=None):
        """Actualiza rol de usuario en sede."""
        if not user_is_admin_sede(request.user):
            return Response({
                "error": {"code": "FORBIDDEN", "message": "No tiene permisos para modificar roles en esta sede.", "details": []}
            }, status=status.HTTP_403_FORBIDDEN)
        usuario = self.get_usuario(request, usuario_id)
        if not usuario:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Usuario no encontrado.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        try:
            usuario_sede = usuario.sedes_asignadas.get(id=pk)
        except UsuarioSede.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Asignación no encontrada.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Verificar permisos
        if request.user.rol_global != 'super_admin':
            usuario_sede_check = request.user.sedes_asignadas.filter(
                sede=usuario_sede.sede, rol='admin_sede'
            ).first()
            if not usuario_sede_check:
                return Response({
                    "error": {"code": "FORBIDDEN", "message": "No tiene permisos para modificar roles en esta sede.", "details": []}
                }, status=status.HTTP_403_FORBIDDEN)
        
        rol_nuevo = request.data.get('rol')
        has_extra = 'permisos_extra' in request.data
        has_denegados = 'permisos_denegados' in request.data

        if (has_extra or has_denegados) and request.user.rol_global != 'super_admin':
            return Response({
                "error": {"code": "FORBIDDEN", "message": "Solo super_admin puede modificar excepciones de permisos por usuario.", "details": []}
            }, status=status.HTTP_403_FORBIDDEN)

        if not rol_nuevo and not has_extra and not has_denegados:
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": "Debe indicar 'rol', 'permisos_extra' o 'permisos_denegados'.", "details": []}
            }, status=status.HTTP_400_BAD_REQUEST)

        if rol_nuevo and rol_nuevo not in dict(UsuarioSede.ROLES):
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": f"Rol inválido: {rol_nuevo}", "details": []}
            }, status=status.HTTP_400_BAD_REQUEST)

        for field_name in ('permisos_extra', 'permisos_denegados'):
            if field_name in request.data:
                val = request.data.get(field_name)
                if not isinstance(val, list) or not all(isinstance(p, str) for p in val):
                    return Response({
                        "error": {"code": "VALIDATION_ERROR", "message": f"'{field_name}' debe ser una lista de códigos de permiso.", "details": []}
                    }, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                datos_anteriores = {
                    'rol': usuario_sede.rol,
                    'permisos_extra': usuario_sede.permisos_extra,
                    'permisos_denegados': usuario_sede.permisos_denegados,
                }
                if rol_nuevo:
                    usuario_sede.rol = rol_nuevo
                if has_extra:
                    usuario_sede.permisos_extra = request.data.get('permisos_extra') or []
                if has_denegados:
                    usuario_sede.permisos_denegados = request.data.get('permisos_denegados') or []
                usuario_sede.save()

                log_audit(
                    request,
                    action=AuditAction.ROLE_UPDATE,
                    entidad=AuditEntity.USUARIO,
                    entidad_id=str(usuario.id),
                    datos_anteriores=datos_anteriores,
                    datos_nuevos={
                        'rol': usuario_sede.rol,
                        'permisos_extra': usuario_sede.permisos_extra,
                        'permisos_denegados': usuario_sede.permisos_denegados,
                    }
                )

                response_serializer = UsuarioSedeSerializer(usuario_sede)
                return Response({"data": response_serializer.data})
                
        except Exception as e:
            logger.exception(f"Error actualizando rol: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al actualizar rol.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def destroy(self, request, usuario_id=None, pk=None):
        """Elimina asignación de rol."""
        if not user_is_admin_sede(request.user):
            return Response({
                "error": {"code": "FORBIDDEN", "message": "No tiene permisos para eliminar roles en esta sede.", "details": []}
            }, status=status.HTTP_403_FORBIDDEN)
        usuario = self.get_usuario(request, usuario_id)
        if not usuario:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Usuario no encontrado.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        try:
            usuario_sede = usuario.sedes_asignadas.get(id=pk)
        except UsuarioSede.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Asignación no encontrada.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Verificar permisos
        if request.user.rol_global != 'super_admin':
            usuario_sede_check = request.user.sedes_asignadas.filter(
                sede=usuario_sede.sede, rol='admin_sede'
            ).first()
            if not usuario_sede_check:
                return Response({
                    "error": {"code": "FORBIDDEN", "message": "No tiene permisos para eliminar roles en esta sede.", "details": []}
                }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            with transaction.atomic():
                log_audit(
                    request,
                    action=AuditAction.ROLE_REMOVE,
                    entidad=AuditEntity.USUARIO,
                    entidad_id=str(usuario.id),
                    datos_anteriores={
                        'sede_id': str(usuario_sede.sede.id),
                        'rol': usuario_sede.rol,
                    }
                )
                usuario_sede.delete()
                
                return Response({"data": {"message": "Rol eliminado correctamente."}}, status=status.HTTP_200_OK)
                
        except Exception as e:
            logger.exception(f"Error eliminando rol: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al eliminar rol.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ==============================================================================
# CONFIGURACIÓN VIEWS
# ==============================================================================

class ConfiguracionSedeViewSet(ViewSet):
    """
    ViewSet para Configuraciones de Sede.
    
    Endpoints:
    - GET    /api/sedes/{sede_id}/config/           -> list
    - POST   /api/sedes/{sede_id}/config/           -> create (admin_sede, super_admin)
    - GET    /api/sedes/{sede_id}/config/{id}/      -> retrieve
    - PATCH  /api/sedes/{sede_id}/config/{id}/      -> partial_update
    - DELETE /api/sedes/{sede_id}/config/{id}/      -> destroy
    """
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {
        'list': ['admin.config.ver'],
        'retrieve': ['admin.config.ver'],
        'create': ['admin.config.crear'],
        'partial_update': ['admin.config.editar'],
        'destroy': ['admin.config.eliminar'],
    }
    
    def get_sede(self, request, sede_id):
        try:
            return Sede.objects.get(id=sede_id, activa=True)
        except Sede.DoesNotExist:
            return None
    
    def list(self, request, sede_id=None):
        sede = self.get_sede(request, sede_id)
        if not sede:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Sede no encontrada.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Verificar permisos
        if request.user.rol_global != 'super_admin':
            usuario_sede = request.user.sedes_asignadas.filter(
                sede_id=sede_id, sede__activa=True
            ).first()
            if not usuario_sede:
                return Response({
                    "error": {"code": "FORBIDDEN", "message": "No tiene acceso a esta sede.", "details": []}
                }, status=status.HTTP_403_FORBIDDEN)
        
        qs = ConfiguracionSede.objects.filter(sede=sede).order_by('clave')
        serializer = ConfiguracionSedeSerializer(qs, many=True)
        return Response({"data": serializer.data})
    
    def create(self, request, sede_id=None):
        sede = self.get_sede(request, sede_id)
        if not sede:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Sede no encontrada.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Verificar permisos
        if request.user.rol_global != 'super_admin':
            usuario_sede = request.user.sedes_asignadas.filter(
                sede_id=sede_id, rol__in=['admin_sede']
            ).first()
            if not usuario_sede:
                return Response({
                    "error": {"code": "FORBIDDEN", "message": "No tiene permisos para crear configuraciones en esta sede.", "details": []}
                }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = ConfiguracionSedeCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Error de validación en los campos enviados.",
                    "details": [
                        {"field": k, "issue": v if isinstance(v, list) else [str(v)]}
                        for k, v in serializer.errors.items()
                    ]
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            with transaction.atomic():
                config = serializer.save(sede=sede)
                
                log_audit(
                    request,
                    action=AuditAction.CONFIG_CREATE,
                    entidad=AuditEntity.CONFIGURACION,
                    entidad_id=str(config.id),
                    datos_nuevos={
                        'clave': config.clave,
                        'valor': config.valor,
                    }
                )
                
                response_serializer = ConfiguracionSedeSerializer(config)
                return Response({"data": response_serializer.data}, status=status.HTTP_201_CREATED)
                
        except Exception as e:
            logger.exception(f"Error creando configuración: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al crear configuración.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def retrieve(self, request, sede_id=None, pk=None):
        sede = self.get_sede(request, sede_id)
        if not sede:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Sede no encontrada.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        try:
            config = ConfiguracionSede.objects.get(id=pk, sede=sede)
        except ConfiguracionSede.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Configuración no encontrada.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = ConfiguracionSedeSerializer(config)
        return Response({"data": serializer.data})
    
    def partial_update(self, request, sede_id=None, pk=None):
        sede = self.get_sede(request, sede_id)
        if not sede:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Sede no encontrada.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        try:
            config = ConfiguracionSede.objects.get(id=pk, sede=sede)
        except ConfiguracionSede.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Configuración no encontrada.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = ConfiguracionSedeCreateSerializer(config, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response({
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Error de validación en los campos enviados.",
                    "details": [
                        {"field": k, "issue": v if isinstance(v, list) else [str(v)]}
                        for k, v in serializer.errors.items()
                    ]
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            with transaction.atomic():
                valor_anterior = config.valor
                config = serializer.save()
                
                log_audit(
                    request,
                    action=AuditAction.CONFIG_UPDATE,
                    entidad=AuditEntity.CONFIGURACION,
                    entidad_id=str(config.id),
                    datos_anteriores={'valor': valor_anterior},
                    datos_nuevos={'valor': config.valor}
                )
                
                response_serializer = ConfiguracionSedeSerializer(config)
                return Response({"data": response_serializer.data})
                
        except Exception as e:
            logger.exception(f"Error actualizando configuración: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al actualizar configuración.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def destroy(self, request, sede_id=None, pk=None):
        """Elimina una configuración (solo super_admin)."""
        if request.user.rol_global != 'super_admin':
            return Response({
                "error": {"code": "FORBIDDEN", "message": "Solo super_admin puede eliminar configuraciones.", "details": []}
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            config = ConfiguracionSede.objects.get(id=pk, sede_id=sede_id)
        except ConfiguracionSede.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Configuración no encontrada.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        try:
            with transaction.atomic():
                log_audit(
                    request,
                    action=AuditAction.CONFIG_DELETE,
                    entidad=AuditEntity.CONFIGURACION,
                    entidad_id=str(pk),
                    datos_anteriores={'clave': config.clave}
                )
                config.delete()
                
                return Response({"data": {"message": "Configuración eliminada correctamente."}}, status=status.HTTP_200_OK)
                
        except Exception as e:
            logger.exception(f"Error eliminando configuración: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al eliminar configuración.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ==============================================================================
# DEPARTAMENTO VIEWS
# ==============================================================================

class DepartamentoViewSet(ViewSet):
    """
    ViewSet para gestión de Departamentos por Sede.
    
    Endpoints:
    - GET    /api/sedes/{sede_id}/departamentos/           -> list
    - POST   /api/sedes/{sede_id}/departamentos/           -> create (admin_sede, super_admin)
    - GET    /api/sedes/{sede_id}/departamentos/{id}/      -> retrieve
    - PATCH  /api/sedes/{sede_id}/departamentos/{id}/      -> partial_update
    - DELETE /api/sedes/{sede_id}/departamentos/{id}/      -> destroy
    """
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {
        'list': ['visitantes.ver', 'admin.departamentos.ver'],
        'retrieve': ['visitantes.ver', 'admin.departamentos.ver'],
        'create': ['admin.departamentos.crear'],
        'partial_update': ['admin.departamentos.editar'],
        'destroy': ['admin.departamentos.eliminar'],
    }
    
    def get_sede(self, request, sede_id):
        try:
            return Sede.objects.get(id=sede_id, activa=True)
        except Sede.DoesNotExist:
            return None
    
    def list(self, request, sede_id=None):
        sede = self.get_sede(request, sede_id)
        if not sede:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Sede no encontrada.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Verificar acceso a sede
        if request.user.rol_global != 'super_admin':
            usuario_sede = request.user.sedes_asignadas.filter(
                sede_id=sede_id, sede__activa=True
            ).first()
            if not usuario_sede:
                return Response({
                    "error": {"code": "FORBIDDEN", "message": "No tiene acceso a esta sede.", "details": []}
                }, status=status.HTTP_403_FORBIDDEN)
        
        qs = Departamento.objects.filter(sede=sede, activo=True).order_by('codigo')
        
        # Paginación
        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size
        
        total = qs.count()
        departamentos = qs[start:end]
        
        serializer = DepartamentoSerializer(departamentos, many=True)
        
        return Response({
            "data": serializer.data,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": (total + page_size - 1) // page_size,
            }
        })
    
    def create(self, request, sede_id=None):
        sede = self.get_sede(request, sede_id)
        if not sede:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Sede no encontrada.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Verificar permisos
        if request.user.rol_global != 'super_admin':
            usuario_sede = request.user.sedes_asignadas.filter(
                sede_id=sede_id, rol__in=['admin_sede']
            ).first()
            if not usuario_sede:
                return Response({
                    "error": {"code": "FORBIDDEN", "message": "No tiene permisos para crear departamentos en esta sede.", "details": []}
                }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = DepartamentoCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Error de validación en los campos enviados.",
                    "details": [
                        {"field": k, "issue": v if isinstance(v, list) else [str(v)]}
                        for k, v in serializer.errors.items()
                    ]
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            with transaction.atomic():
                depto = serializer.save(sede=sede)
                
                log_audit(
                    request,
                    action=AuditAction.CONFIG_CREATE,
                    entidad=AuditEntity.DEPARTAMENTO,
                    entidad_id=str(depto.id),
                    datos_nuevos={
                        'codigo': depto.codigo,
                        'nombre': depto.nombre,
                    }
                )
                
                response_serializer = DepartamentoSerializer(depto)
                return Response({"data": response_serializer.data}, status=status.HTTP_201_CREATED)
                
        except Exception as e:
            logger.exception(f"Error creando departamento: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al crear departamento.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def retrieve(self, request, sede_id=None, pk=None):
        sede = self.get_sede(request, sede_id)
        if not sede:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Sede no encontrada.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        try:
            depto = Departamento.objects.get(id=pk, sede=sede, activo=True)
        except Departamento.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Departamento no encontrado.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = DepartamentoSerializer(depto)
        return Response({"data": serializer.data})
    
    def partial_update(self, request, sede_id=None, pk=None):
        sede = self.get_sede(request, sede_id)
        if not sede:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Sede no encontrada.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        try:
            depto = Departamento.objects.get(id=pk, sede=sede, activo=True)
        except Departamento.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Departamento no encontrado.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Verificar permisos
        if request.user.rol_global != 'super_admin':
            usuario_sede = request.user.sedes_asignadas.filter(
                sede_id=sede_id, rol__in=['admin_sede']
            ).first()
            if not usuario_sede:
                return Response({
                    "error": {"code": "FORBIDDEN", "message": "No tiene permisos para modificar departamentos en esta sede.", "details": []}
                }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = DepartamentoCreateSerializer(depto, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response({
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Error de validación en los campos enviados.",
                    "details": [
                        {"field": k, "issue": v if isinstance(v, list) else [str(v)]}
                        for k, v in serializer.errors.items()
                    ]
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            with transaction.atomic():
                depto = serializer.save()
                
                log_audit(
                    request,
                    action=AuditAction.CONFIG_UPDATE,
                    entidad=AuditEntity.DEPARTAMENTO,
                    entidad_id=str(depto.id),
                    datos_nuevos={
                        'codigo': depto.codigo,
                        'nombre': depto.nombre,
                    }
                )
                
                response_serializer = DepartamentoSerializer(depto)
                return Response({"data": response_serializer.data})
                
        except Exception as e:
            logger.exception(f"Error actualizando departamento: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al actualizar departamento.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def destroy(self, request, sede_id=None, pk=None):
        """Elimina (desactiva) un departamento (solo super_admin, admin_sede)."""
        sede = self.get_sede(request, sede_id)
        if not sede:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Sede no encontrada.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        try:
            depto = Departamento.objects.get(id=pk, sede=sede, activo=True)
        except Departamento.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Departamento no encontrado.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Verificar permisos
        if request.user.rol_global != 'super_admin':
            usuario_sede = request.user.sedes_asignadas.filter(
                sede_id=sede_id, rol__in=['admin_sede']
            ).first()
            if not usuario_sede:
                return Response({
                    "error": {"code": "FORBIDDEN", "message": "No tiene permisos para eliminar departamentos en esta sede.", "details": []}
                }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            with transaction.atomic():
                log_audit(
                    request,
                    action=AuditAction.CONFIG_DELETE,
                    entidad=AuditEntity.DEPARTAMENTO,
                    entidad_id=str(pk),
                    datos_anteriores={'codigo': depto.codigo, 'nombre': depto.nombre}
                )
                depto.activo = False
                depto.save(update_fields=['activo'])
                
                return Response({"data": {"message": "Departamento desactivado correctamente."}}, status=status.HTTP_200_OK)
                
        except Exception as e:
            logger.exception(f"Error eliminando departamento: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al eliminar departamento.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



# ==============================================================================
# ROLES Y PERMISOS PARAMETRIZABLES
# ==============================================================================

class RolPermisoViewSet(ViewSet):
    """
    CRUD para plantillas de roles y permisos en base de datos.
    - GET   /api/roles-permisos/       -> Lista roles efectivos (org override > sistema)
    - POST  /api/roles-permisos/       -> Crea rol personalizado para la organización
    - PATCH /api/roles-permisos/{pk}/  -> Actualiza permisos del rol
    """
    permission_classes = [IsAuthenticated]

    def list(self, request):
        org_id = getattr(request.user, 'organizacion_id', None)
        sistema = list(RolPermiso.objects.filter(organizacion__isnull=True).order_by('rol'))
        by_rol = {r.rol: r for r in sistema}
        if org_id:
            for r in RolPermiso.objects.filter(organizacion_id=org_id).order_by('rol'):
                by_rol[r.rol] = r
        serializer = RolPermisoSerializer(list(by_rol.values()), many=True)
        return Response({"data": serializer.data})

    def create(self, request):
        if request.user.rol_global != 'super_admin':
            return Response(
                {"error": {"code": "FORBIDDEN", "message": "Solo super_admin puede crear roles personalizados."}},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = RolPermisoSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Datos inválidos.", "details": serializer.errors}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        rol_obj = serializer.save(organizacion=request.user.organizacion, es_sistema=False)
        return Response({"data": RolPermisoSerializer(rol_obj).data}, status=status.HTTP_201_CREATED)

    def partial_update(self, request, pk=None):
        if request.user.rol_global != 'super_admin':
            return Response(
                {"error": {"code": "FORBIDDEN", "message": "Solo super_admin puede editar permisos de roles."}},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            rol_obj = RolPermiso.objects.get(id=pk)
        except RolPermiso.DoesNotExist:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Rol no encontrado."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        permisos = request.data.get('permisos')
        if permisos is not None and not isinstance(permisos, list):
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "permisos debe ser una lista."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Si es plantilla del sistema y el usuario pertenece a una organización, crear/actualizar override por org
        org_id = getattr(request.user, 'organizacion_id', None)
        if rol_obj.organizacion_id is None and org_id:
            rol_obj, _ = RolPermiso.objects.get_or_create(
                organizacion_id=org_id,
                rol=rol_obj.rol,
                defaults={
                    'nombre_display': rol_obj.nombre_display,
                    'descripcion': rol_obj.descripcion,
                    'permisos': rol_obj.permisos,
                    'es_sistema': rol_obj.es_sistema,
                },
            )

        for field in ('nombre_display', 'descripcion', 'permisos'):
            if field in request.data:
                setattr(rol_obj, field, request.data[field])
        rol_obj.save()

        log_audit(
            request,
            action=AuditAction.USER_UPDATE,
            entidad=AuditEntity.USUARIO,
            entidad_id=str(rol_obj.id),
            datos_nuevos={'action': 'update_rol_permiso', 'rol': rol_obj.rol, 'permisos_count': len(rol_obj.permisos)},
        )
        return Response({"data": RolPermisoSerializer(rol_obj).data})


class UserThemeConfigView(APIView):
    """
    GET /api/usuarios/me/tema/ -> Obtiene la configuración de tema personal del usuario.
    PUT /api/usuarios/me/tema/ -> Guarda o actualiza la configuración de tema del usuario.
    """
    permission_classes = [IsAuthenticated]

    def _serialize(self, cfg):
        return {
            'user_id': str(cfg.usuario_id),
            'preset_id': cfg.preset_id,
            'mode': cfg.mode,
            'primary_color': cfg.primary_color,
            'border_radius': cfg.border_radius,
            'density': cfg.density,
            'actualizado_en': cfg.actualizado_en.isoformat() if cfg.actualizado_en else None,
        }

    def get(self, request):
        from .models import UserThemeConfig
        cfg, _ = UserThemeConfig.objects.get_or_create(usuario=request.user)
        return Response({"data": self._serialize(cfg)})

    def put(self, request):
        import re
        from .models import UserThemeConfig
        cfg, _ = UserThemeConfig.objects.get_or_create(usuario=request.user)

        preset_id = request.data.get('preset_id', cfg.preset_id)
        mode = request.data.get('mode', cfg.mode)
        primary_color = request.data.get('primary_color', cfg.primary_color)
        border_radius = request.data.get('border_radius', cfg.border_radius)
        density = request.data.get('density', cfg.density)

        if mode not in ('light', 'dark', 'system'):
            return Response({"error": {"code": "VALIDATION_ERROR", "message": "Modo inválido."}}, status=400)
        if border_radius not in ('sm', 'md', 'lg'):
            return Response({"error": {"code": "VALIDATION_ERROR", "message": "Radio de borde inválido."}}, status=400)
        if density not in ('compact', 'spacious'):
            return Response({"error": {"code": "VALIDATION_ERROR", "message": "Densidad inválida."}}, status=400)
        if not re.match(r'^#[0-9a-fA-F]{6}$', str(primary_color)):
            return Response({"error": {"code": "VALIDATION_ERROR", "message": "Color primario debe ser HEX (#RRGGBB)."}}, status=400)

        cfg.preset_id = str(preset_id)[:50]
        cfg.mode = mode
        cfg.primary_color = primary_color.lower()
        cfg.border_radius = border_radius
        cfg.density = density
        cfg.save()
        return Response({"data": self._serialize(cfg)})
