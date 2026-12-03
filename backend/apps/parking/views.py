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
from rest_framework.permissions import IsAuthenticated

from .models import Estacionamiento, CroquisEstacionamiento, PuestoEstacionamiento
from .serializers import EstacionamientoSerializer, EstacionamientoCreateSerializer, EstacionamientoLiberarSerializer
from .services import sincronizar_puestos_croquis
from apps.tenants.models import Sede
from apps.visitors.models import Visita
from apps.badges.models import Carnet
from apps.core.audit import log_audit, AuditAction, AuditEntity
from apps.core.permissions import HasSedePermission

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
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {
        'list': ['parking.ver'],
        'retrieve': ['parking.ver'],
        'create': ['parking.ocupar'],
        'partial_update': ['parking.liberar'],
        'destroy': ['admin.config.editar'],
    }
    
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
        
        zona = request.query_params.get('zona')
        if zona:
            queryset = queryset.filter(zona=zona)
        
        serializer = EstacionamientoSerializer(queryset, many=True)
        return Response({"data": serializer.data})
    
    def create(self, request, sede_id=None):
        """
        Crea un registro de estacionamiento (check-in vehicular).
        Requiere: visita_id, placa, zona, plaza_numero, opcional: marca_modelo, color, nivel.
        """
        serializer = EstacionamientoCreateSerializer(data=request.data, context={'sede_id': sede_id})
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
        visita = data['visita']
        carnet = data['carnet']
        
        try:
            with transaction.atomic():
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
                estacionamiento = Estacionamiento.objects.select_for_update(of=('self',)).select_related(
                    'visita', 'visita__carnet', 'visita__visitante'
                ).get(id=pk, sede_id=sede_id)
                if estacionamiento.estado != 'OCUPADO':
                    return Response({
                        "error": {
                            "code": "INVALID_STATE",
                            "message": f"Solo se puede liberar un estacionamiento OCUPADO. Estado actual: {estacionamiento.get_estado_display()}",
                            "details": []
                        }
                    }, status=status.HTTP_400_BAD_REQUEST)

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
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'get': ['parking.ver']}
    
    def get(self, request, sede_id):
        import logging
        logger = logging.getLogger(__name__)
        
        from django.utils import timezone
        
        now = timezone.now()
        queryset = Estacionamiento.objects.filter(
            sede_id=sede_id, estado='OCUPADO'
        ).select_related('visita', 'visita__visitante', 'visita__carnet').order_by('hora_ingreso')
        
        logger.info(f"EstacionamientosActivosView: sede_id={sede_id}, queryset count={queryset.count()}")
        
        items = []
        for est in queryset:
            try:
                tiempo_transcurrido = now - est.hora_ingreso
                horas = int(tiempo_transcurrido.total_seconds() // 3600)
                minutos = int((tiempo_transcurrido.total_seconds() % 3600) // 60)
                tiempo_str = f"{horas}h {minutos}m" if horas > 0 else f"{minutos}m"
                
                visita = est.visita
                visitante = getattr(visita, 'visitante', None) if visita else None
                carnet = getattr(visita, 'carnet', None) if visita else None
                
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
                        'id': str(visita.id) if visita else None,
                        'codigo': visita.codigo_visita if visita else None,
                        'visitante_nombre': getattr(visitante, 'nombre_completo', None) if visitante else None,
                        'visitante_dni': getattr(visitante, 'dni', None) if visitante else None,
                        'carnet': getattr(carnet, 'numero', None) if carnet else None,
                    }
                })
            except Exception as e:
                logger.exception(f"Error processing estacionamiento {est.id}: {e}")
                raise
        
        logger.info(f"EstacionamientosActivosView: returning {len(items)} items")
        return Response({"data": items, "total": len(items)})


