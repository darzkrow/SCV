"""
Vistas para el módulo de Alertas WhatsApp.
Incluye endpoints internos (Rust Worker) y endpoints públicos (UI).
"""
import logging
from django.db import transaction
from django.http import JsonResponse
from django.views import View
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from django.db.models import Q
from rest_framework.views import APIView
from rest_framework.viewsets import ViewSet
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import JSONParser
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated

from .models import AlertaWhatsApp
from apps.visitors.models import Visita
from apps.badges.models import Carnet
from apps.tenants.models import Sede, ConfiguracionSede
from apps.core.audit import log_audit, AuditAction, AuditEntity
from apps.core.permissions import HasSedePermission

logger = logging.getLogger('scgv.alerts')


# ==============================================================================
# ENDPOINTS INTERNOS (Rust Worker) - Sin autenticación, solo red interna
# ==============================================================================

@method_decorator(csrf_exempt, name='dispatch')
class AlertaVerifyView(View):
    """
    Endpoint interno para verificación de alertas por el worker de Rust.
    
    GET /api/internal/alertas/{alerta_id}/verify/
    
    No requiere autenticación (solo red interna).
    Retorna: { "carnet_devuelto": bool, "visita_estado": "string", "carnet_estado": "string" }
    """
    
    def get(self, request, alerta_id):
        try:
            # La alerta_id corresponde al ID de la Visita
            visita = Visita.objects.select_related('carnet').get(codigo_visita=alerta_id)
        except Visita.DoesNotExist:
            return JsonResponse(
                {'error': 'Visita no encontrada'},
                status=404
            )
        
        # Verificar si el carnet fue devuelto
        carnet_devuelto = False
        carnet_estado = 'SIN_CARNET'
        
        if visita.carnet:
            carnet_estado = visita.carnet.estado
            # El carnet se considera devuelto si está en estado DISPONIBLE
            carnet_devuelto = visita.carnet.estado == Carnet.ESTADOS[0][0]  # 'DISPONIBLE'
        
        visita_estado = visita.estado
        
        # La alerta ya no es necesaria si:
        # 1. La visita ya no está EN_INSTALACIONES (salió, fue cancelada, expiró, etc.)
        # 2. El carnet ya está DISPONIBLE (devuelto)
        requires_alert = (visita_estado == 'EN_INSTALACIONES' and not carnet_devuelto)
        
        return JsonResponse({
            'carnet_devuelto': carnet_devuelto,
            'visita_estado': visita_estado,
            'carnet_estado': carnet_estado,
            'requires_alert': requires_alert,
        })


@method_decorator(csrf_exempt, name='dispatch')
class SedesActivasView(View):
    """
    Endpoint interno para obtener sedes activas con configuración.
    
    GET /api/internal/sedes/activas/
    """
    
    def get(self, request):
        sedes = Sede.objects.filter(activo=True).values('id', 'nombre', 'codigo', 'timezone')
        
        result = []
        for sede in sedes:
            # Obtener tiempo de gracia de configuración
            tiempo_gracia = 30
            config = ConfiguracionSede.objects.filter(
                sede_id=sede['id'], clave='TIEMPO_GRACIA_CARNET_MINUTOS'
            ).first()
            if config and isinstance(config.valor, dict) and 'minutos' in config.valor:
                tiempo_gracia = int(config.valor['minutos'])
            elif config and isinstance(config.valor, (int, str)):
                tiempo_gracia = int(config.valor)
            
            # Obtener config WhatsApp
            whatsapp_config = {'phone_id': '', 'access_token': '', 'api_version': 'v18.0'}
            wa_config = ConfiguracionSede.objects.filter(
                sede_id=sede['id'], clave__in=['WHATSAPP_PHONE_ID', 'WHATSAPP_ACCESS_TOKEN']
            )
            for c in wa_config:
                if c.clave == 'WHATSAPP_PHONE_ID' and isinstance(c.valor, str):
                    whatsapp_config['phone_id'] = c.valor
                elif c.clave == 'WHATSAPP_ACCESS_TOKEN' and isinstance(c.valor, str):
                    whatsapp_config['access_token'] = c.valor
            
            result.append({
                'id': str(sede['id']),
                'nombre': sede['nombre'],
                'codigo': sede['codigo'],
                'zona_horaria': sede['timezone'],
                'tiempo_gracia_minutos': tiempo_gracia,
                'whatsapp': whatsapp_config,
                'activo': True,
            })
        
        return JsonResponse({'sedes': result})


