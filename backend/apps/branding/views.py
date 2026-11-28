"""
Vistas para el módulo Branding (Sistema de Diseño y Temas).
API pública + API admin con RBAC.
"""
import logging
from django.http import JsonResponse
from rest_framework.views import APIView
from rest_framework.viewsets import ViewSet
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.decorators import action

from .models import TemaOrganizacion, TemaSede
from .serializers import (
    TemaOrganizacionSerializer, TemaSedeSerializer, TemaResueltoSerializer,
    TemaOrganizacionPreviewSerializer,
    LogoUploadSerializer, FaviconUploadSerializer, BgLoginUploadSerializer,
)
from .services import resolve_tema, resolve_tema_organizacion, invalidate_cached_tema
from apps.core.audit import log_audit, AuditAction, AuditEntity
from apps.tenants.models import Sede, Organizacion

logger = logging.getLogger('scgv.branding')


# ==============================================================================
# API PÚBLICA (Sin autenticación) - Para carga inicial del Frontend
# ==============================================================================

class BrandingPublicView(APIView):
    """
    GET /api/branding/active/
    
    Endpoint público para obtener el tema resuelto de la sede activa.
    Usa header X-Sede-Id o sesión del usuario.
    Caché Redis 5 minutos.
    """
    authentication_classes = []  # Sin autenticación
    permission_classes = []      # Público
    
    def get(self, request):
        # Obtener sede_id del header o query param
        sede_id = request.headers.get('X-Sede-Id') or request.query_params.get('sede_id')
        
        if not sede_id:
            return JsonResponse({
                'error': {'code': 'MISSING_SEDE', 'message': 'Se requiere X-Sede-Id header o sede_id query param.'}
            }, status=400)
        
        try:
            tema = resolve_tema(sede_id)
            serializer = TemaResueltoSerializer(tema)
            return JsonResponse({'data': serializer.data})
        except Exception as e:
            logger.error(f"Error resolviendo tema público para sede {sede_id}: {e}")
            # Fallback a defaults del sistema
            from .services import SYSTEM_DEFAULTS
            return JsonResponse({'data': SYSTEM_DEFAULTS})


# ==============================================================================
# API ADMIN - TEMA ORGANIZACIÓN (super_admin)
# ==============================================================================

