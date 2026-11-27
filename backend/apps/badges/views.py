"""
Vistas para el módulo de Carnets (Badges).
Implementa CRUD completo + lista de disponibles.
"""
import logging
from django.db import transaction
from rest_framework.views import APIView
from rest_framework.viewsets import ViewSet
from rest_framework.response import Response
from rest_framework import status

from .models import Carnet
from .serializers import CarnetSerializer, CarnetLoteSerializer
from apps.audit.models import Auditoria
from apps.visitors.models import Visita
from apps.core.metrics import update_carnets_disponibles

logger = logging.getLogger('scgv.badges')
perf_logger = logging.getLogger('scgv.performance')


def get_client_ip(request):
    """Obtiene la IP real del cliente."""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def registrar_auditoria(request, accion, entidad, entidad_id, datos_anteriores=None, datos_nuevos=None):
    """Registra una entrada en la bitácora de auditoría."""
    user = request.user if request.user.is_authenticated else None
    username = user.username if user else 'anonymous'
    rol = ''
    if user and hasattr(user, 'sedes_asignadas'):
        sede_id = getattr(request, 'sede_id', None)
        if sede_id:
            usuario_sede = user.sedes_asignadas.filter(sede_id=sede_id).first()
            if usuario_sede:
                rol = usuario_sede.rol
    elif user:
        rol = user.rol_global

    Auditoria.objects.create(
        sede_id=getattr(request, 'sede_id', None),
        usuario=user,
        username=username,
        rol=rol,
        accion=accion,
        entidad=entidad,
        entidad_id=str(entidad_id),
        ip_origen=get_client_ip(request),
        user_agent=request.META.get('HTTP_USER_AGENT', ''),
        datos_anteriores=datos_anteriores,
        datos_nuevos=datos_nuevos,
    )