@method_decorator(csrf_exempt, name='dispatch')
class SedeConfigView(View):
    """
    Endpoint interno para obtener configuración de una sede específica.
    
    GET /api/internal/sedes/{sede_id}/config/
    """
    
    def get(self, request, sede_id):
        try:
            sede = Sede.objects.get(id=sede_id, activo=True)
        except Sede.DoesNotExist:
            return JsonResponse(
                {'error': 'Sede no encontrada'},
                status=404
            )
        
        # Obtener tiempo de gracia de configuración
        tiempo_gracia = 30
        config = ConfiguracionSede.objects.filter(
            sede_id=sede_id, clave='TIEMPO_GRACIA_CARNET_MINUTOS'
        ).first()
        if config and isinstance(config.valor, dict) and 'minutos' in config.valor:
            tiempo_gracia = int(config.valor['minutos'])
        elif config and isinstance(config.valor, (int, str)):
            tiempo_gracia = int(config.valor)
        
        # Obtener config WhatsApp
        whatsapp_config = {'phone_id': '', 'access_token': '', 'api_version': 'v18.0'}
        wa_configs = ConfiguracionSede.objects.filter(
            sede_id=sede_id, clave__in=['WHATSAPP_PHONE_ID', 'WHATSAPP_ACCESS_TOKEN']
        )
        for c in wa_configs:
            if c.clave == 'WHATSAPP_PHONE_ID' and isinstance(c.valor, str):
                whatsapp_config['phone_id'] = c.valor
            elif c.clave == 'WHATSAPP_ACCESS_TOKEN' and isinstance(c.valor, str):
                whatsapp_config['access_token'] = c.valor
        
        return JsonResponse({
            'id': str(sede.id),
            'nombre': sede.nombre,
            'codigo': sede.codigo,
            'zona_horaria': sede.timezone,
            'tiempo_gracia_minutos': tiempo_gracia,
            'whatsapp': whatsapp_config,
            'activo': sede.activa,
        })


@method_decorator(csrf_exempt, name='dispatch')
class InternalHealthView(View):
    """
    Endpoint de health check interno.
    
    GET /api/internal/health/
    """
    
    def get(self, request):
        return JsonResponse({
            'status': 'healthy',
            'timestamp': timezone.now().isoformat(),
        })


# ==============================================================================
# ENDPOINTS PÚBLICOS (UI) - Con autenticación JWT y RBAC
# ==============================================================================