class TemaOrganizacionViewSet(ViewSet):
    """
    ViewSet para gestión del tema de organización (super_admin).
    
    Endpoints:
    - GET    /api/branding/organizacion/          -> retrieve (tema org)
    - PUT    /api/branding/organizacion/          -> update (tema org)
    - POST   /api/branding/organizacion/logo/     -> upload logo principal
    - POST   /api/branding/organizacion/logo_reducido/ -> upload logo reducido
    - POST   /api/branding/organizacion/favicon/  -> upload favicon
    - POST   /api/branding/organizacion/bg_login/ -> upload bg login
    - GET    /api/branding/preview/               -> preview sin guardar
    """
    
    def get_permissions(self):
        from rest_framework.permissions import IsAuthenticated
        return [IsAuthenticated()]
    
    def check_super_admin(self, request):
        """Verifica que el usuario sea super_admin."""
        if request.user.rol_global != 'super_admin':
            return Response({
                "error": {"code": "FORBIDDEN", "message": "Solo super_admin puede gestionar tema de organización."}
            }, status=status.HTTP_403_FORBIDDEN)
        return None
    
    def get_organizacion(self, request):
        """Obtiene la organización del usuario (super_admin ve la suya)."""
        if request.user.rol_global == 'super_admin':
            return request.user.organizacion
        return None
    
    def retrieve(self, request):
        """Obtiene el tema de la organización."""
        error = self.check_super_admin(request)
        if error:
            return error
        
        org = self.get_organizacion(request)
        if not org:
            return Response({
                "error": {"code": "NO_ORG", "message": "Usuario no tiene organización asignada."}
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            tema = TemaOrganizacion.objects.get(organizacion=org)
        except TemaOrganizacion.DoesNotExist:
            # Crear tema por defecto si no existe
            tema = TemaOrganizacion.objects.create(organizacion=org)
        
        serializer = TemaOrganizacionSerializer(tema)
        return Response({"data": serializer.data})
    
    def update(self, request):
        """Actualiza el tema de la organización."""
        error = self.check_super_admin(request)
        if error:
            return error
        
        org = self.get_organizacion(request)
        if not org:
            return Response({
                "error": {"code": "NO_ORG", "message": "Usuario no tiene organización asignada."}
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            tema = TemaOrganizacion.objects.get(organizacion=org)
        except TemaOrganizacion.DoesNotExist:
            tema = TemaOrganizacion.objects.create(organizacion=org)
        
        serializer = TemaOrganizacionSerializer(tema, data=request.data, partial=True)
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
            tema = serializer.save(actualizado_por=request.user)
            
            # Invalidar caché de todas las sedes de la organización
            from .services import invalidate_cached_tema
            from apps.tenants.models import Sede
            for sede in Sede.objects.filter(organizacion=org):
                invalidate_cached_tema(str(sede.id))
            
            log_audit(
                request,
                action=AuditAction.BRANDING_UPDATE,
                entidad=AuditEntity.CONFIGURACION,
                entidad_id=tema.id,
                datos_nuevos={'tipo': 'tema_organizacion'}
            )
            
            response_serializer = TemaOrganizacionSerializer(tema)
            return Response({"data": response_serializer.data})
            
        except Exception as e:
            logger.exception(f"Error actualizando tema organización: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al actualizar el tema.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['post'], url_path='logo', parser_classes=[MultiPartParser, FormParser])
    def upload_logo(self, request):
        """Sube logo principal de la organización."""
        error = self.check_super_admin(request)
        if error:
            return error
        
        org = self.get_organizacion(request)
        serializer = LogoUploadSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": "Archivo inválido.", "details": serializer.errors}
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            tema, _ = TemaOrganizacion.objects.get_or_create(organizacion=org)
            
            # Eliminar logo anterior si existe
            if tema.logo_principal:
                tema.logo_principal.delete(save=False)
            
            tema.logo_principal = serializer.validated_data['logo']
            tema.actualizado_por = request.user
            tema.save(update_fields=['logo_principal', 'actualizado_por', 'actualizado_en'])
            
            # Invalidar caché
            from .services import invalidate_cached_tema
            from apps.tenants.models import Sede
            for sede in Sede.objects.filter(organizacion=org):
                invalidate_cached_tema(str(sede.id))
            
            log_audit(request, AuditAction.BRANDING_UPDATE, AuditEntity.CONFIGURACION, tema.id, 
                     datos_nuevos={'campo': 'logo_principal'})
            
            return Response({
                "data": {"url": tema.logo_principal.url, "message": "Logo subido correctamente"}
            })
            
        except Exception as e:
            logger.exception(f"Error subiendo logo: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al subir logo.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['post'], url_path='logo_reducido', parser_classes=[MultiPartParser, FormParser])
    def upload_logo_reducido(self, request):
        """Sube logo reducido/isotipo."""
        error = self.check_super_admin(request)
        if error:
            return error
        
        org = self.get_organizacion(request)
        # Reutilizar LogoUploadSerializer (mismos validadores)
        serializer = LogoUploadSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": "Archivo inválido.", "details": serializer.errors}
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            tema, _ = TemaOrganizacion.objects.get_or_create(organizacion=org)
            if tema.logo_reducido:
                tema.logo_reducido.delete(save=False)
            tema.logo_reducido = serializer.validated_data['logo']
            tema.actualizado_por = request.user
            tema.save(update_fields=['logo_reducido', 'actualizado_por', 'actualizado_en'])
            
            # Invalidar caché
            from .services import invalidate_cached_tema
            from apps.tenants.models import Sede
            for sede in Sede.objects.filter(organizacion=org):
                invalidate_cached_tema(str(sede.id))
            
            return Response({"data": {"url": tema.logo_reducido.url, "message": "Logo reducido subido correctamente"}})
        except Exception as e:
            logger.exception(f"Error subiendo logo reducido: {e}")
            return Response({"error": {"code": "INTERNAL_ERROR", "message": "Error interno."}}, status=500)
    
    @action(detail=False, methods=['post'], url_path='favicon', parser_classes=[MultiPartParser, FormParser])
    def upload_favicon(self, request):
        """Sube favicon."""
        error = self.check_super_admin(request)
        if error:
            return error
        
        org = self.get_organizacion(request)
        serializer = FaviconUploadSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": "Archivo inválido.", "details": serializer.errors}
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            tema, _ = TemaOrganizacion.objects.get_or_create(organizacion=org)
            if tema.favicon:
                tema.favicon.delete(save=False)
            tema.favicon = serializer.validated_data['favicon']
            tema.actualizado_por = request.user
            tema.save(update_fields=['favicon', 'actualizado_por', 'actualizado_en'])
            
            from .services import invalidate_cached_tema
            from apps.tenants.models import Sede
            for sede in Sede.objects.filter(organizacion=org):
                invalidate_cached_tema(str(sede.id))
            
            return Response({"data": {"url": tema.favicon.url, "message": "Favicon subido correctamente"}})
        except Exception as e:
            logger.exception(f"Error subiendo favicon: {e}")
            return Response({"error": {"code": "INTERNAL_ERROR", "message": "Error interno."}}, status=500)
    
    @action(detail=False, methods=['post'], url_path='bg_login', parser_classes=[MultiPartParser, FormParser])
    def upload_bg_login(self, request):
        """Sube imagen de fondo de login."""
        error = self.check_super_admin(request)
        if error:
            return error
        
        org = self.get_organizacion(request)
        serializer = BgLoginUploadSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": "Archivo inválido.", "details": serializer.errors}
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            tema, _ = TemaOrganizacion.objects.get_or_create(organizacion=org)
            if tema.bg_login:
                tema.bg_login.delete(save=False)
            tema.bg_login = serializer.validated_data['bg_login']
            tema.actualizado_por = request.user
            tema.save(update_fields=['bg_login', 'actualizado_por', 'actualizado_en'])
            
            from .services import invalidate_cached_tema
            from apps.tenants.models import Sede
            for sede in Sede.objects.filter(organizacion=org):
                invalidate_cached_tema(str(sede.id))
            
            return Response({"data": {"url": tema.bg_login.url, "message": "Fondo de login subido correctamente"}})
        except Exception as e:
            logger.exception(f"Error subiendo bg_login: {e}")
            return Response({"error": {"code": "INTERNAL_ERROR", "message": "Error interno."}}, status=500)
    
    @action(detail=False, methods=['post'], url_path='preview')
    def preview(self, request):
        """Valida tokens y retorna validación de contraste sin guardar."""
        error = self.check_super_admin(request)
        if error:
            return error
        
        serializer = TemaOrganizacionPreviewSerializer(data={'tokens': request.data})
        if not serializer.is_valid():
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": "Tokens inválidos.", "details": serializer.errors}
            }, status=status.HTTP_400_BAD_REQUEST)
        
        validation = serializer.validated_data  # Resultado de contraste_validacion
        return Response({"data": validation})


# ==============================================================================
# API ADMIN - TEMA SEDE (admin_sede)
# ==============================================================================

class TemaSedeViewSet(ViewSet):
    """
    ViewSet para gestión del tema de sede (admin_sede).
    
    Endpoints:
    - GET    /api/branding/sede/{sede_id}/        -> retrieve (override + resuelto)
    - PUT    /api/branding/sede/{sede_id}/        -> update override
    - DELETE /api/branding/sede/{sede_id}/        -> delete override (volver a heredar)
    - POST   /api/branding/sede/{sede_id}/logo/   -> upload logo sede
    """
    
    def get_permissions(self):
        from rest_framework.permissions import IsAuthenticated
        return [IsAuthenticated()]
    
    def check_admin_sede(self, request, sede_id):
        """Verifica permisos admin_sede o super_admin para la sede."""
        if request.user.rol_global == 'super_admin':
            return None
        
        if hasattr(request.user, 'sedes_asignadas'):
            usuario_sede = request.user.sedes_asignadas.filter(sede_id=sede_id).first()
            if usuario_sede and usuario_sede.rol in ['admin_sede']:
                return None
        
        return Response({
            "error": {"code": "FORBIDDEN", "message": "Requiere rol admin_sede en esta sede."}
        }, status=status.HTTP_403_FORBIDDEN)
    
    def retrieve(self, request, sede_id=None):
        """Obtiene override de sede + tema resuelto."""
        error = self.check_admin_sede(request, sede_id)
        if error:
            return error
        
        try:
            sede = Sede.objects.get(id=sede_id)
        except Sede.DoesNotExist:
            return Response({"error": {"code": "NOT_FOUND", "message": "Sede no encontrada."}}, status=404)
        
        # Tema resuelto completo
        from .services import resolve_tema
        tema_resuelto = resolve_tema(sede_id)
        
        # Override actual (si existe)
        try:
            override = TemaSede.objects.get(sede=sede)
            override_serializer = TemaSedeSerializer(override)
            override_data = override_serializer.data
        except TemaSede.DoesNotExist:
            override_data = None
        
        return Response({
            "data": {
                "override": override_data,
                "tema_resuelto": tema_resuelto
            }
        })
    
    def update(self, request, sede_id=None):
        """Actualiza override de tema de sede."""
        error = self.check_admin_sede(request, sede_id)
        if error:
            return error
        
        try:
            sede = Sede.objects.get(id=sede_id)
        except Sede.DoesNotExist:
            return Response({"error": {"code": "NOT_FOUND", "message": "Sede no encontrada."}}, status=404)
        
        override, _ = TemaSede.objects.get_or_create(sede=sede)
        serializer = TemaSedeSerializer(override, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": "Error de validación.", "details": serializer.errors}
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            override = serializer.save(actualizado_por=request.user)
            
            # Invalidar caché
            from .services import invalidate_cached_tema
            invalidate_cached_tema(sede_id)
            
            log_audit(request, AuditAction.BRANDING_UPDATE, AuditEntity.CONFIGURACION, override.id,
                     datos_nuevos={'tipo': 'tema_sede_override', 'sede': str(sede_id)})
            
            response_serializer = TemaSedeSerializer(override)
            return Response({"data": response_serializer.data})
            
        except Exception as e:
            logger.exception(f"Error actualizando tema sede: {e}")
            return Response({"error": {"code": "INTERNAL_ERROR", "message": "Error interno."}}, status=500)
    
    def destroy(self, request, sede_id=None):
        """Elimina override de sede (vuelve a heredar de organización)."""
        error = self.check_admin_sede(request, sede_id)
        if error:
            return error
        
        try:
            override = TemaSede.objects.get(sede_id=sede_id)
        except TemaSede.DoesNotExist:
            return Response({"error": {"code": "NOT_FOUND", "message": "No hay override para esta sede."}}, status=404)
        
        try:
            with transaction.atomic():
                override_id = override.id
                override.delete()
                
                # Invalidar caché
                from .services import invalidate_cached_tema
                invalidate_cached_tema(sede_id)
                
                log_audit(request, AuditAction.BRANDING_UPDATE, AuditEntity.CONFIGURACION, override_id,
                         datos_anteriores={'tipo': 'tema_sede_override'}, 
                         datos_nuevos={'accion': 'deleted', 'sede': sede_id})
                
                return Response({"data": {"message": "Override eliminado. La sede ahora hereda de la organización."}})
        except Exception as e:
            logger.exception(f"Error eliminando override: {e}")
            return Response({"error": {"code": "INTERNAL_ERROR", "message": "Error interno."}}, status=500)
    
    @action(detail=False, methods=['post'], url_path='logo', parser_classes=[MultiPartParser, FormParser])
    def upload_logo(self, request, sede_id=None):
        """Sube logo propio de la sede."""
        error = self.check_admin_sede(request, sede_id)
        if error:
            return error
        
        try:
            sede = Sede.objects.get(id=sede_id)
        except Sede.DoesNotExist:
            return Response({"error": {"code": "NOT_FOUND", "message": "Sede no encontrada."}}, status=404)
        
        serializer = LogoUploadSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"error": {"code": "VALIDATION_ERROR", "details": serializer.errors}}, status=400)
        
        try:
            override, _ = TemaSede.objects.get_or_create(sede=sede)
            if override.logo_principal:
                override.logo_principal.delete(save=False)
            override.logo_principal = serializer.validated_data['logo']
            override.actualizado_por = request.user
            override.save(update_fields=['logo_principal', 'actualizado_por', 'actualizado_en'])
            
            from .services import invalidate_cached_tema
            invalidate_cached_tema(sede_id)
            
            return Response({"data": {"url": override.logo_principal.url, "message": "Logo de sede subido correctamente"}})
        except Exception as e:
            logger.exception(f"Error subiendo logo sede: {e}")
            return Response({"error": {"code": "INTERNAL_ERROR", "message": "Error interno."}}, status=500)


# ==============================================================================
# IMPORTS NECESARIOS
# ==============================================================================

from django.db import transaction
from rest_framework import status