class CarnetViewSet(ViewSet):
    """
    ViewSet para CRUD de Carnets por sede.
    
    Endpoints:
    - GET    /api/sedes/{sede_id}/carnets/           -> list (con filtros estado, activo)
    - POST   /api/sedes/{sede_id}/carnets/           -> create (single o lote con ?lote=true)
    - PATCH  /api/sedes/{sede_id}/carnets/{id}/      -> partial_update (estado, activo)
    - DELETE /api/sedes/{sede_id}/carnets/{id}/      -> destroy (solo si DISPONIBLE)
    - GET    /api/sedes/{sede_id}/carnets/disponibles/ -> disponibles (existente)
    """
    
    def list(self, request, sede_id=None):
        """Lista carnets con filtros opcionales: estado, activo."""
        queryset = Carnet.objects.filter(sede_id=sede_id).order_by('numero')
        
        # Filtros
        estado = request.query_params.get('estado')
        if estado:
            queryset = queryset.filter(estado=estado)
        
        activo = request.query_params.get('activo')
        if activo is not None:
            queryset = queryset.filter(activo=activo.lower() == 'true')
        
        serializer = CarnetSerializer(queryset, many=True)
        return Response({"data": serializer.data})
    
    def create(self, request, sede_id=None):
        """Crea un carnet individual o en lote (query param ?lote=true)."""
        es_lote = request.query_params.get('lote', '').lower() == 'true'
        
        if es_lote:
            return self._crear_lote(request, sede_id)
        else:
            return self._crear_individual(request, sede_id)
    
    def _crear_individual(self, request, sede_id):
        """Crea un solo carnet."""
        serializer = CarnetSerializer(data=request.data)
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
                # Verificar unicidad de número en la sede
                numero = serializer.validated_data['numero']
                if Carnet.objects.filter(sede_id=sede_id, numero=numero).exists():
                    return Response({
                        "error": {
                            "code": "DUPLICATE_NUMERO",
                            "message": f"Ya existe un carnet con el número '{numero}' en esta sede.",
                            "details": []
                        }
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                carnet = Carnet.objects.create(
                    sede_id=sede_id,
                    numero=numero,
                    estado=serializer.validated_data.get('estado', 'DISPONIBLE'),
                    activo=serializer.validated_data.get('activo', True),
                )
                
                # Auditoría
                registrar_auditoria(
                    request,
                    accion='CREATE',
                    entidad='Carnet',
                    entidad_id=carnet.id,
                    datos_nuevos={
                        'numero': carnet.numero,
                        'estado': carnet.estado,
                        'activo': carnet.activo,
                    }
                )
                
                # Métricas: actualizar carnets disponibles
                update_carnets_disponibles(sede_id, Carnet.objects.filter(sede_id=sede_id, estado='DISPONIBLE', activo=True).count())
                
                response_serializer = CarnetSerializer(carnet)
                return Response({"data": response_serializer.data}, status=status.HTTP_201_CREATED)
                
        except Exception as e:
            logger.exception(f"Error creando carnet individual: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al crear el carnet.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def _crear_lote(self, request, sede_id):
        """Crea múltiples carnets en lote."""
        serializer = CarnetLoteSerializer(data=request.data)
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
        inicio = data['inicio']
        cantidad = data['cantidad']
        prefijo = data.get('prefijo', '')
        
        try:
            with transaction.atomic():
                # Verificar que no haya colisiones con números existentes
                numeros_nuevos = [f"{prefijo}{inicio + i}" for i in range(cantidad)]
                existentes = set(
                    Carnet.objects.filter(sede_id=sede_id, numero__in=numeros_nuevos)
                    .values_list('numero', flat=True)
                )
                
                if existentes:
                    return Response({
                        "error": {
                            "code": "DUPLICATE_NUMERO_LOTE",
                            "message": f"Los siguientes números ya existen en esta sede: {', '.join(sorted(existentes))}",
                            "details": [{"field": "inicio", "issue": [f"Colisión con números existentes: {', '.join(sorted(existentes))}"]}]
                        }
                    }, status=status.HTTP_400_BAD_REQUEST)
                
                # Crear carnets en bulk
                carnets = [
                    Carnet(
                        sede_id=sede_id,
                        numero=num,
                        estado='DISPONIBLE',
                        activo=True,
                    )
                    for num in numeros_nuevos
                ]
                Carnet.objects.bulk_create(carnets)
                
                # Auditoría (un registro por lote)
                registrar_auditoria(
                    request,
                    accion='CREATE_BATCH',
                    entidad='Carnet',
                    entidad_id=f"batch-{inicio}-{inicio+cantidad-1}",
                    datos_nuevos={
                        'cantidad': cantidad,
                        'inicio': inicio,
                        'prefijo': prefijo,
                        'numeros': numeros_nuevos,
                    }
                )
                
                # Métricas: actualizar carnets disponibles
                update_carnets_disponibles(sede_id, Carnet.objects.filter(sede_id=sede_id, estado='DISPONIBLE', activo=True).count())
                
                # Retornar lista creada
                carnets_creados = Carnet.objects.filter(sede_id=sede_id, numero__in=numeros_nuevos).order_by('numero')
                response_serializer = CarnetSerializer(carnets_creados, many=True)
                return Response({"data": response_serializer.data}, status=status.HTTP_201_CREATED)
                
        except Exception as e:
            logger.exception(f"Error creando lote de carnets: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al crear el lote de carnets.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def partial_update(self, request, sede_id=None, pk=None):
        """Actualiza parcialmente un carnet (estado, activo)."""
        try:
            carnet = Carnet.objects.get(id=pk, sede_id=sede_id)
        except Carnet.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Carnet no encontrado.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Solo permitir actualizar estado y activo
        campos_permitidos = {'estado', 'activo'}
        datos_entrada = {k: v for k, v in request.data.items() if k in campos_permitidos}
        
        if not datos_entrada:
            return Response({
                "error": {
                    "code": "NO_VALID_FIELDS",
                    "message": "Solo se pueden actualizar los campos: estado, activo.",
                    "details": []
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        
        datos_anteriores = {
            'estado': carnet.estado,
            'activo': carnet.activo,
        }
        
        try:
            with transaction.atomic():
                # Validaciones de transición de estado
                nuevo_estado = datos_entrada.get('estado')
                if nuevo_estado and nuevo_estado != carnet.estado:
                    # No permitir cambiar de ASIGNADO a otro estado manualmente (solo via check-in/out)
                    if carnet.estado == 'ASIGNADO' and nuevo_estado != 'ASIGNADO':
                        # Verificar si tiene visita activa
                        visita_activa = Visita.objects.filter(carnet=carnet, estado='EN_INSTALACIONES').exists()
                        if visita_activa:
                            return Response({
                                "error": {
                                    "code": "INVALID_STATE_TRANSITION",
                                    "message": "No se puede cambiar el estado de un carnet ASIGNADO a una visita activa. Use check-out.",
                                    "details": []
                                }
                            }, status=status.HTTP_400_BAD_REQUEST)
                
                for campo, valor in datos_entrada.items():
                    setattr(carnet, campo, valor)
                carnet.save(update_fields=list(datos_entrada.keys()) + ['actualizado_en'])
                
                # Auditoría
                registrar_auditoria(
                    request,
                    accion='UPDATE',
                    entidad='Carnet',
                    entidad_id=carnet.id,
                    datos_anteriores=datos_anteriores,
                    datos_nuevos={
                        'estado': carnet.estado,
                        'activo': carnet.activo,
                    }
                )
                
                # Métricas: actualizar carnets disponibles
                update_carnets_disponibles(sede_id, Carnet.objects.filter(sede_id=sede_id, estado='DISPONIBLE', activo=True).count())
                
                response_serializer = CarnetSerializer(carnet)
                return Response({"data": response_serializer.data}, status=status.HTTP_200_OK)
                
        except Exception as e:
            logger.exception(f"Error actualizando carnet: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al actualizar el carnet.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def destroy(self, request, sede_id=None, pk=None):
        """Elimina un carnet solo si está DISPONIBLE."""
        try:
            carnet = Carnet.objects.get(id=pk, sede_id=sede_id)
        except Carnet.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Carnet no encontrado.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        if carnet.estado != 'DISPONIBLE':
            return Response({
                "error": {
                    "code": "INVALID_STATE",
                    "message": f"Solo se pueden eliminar carnets en estado DISPONIBLE. Estado actual: {carnet.get_estado_display()}",
                    "details": []
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Verificar que no tenga visitas históricas (opcional: permitir solo si no tiene historial)
        tiene_visitas = Visita.objects.filter(carnet=carnet).exists()
        if tiene_visitas:
            return Response({
                "error": {
                    "code": "HAS_HISTORY",
                    "message": "No se puede eliminar un carnet que tiene historial de visitas. Desactívelo en su lugar (activo=false).",
                    "details": []
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        
        datos_anteriores = {
            'numero': carnet.numero,
            'estado': carnet.estado,
            'activo': carnet.activo,
        }
        
        try:
            with transaction.atomic():
                carnet.delete()
                
                # Auditoría
                registrar_auditoria(
                    request,
                    accion='DELETE',
                    entidad='Carnet',
                    entidad_id=pk,
                    datos_anteriores=datos_anteriores,
                )
                
                # Métricas: actualizar carnets disponibles
                update_carnets_disponibles(sede_id, Carnet.objects.filter(sede_id=sede_id, estado='DISPONIBLE', activo=True).count())
                
                return Response(status=status.HTTP_204_NO_CONTENT)
                
        except Exception as e:
            logger.exception(f"Error eliminando carnet: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al eliminar el carnet.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class CarnetsDisponiblesView(APIView):
    """GET /api/sedes/{sede_id}/carnets/disponibles/ - Carnets disponibles para asignación."""
    
    def get(self, request, sede_id):
        carnets = Carnet.objects.filter(sede_id=sede_id, estado='DISPONIBLE', activo=True).order_by('numero')
        serializer = CarnetSerializer(carnets, many=True)
        return Response({"data": serializer.data})