from rest_framework.viewsets import ViewSet
class AlertaWhatsAppViewSet(ViewSet):
    """
    ViewSet para gestión de Alertas WhatsApp desde la UI.
    
    Endpoints:
    - GET    /api/sedes/{sede_id}/alertas/           -> list (filtros: estado, fecha)
    - GET    /api/sedes/{sede_id}/alertas/{id}/      -> retrieve
    - PATCH  /api/sedes/{sede_id}/alertas/{id}/      -> partial_update (resolver manual)
    - GET    /api/sedes/{sede_id}/alertas/activas/   -> list solo activas
    """
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {
        'list': ['alertas.ver'],
        'retrieve': ['alertas.ver'],
        'activas': ['alertas.ver'],
        'partial_update': ['alertas.resolver'],
    }
    
    def get_queryset(self, request, sede_id):
        if request.user.rol_global == 'super_admin':
            return AlertaWhatsApp.objects.all()
        return AlertaWhatsApp.objects.filter(sede_id=sede_id)
    
    def list(self, request, sede_id=None):
        """Lista alertas con filtros."""
        queryset = self.get_queryset(request, sede_id).select_related(
            'visita', 'visita__visitante', 'carnet'
        ).order_by('-programada_para')
        
        # Filtros
        estado = request.query_params.get('estado')
        if estado:
            queryset = queryset.filter(estado=estado)
        
        fecha_inicio = request.query_params.get('fecha_inicio')
        if fecha_inicio:
            queryset = queryset.filter(programada_para__gte=fecha_inicio)
        
        fecha_fin = request.query_params.get('fecha_fin')
        if fecha_fin:
            queryset = queryset.filter(programada_para__lte=fecha_fin)
        
        visita_id = request.query_params.get('visita_id')
        if visita_id:
            queryset = queryset.filter(visita_id=visita_id)
        
        # Solo activas (para dashboard)
        solo_activas = request.query_params.get('solo_activas')
        if solo_activas and solo_activas.lower() == 'true':
            queryset = queryset.filter(
                estado__in=['PROGRAMADA', 'ENVIADA', 'FALLIDA'],
                programada_para__lte=timezone.now()
            ).exclude(estado='CANCELADA')
        
        # Paginación
        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size
        
        total = queryset.count()
        items = queryset[start:end]
        
        serializer = AlertaWhatsAppSerializer(items, many=True)
        
        return Response({
            "data": serializer.data,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": (total + page_size - 1) // page_size,
            }
        })
    
    def retrieve(self, request, sede_id=None, pk=None):
        """Obtiene detalle de una alerta."""
        try:
            alerta = self.get_queryset(request, sede_id).select_related(
                'visita', 'visita__visitante', 'carnet'
            ).get(id=pk)
        except AlertaWhatsApp.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Alerta no encontrada.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = AlertaWhatsAppSerializer(alerta)
        return Response({"data": serializer.data})
    
    def partial_update(self, request, sede_id=None, pk=None):
        """
        Resuelve manualmente una alerta (rol: seguridad, admin_sede, super_admin).
        Body: { "estado": "RESUELTA_MANUAL", "observaciones": "..." }
        """
        # Verificar permisos
        allowed_roles = ['seguridad', 'admin_sede', 'super_admin']
        user_role = request.user.rol_global
        if user_role not in allowed_roles:
            if hasattr(request.user, 'sedes_asignadas'):
                usuario_sede = request.user.sedes_asignadas.filter(sede_id=sede_id).first()
                if not usuario_sede or usuario_sede.rol not in allowed_roles:
                    return Response({
                        "error": {"code": "FORBIDDEN", "message": "Rol no autorizado para resolver alertas.", "details": []}
                    }, status=status.HTTP_403_FORBIDDEN)
            else:
                return Response({
                    "error": {"code": "FORBIDDEN", "message": "Rol no autorizado para resolver alertas.", "details": []}
                }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            alerta = self.get_queryset(request, sede_id).get(id=pk)
        except AlertaWhatsApp.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Alerta no encontrada.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        nuevo_estado = request.data.get('estado')
        if not nuevo_estado or nuevo_estado not in ['RESUELTA_MANUAL', 'CANCELADA']:
            return Response({
                "error": {
                    "code": "INVALID_STATE",
                    "message": "Estado inválido. Use: RESUELTA_MANUAL o CANCELADA.",
                    "details": []
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        
        observaciones = request.data.get('observaciones', '')
        
        try:
            with transaction.atomic():
                datos_anteriores = {'estado': alerta.estado}
                
                alerta.estado = nuevo_estado
                alerta.resuelta_en = timezone.now()
                alerta.ultimo_error = observaciones
                alerta.save(update_fields=['estado', 'resuelta_en', 'ultimo_error', 'actualizado_en'])
                
                # Si se resuelve manualmente, cancelar alertas pendientes de la misma visita
                if nuevo_estado == 'RESUELTA_MANUAL':
                    AlertaWhatsApp.objects.filter(
                        visita=alerta.visita,
                        estado__in=['PROGRAMADA', 'ENVIADA', 'FALLIDA']
                    ).exclude(id=alerta.id).update(
                        estado='CANCELADA',
                        resuelta_en=timezone.now(),
                        actualizado_en=timezone.now()
                    )
                
                log_audit(
                    request,
                    action=AuditAction.ALERTA_RESOLVE,
                    entidad=AuditEntity.ALERTA,
                    entidad_id=alerta.id,
                    datos_anteriores=datos_anteriores,
                    datos_nuevos={
                        'estado': alerta.estado,
                        'resuelta_en': alerta.resuelta_en.isoformat(),
                        'observaciones': observaciones,
                    }
                )
                
                response_serializer = AlertaWhatsAppSerializer(alerta)
                return Response({"data": response_serializer.data}, status=status.HTTP_200_OK)
                
        except Exception as e:
            logger.exception(f"Error resolviendo alerta: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al resolver la alerta.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['get'], url_path='activas')
    def activas(self, request, sede_id=None):
        """Lista alertas que requieren atención (para dashboard)."""
        queryset = self.get_queryset(request, sede_id).filter(
            estado__in=['PROGRAMADA', 'ENVIADA', 'FALLIDA'],
            programada_para__lte=timezone.now()
        ).exclude(estado='CANCELADA').select_related(
            'visita', 'visita__visitante', 'carnet'
        ).order_by('programada_para')
        
        serializer = AlertaWhatsAppSerializer(queryset, many=True)
        return Response({"data": serializer.data, "total": queryset.count()})


from .serializers import AlertaWhatsAppSerializer


