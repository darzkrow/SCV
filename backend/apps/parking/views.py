"""
Vistas para el módulo de Estacionamiento (Parking) - MVP v1.0.
Implementa CRUD básico para Estacionamiento con campos de texto libre.
La versión completa con PuestoEstacionamiento, ZonaEstacionamiento, Croquis, Reservas
está planificada para v1.5 (F-03).
"""
import logging
from django.db import transaction
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.viewsets import ViewSet
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import JSONParser

from .models import Estacionamiento
from .serializers import EstacionamientoSerializer
from apps.visitors.models import Visita
from apps.badges.models import Carnet
from apps.core.audit import log_audit, AuditAction, AuditEntity

logger = logging.getLogger('scgv.parking')
perf_logger = logging.getLogger('scgv.performance')


from rest_framework.viewsets import ViewSet
class EstacionamientoViewSet(ViewSet):
    """
    ViewSet para CRUD de Estacionamiento (MVP v1.0 - texto libre).
    
    Endpoints:
    - GET    /api/sedes/{sede_id}/parking/           -> list (con filtros estado, placa)
    - POST   /api/sedes/{sede_id}/parking/           -> create (check-in vehicular)
    - GET    /api/sedes/{sede_id}/parking/{id}/      -> retrieve
    - PATCH  /api/sedes/{sede_id}/parking/{id}/      -> partial_update (liberar puesto)
    - DELETE /api/sedes/{sede_id}/parking/{id}/      -> destroy (solo si LIBERADO)
    """
    
    def list(self, request, sede_id=None):
        """Lista estacionamientos con filtros opcionales."""
        queryset = Estacionamiento.objects.filter(sede_id=sede_id).select_related(
            'visita', 'visita__visitante', 'visita__carnet'
        ).order_by('-hora_ingreso')
        
        # Filtros
        estado = request.query_params.get('estado')
        if estado:
            queryset = queryset.filter(estado=estado)
        
        placa = request.query_params.get('placa')
        if placa:
            queryset = queryset.filter(placa__icontains=placa.upper())
        
        serializer = EstacionamientoSerializer(queryset, many=True)
        return Response({"data": serializer.data})
    
    def create(self, request, sede_id=None):
        """
        Crea un registro de estacionamiento (check-in vehicular).
        Requiere: visita_id, placa, zona, plaza_numero, opcional: marca_modelo, color, nivel.
        """
        serializer = EstacionamientoSerializer(data=request.data)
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
        
        data = serializer.validated_data
        visita_id = data.pop('visita_id', None)
        carnet_id = data.pop('carnet_id', None)
        
        if not visita_id:
            return Response({
                "error": {"code": "MISSING_VISITA", "message": "Se requiere visita_id.", "details": []}
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            with transaction.atomic():
                # Validar visita
                visita = Visita.objects.select_related('carnet').get(id=visita_id, sede_id=sede_id)
                
                if visita.estado != 'EN_INSTALACIONES':
                    return Response({
                        "error": {
                            "code": "INVALID_STATE",
                            "message": f"La visita debe estar EN_INSTALACIONES. Estado actual: {visita.get_estado_display()}",
                            "details": []
                        }
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                if visita.tipo_ingreso != 'VEHICULAR':
                    return Response({
                        "error": {
                            "code": "NOT_VEHICULAR",
                            "message": "La visita no es de tipo vehicular.",
                            "details": []
                        }
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                # Validar/obtener carnet
                if carnet_id:
                    carnet = Carnet.objects.get(id=carnet_id, sede_id=sede_id, estado='DISPONIBLE', activo=True)
                else:
                    carnet = visita.carnet
                    if not carnet or carnet.estado != 'DISPONIBLE':
                        return Response({
                            "error": {
                                "code": "NO_CARNET",
                                "message": "No hay carnet disponible para esta visita.",
                                "details": []
                            }
                        }, status=status.HTTP_400_BAD_REQUEST)
                
                # Verificar que no exista ya un estacionamiento para esta visita
                if hasattr(visita, 'estacionamiento') and visita.estacionamiento.estado == 'OCUPADO':
                    return Response({
                        "error": {
                            "code": "ALREADY_PARKED",
                            "message": "Esta visita ya tiene un estacionamiento activo.",
                            "details": []
                        }
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                # Normalizar placa
                placa = data['placa'].upper().replace(' ', '').replace('-', '')
                
                # Crear estacionamiento
                estacionamiento = Estacionamiento.objects.create(
                    sede_id=sede_id,
                    visita=visita,
                    placa=placa,
                    marca_modelo=data.get('marca_modelo', ''),
                    color=data.get('color', ''),
                    zona=data['zona'],
                    nivel=data.get('nivel', ''),
                    plaza_numero=data['plaza_numero'],
                    estado='OCUPADO',
                )
                
                # Actualizar carnet
                carnet.estado = 'ASIGNADO'
                carnet.save(update_fields=['estado', 'actualizado_en'])
                
                # Programar alerta de carnet
                from apps.visitors.views import programar_alerta_carnet
                programar_alerta_carnet(visita, carnet)
                
                # Auditoría
                log_audit(
                    request,
                    action=AuditAction.CHECK_IN,
                    entidad=AuditEntity.CONFIGURACION,
                    entidad_id=estacionamiento.id,
                    datos_nuevos={
                        'tipo': 'parking_checkin',
                        'placa': placa,
                        'zona': data['zona'],
                        'plaza_numero': data['plaza_numero'],
                        'visita': visita.codigo_visita,
                    }
                )
                
                # Respuesta
                response_serializer = EstacionamientoSerializer(estacionamiento)
                return Response({"data": response_serializer.data}, status=status.HTTP_201_CREATED)
                
        except Visita.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Visita no encontrada en esta sede.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        except Carnet.DoesNotExist:
            return Response({
                "error": {"code": "CARNET_NOT_AVAILABLE", "message": "Carnet no disponible.", "details": []}
            }, status=status.HTTP_409_CONFLICT)
        except Exception as e:
            logger.exception(f"Error creando estacionamiento: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al crear el estacionamiento.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def retrieve(self, request, sede_id=None, pk=None):
        """Obtiene detalle de un estacionamiento."""
        try:
            estacionamiento = Estacionamiento.objects.select_related(
                'visita', 'visita__visitante', 'visita__carnet'
            ).get(id=pk, sede_id=sede_id)
        except Estacionamiento.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Estacionamiento no encontrado.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = EstacionamientoSerializer(estacionamiento)
        return Response({"data": serializer.data})
    
    def partial_update(self, request, sede_id=None, pk=None):
        """
        Libera un puesto de estacionamiento (check-out vehicular).
        Requiere: estado_carnet (DEVUELTO|EXTRAVIADO|RETENIDO|DAÑADO)
        Opcional: observaciones_seguridad
        """
        try:
            estacionamiento = Estacionamiento.objects.select_related(
                'visita', 'visita__carnet', 'visita__visitante'
            ).get(id=pk, sede_id=sede_id)
        except Estacionamiento.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Estacionamiento no encontrado.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        if estacionamiento.estado != 'OCUPADO':
            return Response({
                "error": {
                    "code": "INVALID_STATE",
                    "message": f"Solo se puede liberar un estacionamiento OCUPADO. Estado actual: {estacionamiento.get_estado_display()}",
                    "details": []
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        
        estado_carnet = request.data.get('estado_carnet')
        if not estado_carnet or estado_carnet not in ['DEVUELTO', 'EXTRAVIADO', 'RETENIDO', 'DAÑADO']:
            return Response({
                "error": {
                    "code": "INVALID_CARNET_STATE",
                    "message": "estado_carnet es requerido y debe ser: DEVUELTO, EXTRAVIADO, RETENIDO o DAÑADO.",
                    "details": []
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        
        observaciones = request.data.get('observaciones_seguridad', '')
        
        try:
            with transaction.atomic():
                visita = estacionamiento.visita
                carnet = visita.carnet
                now = timezone.now()
                
                # Actualizar carnet
                if carnet:
                    if estado_carnet == 'DEVUELTO':
                        carnet.estado = 'DISPONIBLE'
                    else:
                        carnet.estado = estado_carnet
                    carnet.save(update_fields=['estado', 'actualizado_en'])
                    
                    # Cancelar alerta de carnet
                    from apps.visitors.views import cancelar_alerta_carnet
                    cancelar_alerta_carnet(visita)
                    
                    # Crear incidente si no fue devuelto
                    if estado_carnet != 'DEVUELTO':
                        from apps.audit.models import Incidente
                        severidad_map = {
                            'EXTRAVIADO': 'ALTA',
                            'RETENIDO': 'ALTA',
                            'DAÑADO': 'MEDIA',
                        }
                        Incidente.objects.create(
                            sede=visita.sede,
                            visita=visita,
                            descripcion=observaciones or f"Carnet reportado como {estado_carnet}",
                            severidad=severidad_map.get(estado_carnet, 'MEDIA'),
                            reportado_por=request.user if request.user.is_authenticated else None,
                        )
                
                # Liberar estacionamiento
                datos_anteriores = {
                    'estado': estacionamiento.estado,
                    'hora_liberacion': estacionamiento.hora_liberacion,
                }
                
                estacionamiento.estado = 'LIBERADO'
                estacionamiento.hora_liberacion = now
                estacionamiento.save(update_fields=['estado', 'hora_liberacion', 'actualizado_en'])
                
                # Actualizar visita si está en instalaciones
                if visita.estado == 'EN_INSTALACIONES':
                    visita.estado = 'FINALIZADA'
                    visita.hora_salida = now
                    visita.hora_devolucion_carnet = now
                    visita.cerrado_por = request.user if request.user.is_authenticated else None
                    if observaciones:
                        visita.observaciones_seguridad = observaciones
                    visita.save(update_fields=[
                        'estado', 'hora_salida', 'hora_devolucion_carnet', 'cerrado_por',
                        'observaciones_seguridad', 'actualizado_en'
                    ])
                
                # Auditoría
                log_audit(
                    request,
                    action=AuditAction.CHECK_OUT,
                    entidad=AuditEntity.CONFIGURACION,
                    entidad_id=estacionamiento.id,
                    datos_anteriores=datos_anteriores,
                    datos_nuevos={
                        'estado': 'LIBERADO',
                        'hora_liberacion': now.isoformat(),
                        'carnet_estado_final': estado_carnet,
                    }
                )
                
                # Respuesta
                response_serializer = EstacionamientoSerializer(estacionamiento)
                return Response({"data": response_serializer.data}, status=status.HTTP_200_OK)
                
        except Exception as e:
            logger.exception(f"Error liberando estacionamiento: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al liberar el estacionamiento.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def destroy(self, request, sede_id=None, pk=None):
        """Elimina un registro de estacionamiento (solo si está LIBERADO)."""
        try:
            estacionamiento = Estacionamiento.objects.get(id=pk, sede_id=sede_id)
        except Estacionamiento.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Estacionamiento no encontrado.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        if estacionamiento.estado != 'LIBERADO':
            return Response({
                "error": {
                    "code": "INVALID_STATE",
                    "message": f"Solo se pueden eliminar estacionamientos LIBERADOS. Estado actual: {estacionamiento.get_estado_display()}",
                    "details": []
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            with transaction.atomic():
                log_audit(
                    request,
                    action=AuditAction.CONFIG_CHANGE,
                    entidad=AuditEntity.CONFIGURACION,
                    entidad_id=estacionamiento.id,
                    datos_anteriores={'placa': estacionamiento.placa, 'estado': estacionamiento.estado},
                )
                
                estacionamiento.delete()
                return Response(status=status.HTTP_204_NO_CONTENT)
                
        except Exception as e:
            logger.exception(f"Error eliminando estacionamiento: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al eliminar el estacionamiento.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class EstacionamientosActivosView(APIView):
    """
    GET /api/sedes/{sede_id}/parking/activos/
    
    Lista vehículos actualmente en el estacionamiento (estado OCUPADO).
    Incluye tiempo de permanencia calculado.
    """
    
    def get(self, request, sede_id):
        from django.utils import timezone
        
        now = timezone.now()
        queryset = Estacionamiento.objects.filter(
            sede_id=sede_id, estado='OCUPADO'
        ).select_related('visita', 'visita__visitante', 'visita__carnet').order_by('hora_ingreso')
        
        items = []
        for est in queryset:
            tiempo_transcurrido = now - est.hora_ingreso
            horas = int(tiempo_transcurrido.total_seconds() // 3600)
            minutos = int((tiempo_transcurrido.total_seconds() % 3600) // 60)
            tiempo_str = f"{horas}h {minutos}m" if horas > 0 else f"{minutos}m"
            
            items.append({
                'id': str(est.id),
                'placa': est.placa,
                'marca_modelo': est.marca_modelo,
                'color': est.color,
                'zona': est.zona,
                'nivel': est.nivel,
                'plaza_numero': est.plaza_numero,
                'hora_ingreso': est.hora_ingreso.isoformat(),
                'tiempo_transcurrido': tiempo_str,
                'tiempo_minutos': int(tiempo_transcurrido.total_seconds() // 60),
                'visita': {
                    'id': str(est.visita.id),
                    'codigo': est.visita.codigo_visita,
                    'visitante_nombre': est.visita.visitante.nombre_completo,
                    'visitante_dni': est.visita.visitante.dni,
                    'carnet': est.visita.carnet.numero if est.visita.carnet else None,
                }
            })
        
        return Response({"data": items, "total": len(items)})


import time
from django.utils import timezone
from django.db import transaction
from rest_framework import status