class CroquisSedeView(APIView):
    """
    GET/PUT /api/sedes/{sede_id}/estacionamiento/croquis/
    Persiste y consulta el croquis vectorial (JSON) estrictamente vinculado a la Sede/Sucursal.
    Al guardar, sincroniza ZonaEstacionamiento y PuestoEstacionamiento de esa sede.
    """
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {
        'get': ['parking.ver'],
        'put': ['parking.ver'],
    }

    def get(self, request, sede_id):
        sede = Sede.objects.filter(id=sede_id).first()
        if not sede:
            return Response(
                {"error": {"code": "SEDE_NOT_FOUND", "message": "Sede o sucursal no encontrada."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        sub_id = request.query_params.get('sub_id')
        qs = CroquisEstacionamiento.objects.filter(sede=sede, activo=True).order_by('-es_principal', 'id')
        croquis = qs.filter(id=sub_id).first() if sub_id else qs.first()
        return Response({
            "data": {
                "id": croquis.id if croquis else None,
                "sede_id": str(sede.id),
                "sede_codigo": sede.codigo,
                "sede_nombre": sede.nombre,
                "nombre": croquis.nombre if croquis else 'Estacionamiento Principal',
                "tipo": croquis.tipo if croquis else 'SOTANO',
                "version": croquis.version if croquis else 0,
                "documento": croquis.documento if croquis else None,
                "actualizado_en": croquis.actualizado_en.isoformat() if croquis else None,
            }
        })

    def put(self, request, sede_id):
        sede = Sede.objects.filter(id=sede_id).first()
        if not sede:
            return Response(
                {"error": {"code": "SEDE_NOT_FOUND", "message": "No puede existir un estacionamiento sin sede o sucursal válida."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        documento = request.data.get('documento') if isinstance(request.data, dict) and 'documento' in request.data else request.data
        if not isinstance(documento, dict):
            return Response(
                {"error": {"code": "INVALID_CROQUIS", "message": "El documento del croquis debe ser un objeto JSON válido."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        sub_id = request.query_params.get('sub_id') or (request.data.get('sub_id') if isinstance(request.data, dict) else None)
        # Forzar anclaje geográfico del documento a la sede de la URL
        documento['sedeId'] = str(sede.id)

        try:
            with transaction.atomic():
                qs = CroquisEstacionamiento.objects.filter(sede=sede, activo=True).order_by('-es_principal', 'id')
                croquis = qs.filter(id=sub_id).first() if sub_id else qs.first()
                sync_res = sincronizar_puestos_croquis(sede, documento, croquis_id=croquis.id if croquis else None)
                if not croquis:
                    croquis = CroquisEstacionamiento.objects.create(
                        sede=sede,
                        nombre='Estacionamiento Principal',
                        tipo='SOTANO',
                        es_principal=True,
                        documento=documento,
                        version=1,
                        actualizado_por=request.user if request.user.is_authenticated else None,
                    )
                else:
                    croquis.documento = documento
                    croquis.version += 1
                    croquis.actualizado_por = request.user if request.user.is_authenticated else None
                    croquis.save(update_fields=['documento', 'version', 'actualizado_por', 'actualizado_en'])
        except ValueError as e:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": str(e)}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response({
            "data": {
                "id": croquis.id,
                "sede_id": str(sede.id),
                "nombre": croquis.nombre,
                "tipo": croquis.tipo,
                "version": croquis.version,
                "documento": croquis.documento,
                "sync": sync_res,
                "actualizado_en": croquis.actualizado_en.isoformat(),
            }
        })


def _serialize_sub_estacionamiento(sub: CroquisEstacionamiento, include_doc: bool = False) -> dict:
    puestos = (sub.documento or {}).get('puestos') or []
    data = {
        "id": sub.id,
        "sede_id": str(sub.sede_id),
        "sede_codigo": sub.sede.codigo,
        "sede_nombre": sub.sede.nombre,
        "nombre": sub.nombre,
        "tipo": sub.tipo,
        "descripcion": sub.descripcion,
        "es_principal": sub.es_principal,
        "activo": sub.activo,
        "version": sub.version,
        "puestos_count": len(puestos),
        "actualizado_en": sub.actualizado_en.isoformat() if sub.actualizado_en else None,
    }
    if include_doc:
        data["documento"] = sub.documento
    return data


class SubEstacionamientosListCreateView(APIView):
    """
    GET / POST /api/sedes/{sede_id}/estacionamiento/subestacionamientos/
    Permite gestionar múltiples sub-estacionamientos (Sótano, Patio, Anexo, etc.) en una sede o sucursal.
    """
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {
        'get': ['parking.ver'],
        'post': ['parking.ver'],
    }

    def get(self, request, sede_id):
        sede = Sede.objects.filter(id=sede_id, activa=True).first()
        if not sede:
            return Response({"error": "Sede no encontrada."}, status=status.HTTP_404_NOT_FOUND)
        qs = CroquisEstacionamiento.objects.filter(sede=sede, activo=True).select_related('sede').order_by('-es_principal', 'id')
        return Response({"data": [_serialize_sub_estacionamiento(s) for s in qs]})

    def post(self, request, sede_id):
        sede = Sede.objects.filter(id=sede_id, activa=True).first()
        if not sede:
            return Response({"error": "Sede no encontrada."}, status=status.HTTP_404_NOT_FOUND)
        nombre = (request.data.get('nombre') or '').strip()
        if not nombre:
            return Response({"error": "El nombre del sub-estacionamiento es obligatorio."}, status=status.HTTP_400_BAD_REQUEST)
        if CroquisEstacionamiento.objects.filter(sede=sede, nombre__iexact=nombre, activo=True).exists():
            return Response({"error": f"Ya existe un sub-estacionamiento llamado '{nombre}' en esta sede."}, status=status.HTTP_409_CONFLICT)

        tipo = (request.data.get('tipo') or 'SOTANO').upper()
        descripcion = (request.data.get('descripcion') or '').strip()
        documento = request.data.get('documento')
        if not isinstance(documento, dict):
            documento = {
                "sedeId": str(sede.id),
                "version": 1,
                "canvas": {"width": 1200, "height": 760, "gridSize": 20, "snapToGrid": True, "showGrid": True},
                "background": {"imageDataUrl": None, "opacity": 0.45, "visible": True, "locked": False, "scale": 1, "offsetX": 0, "offsetY": 0},
                "puestos": [],
                "viales": [],
            }
        else:
            documento['sedeId'] = str(sede.id)

        es_principal = not CroquisEstacionamiento.objects.filter(sede=sede, activo=True).exists()
        with transaction.atomic():
            sub = CroquisEstacionamiento.objects.create(
                sede=sede,
                nombre=nombre[:80],
                tipo=tipo,
                descripcion=descripcion[:200],
                es_principal=es_principal,
                documento=documento,
                version=1,
                actualizado_por=request.user if request.user.is_authenticated else None,
            )
            if documento.get('puestos'):
                sincronizar_puestos_croquis(sede, documento, croquis_id=sub.id)

        return Response({"data": _serialize_sub_estacionamiento(sub, include_doc=True)}, status=status.HTTP_201_CREATED)


class SubEstacionamientoDetailView(APIView):
    """GET / PUT / PATCH / DELETE /api/sedes/{sede_id}/estacionamiento/subestacionamientos/{pk}/"""
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {
        'get': ['parking.ver'],
        'put': ['parking.ver'],
        'patch': ['parking.ver'],
        'delete': ['parking.ver'],
    }

    def _get_sub(self, sede_id, pk):
        return CroquisEstacionamiento.objects.filter(id=pk, sede_id=sede_id, activo=True).select_related('sede').first()

    def get(self, request, sede_id, pk):
        sub = self._get_sub(sede_id, pk)
        if not sub:
            return Response({"error": "Sub-estacionamiento no encontrado."}, status=status.HTTP_404_NOT_FOUND)
        return Response({"data": _serialize_sub_estacionamiento(sub, include_doc=True)})

    def put(self, request, sede_id, pk):
        return self.patch(request, sede_id, pk)

    def patch(self, request, sede_id, pk):
        sub = self._get_sub(sede_id, pk)
        if not sub:
            return Response({"error": "Sub-estacionamiento no encontrado."}, status=status.HTTP_404_NOT_FOUND)

        with transaction.atomic():
            if 'nombre' in request.data and str(request.data['nombre']).strip():
                sub.nombre = str(request.data['nombre']).strip()[:80]
            if 'tipo' in request.data and request.data['tipo']:
                sub.tipo = str(request.data['tipo']).upper()
            if 'descripcion' in request.data:
                sub.descripcion = str(request.data['descripcion'] or '').strip()[:200]
            if 'documento' in request.data and isinstance(request.data['documento'], dict):
                doc = request.data['documento']
                doc['sedeId'] = str(sede_id)
                sincronizar_puestos_croquis(sub.sede, doc, croquis_id=sub.id)
                sub.documento = doc
                sub.version += 1
            sub.actualizado_por = request.user if request.user.is_authenticated else None
            sub.save()

        return Response({"data": _serialize_sub_estacionamiento(sub, include_doc=True)})

    def delete(self, request, sede_id, pk):
        sub = self._get_sub(sede_id, pk)
        if not sub:
            return Response({"error": "Sub-estacionamiento no encontrado."}, status=status.HTTP_404_NOT_FOUND)
        sub.activo = False
        sub.save(update_fields=['activo'])
        return Response(status=status.HTTP_204_NO_CONTENT)


class PuestosSedeListView(APIView):
    """
    GET /api/sedes/{sede_id}/estacionamiento/puestos/
    Lista el catálogo oficial de puestos físicos de la sede/sucursal y si están libres u ocupados.
    """
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'get': ['parking.ver']}

    def get(self, request, sede_id):
        ocupados = set(
            Estacionamiento.objects.filter(sede_id=sede_id, estado='OCUPADO')
            .values_list('plaza_numero', flat=True)
        )
        puestos = (
            PuestoEstacionamiento.objects.filter(zona__sede_id=sede_id)
            .select_related('zona')
            .order_by('zona__nombre', 'numero')
        )
        data = [
            {
                'id': str(p.id),
                'numero': p.numero,
                'zona': p.zona.nombre,
                'nivel': p.nivel,
                'ocupado': p.numero in ocupados,
                'estado_actual': 'OCUPADO' if p.numero in ocupados else 'DISPONIBLE',
            }
            for p in puestos
        ]
        return Response({"data": data, "total": len(data)})


import time
from django.utils import timezone
from django.db import transaction
from rest_framework import status