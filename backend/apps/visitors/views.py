"""
Vistas operativas para el módulo de Visitantes.
Implementa los endpoints core: pre-registro, check-in, check-out, foto.
"""
import json
import logging
import time
from django.db import transaction
from django.utils import timezone
from django.http import StreamingHttpResponse
from rest_framework.views import APIView
from rest_framework.viewsets import ViewSet
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser

from .models import Visitante, Visita
from .serializers import (
    PreRegistroSerializer, PreRegistroResponseSerializer,
    CheckInSerializer, CheckOutSerializer,
    VisitaSerializer, VisitaListSerializer
)
from apps.badges.models import Carnet
from apps.parking.models import Estacionamiento
from apps.audit.models import Incidente
from apps.tenants.models import Departamento, Sede, ConfiguracionSede
from apps.core.services import (
    sanitizar_y_cifrar_foto, descifrar_foto, verificar_integridad_foto,
    redis_zadd, redis_zrem, redis_zrange, redis_zcard
)
from apps.core.audit import AuditAction, AuditEntity, log_audit
from apps.core.metrics import (
    record_checkin, update_active_visitas, update_alertas_programadas, update_carnets_disponibles,
    get_alertas_programadas_count
)

logger = logging.getLogger('scgv.visitors')
perf_logger = logging.getLogger('scgv.performance')


def get_client_ip(request):
    """Obtiene la IP real del cliente."""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def programar_alerta_carnet(visita, carnet):
    """
    Programa una alerta en Redis ZSET para recordatorio de devolución de carnet.
    Score = timestamp de expiración (now + tiempo_gracia).
    """
    try:
        # Obtener tiempo de gracia de configuración de sede (default 30 min)
        tiempo_gracia_minutos = 30
        try:
            config = ConfiguracionSede.objects.filter(
                sede_id=visita.sede_id, clave='TIEMPO_GRACIA_CARNET_MINUTOS'
            ).first()
            if config and isinstance(config.valor, dict) and 'minutos' in config.valor:
                tiempo_gracia_minutos = int(config.valor['minutos'])
            elif config and isinstance(config.valor, (int, str)):
                tiempo_gracia_minutos = int(config.valor)
        except Exception:
            pass
        
        expiracion = timezone.now() + timezone.timedelta(minutes=tiempo_gracia_minutos)
        score = expiracion.timestamp()
        
        # Payload para la alerta
        payload = json.dumps({
            'visita_id': str(visita.id),
            'carnet_id': str(carnet.id),
            'carnet_numero': carnet.numero,
            'visitante_nombre': visita.visitante.nombre_completo,
            'visitante_telefono': visita.visitante.telefono_e164,
            'sede_id': str(visita.sede_id),
            'tipo': 'CARNET_NO_DEVUELTO',
        })
        
        # ZADD con score = timestamp de expiración
        key = f"alertas:carnets:{visita.sede_id}"
        redis_zadd(key, {payload: score})
        
        # Métricas: actualizar alertas programadas
        update_alertas_programadas(str(visita.sede_id), redis_zcard(key))
        
        logger.info(f"Alerta programada para visita {visita.codigo_visita}, carnet {carnet.numero}, expira en {tiempo_gracia_minutos} min")
        
    except Exception as e:
        logger.error(f"Error programando alerta de carnet: {e}")


def cancelar_alerta_carnet(visita):
    """Cancela la alerta de carnet en Redis ZSET."""
    try:
        key = f"alertas:carnets:{visita.sede_id}"
        # Buscar y remover la alerta asociada a esta visita
        miembros = redis_zrange(key, 0, -1)
        for miembro in miembros:
            try:
                data = json.loads(miembro)
                if data.get('visita_id') == str(visita.id):
                    redis_zrem(key, miembro)
                    logger.info(f"Alerta cancelada para visita {visita.codigo_visita}")
                    break
            except Exception:
                continue
        
        # Métricas: actualizar alertas programadas
        update_alertas_programadas(str(visita.sede_id), redis_zcard(key))
                
    except Exception as e:
        logger.error(f"Error cancelando alerta de carnet: {e}")


def programar_alerta_carnet(visita, carnet):
    """
    Programa una alerta en Redis ZSET para recordatorio de devolución de carnet.
    Score = timestamp de expiración (now + tiempo_gracia).
    """
    try:
        r = get_redis_client()
        if r is None:
            logger.warning("Redis no disponible, no se pudo programar alerta")
            return
        
        # Obtener tiempo de gracia de configuración de sede (default 30 min)
        tiempo_gracia_minutos = 30
        try:
            config = ConfiguracionSede.objects.filter(
                sede_id=visita.sede_id, clave='TIEMPO_GRACIA_CARNET_MINUTOS'
            ).first()
            if config and isinstance(config.valor, dict) and 'minutos' in config.valor:
                tiempo_gracia_minutos = int(config.valor['minutos'])
            elif config and isinstance(config.valor, (int, str)):
                tiempo_gracia_minutos = int(config.valor)
        except Exception:
            pass
        
        expiracion = timezone.now() + timezone.timedelta(minutes=tiempo_gracia_minutos)
        score = expiracion.timestamp()
        
        # Payload para la alerta
        payload = json.dumps({
            'visita_id': str(visita.id),
            'carnet_id': str(carnet.id),
            'carnet_numero': carnet.numero,
            'visitante_nombre': visita.visitante.nombre_completo,
            'visitante_telefono': visita.visitante.telefono_e164,
            'sede_id': str(visita.sede_id),
            'tipo': 'CARNET_NO_DEVUELTO',
        })
        
        # ZADD con score = timestamp de expiración
        key = f"alertas:carnets:{visita.sede_id}"
        r.zadd(key, {payload: score})
        
        # Métricas: actualizar alertas programadas
        update_alertas_programadas(str(visita.sede_id), r.zcard(key))
        
        logger.info(f"Alerta programada para visita {visita.codigo_visita}, carnet {carnet.numero}, expira en {tiempo_gracia_minutos} min")
        
    except Exception as e:
        logger.error(f"Error programando alerta de carnet: {e}")


def cancelar_alerta_carnet(visita):
    """Cancela la alerta de carnet en Redis ZSET."""
    try:
        r = get_redis_client()
        if r is None:
            logger.warning("Redis no disponible, no se pudo cancelar alerta")
            return
        
        key = f"alertas:carnets:{visita.sede_id}"
        # Buscar y remover la alerta asociada a esta visita
        # Como no tenemos el payload exacto, hacemos un scan y removemos por visita_id
        # En producción, se recomienda guardar el payload exacto o usar una estructura distinta
        miembros = r.zrange(key, 0, -1)
        for miembro in miembros:
            try:
                data = json.loads(miembro)
                if data.get('visita_id') == str(visita.id):
                    r.zrem(key, miembro)
                    logger.info(f"Alerta cancelada para visita {visita.codigo_visita}")
                    break
            except Exception:
                continue
        
        # Métricas: actualizar alertas programadas
        update_alertas_programadas(str(visita.sede_id), r.zcard(key))
                
    except Exception as e:
        logger.error(f"Error cancelando alerta de carnet: {e}")


class PreRegistroView(APIView):
    """
    POST /api/sedes/{sede_id}/visitas/pre-registro/
    
    Pre-registra una visita: crea/actualiza Visitante (org-level) + Visita (sede-scoped).
    Valida DNI unicidad por org + fecha + sede (RN-01).
    Valida consentimiento_datos = true (RF-05, RN-04).
    Genera codigo_visita único.
    """
    parser_classes = [JSONParser]
    
    def post(self, request, sede_id):
        # Validar sede
        try:
            sede = Sede.objects.get(id=sede_id)
        except Sede.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Sede no encontrada.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Agregar contexto de sede al serializer
        serializer = PreRegistroSerializer(data=request.data, context={'request': request})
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
        
        try:
            with transaction.atomic():
                # Buscar o crear Visitante a nivel de organización
                visitante, created = Visitante.objects.get_or_create(
                    organizacion=sede.organizacion,
                    dni=data['dni'],
                    defaults={
                        'tipo_documento': data['tipo_documento'],
                        'nombre_completo': data['nombre_completo'],
                        'telefono_e164': data['telefono_e164'],
                        'consentimiento_datos': True,
                        'consentimiento_fecha': timezone.now(),
                        'consentimiento_ip': get_client_ip(request),
                    }
                )
                
                # Si ya existía, actualizar datos y consentimiento
                if not created:
                    visitante.tipo_documento = data['tipo_documento']
                    visitante.nombre_completo = data['nombre_completo']
                    visitante.telefono_e164 = data['telefono_e164']
                    if not visitante.consentimiento_datos:
                        visitante.consentimiento_datos = True
                        visitante.consentimiento_fecha = timezone.now()
                        visitante.consentimiento_ip = get_client_ip(request)
                    visitante.save(update_fields=[
                        'tipo_documento', 'nombre_completo', 'telefono_e164',
                        'consentimiento_datos', 'consentimiento_fecha', 'consentimiento_ip',
                        'actualizado_en'
                    ])
                
                # Obtener departamento
                departamento = Departamento.objects.get(id=data['departamento'])
                
                # Crear Visita
                visita = Visita.objects.create(
                    sede=sede,
                    visitante=visitante,
                    departamento=departamento,
                    anfitrion_nombre=data['anfitrion_nombre'],
                    fecha_cita=data['fecha_cita'],
                    hora_cita_estimada=data.get('hora_cita_estimada'),
                    tipo_ingreso=data.get('tipo_ingreso', 'PEATONAL'),
                    numero_acompanantes=data.get('numero_acompanantes', 0),
                    observaciones_recepcion=data.get('observaciones_recepcion', ''),
                    creado_por=request.user if request.user.is_authenticated else None,
                    estado='PRE_REGISTRADO',
                )
                
                # Auditoría
                log_audit(
                    request,
                    action=AuditAction.PRE_REGISTRO_CREATE,
                    entidad=AuditEntity.VISITA,
                    entidad_id=visita.id,
                    datos_nuevos={
                        'codigo_visita': visita.codigo_visita,
                        'visitante_dni': visitante.dni,
                        'visitante_nombre': visitante.nombre_completo,
                        'departamento': departamento.nombre,
                        'fecha_cita': str(visita.fecha_cita),
                        'tipo_ingreso': visita.tipo_ingreso,
                    }
                )
                
                # Respuesta
                response_serializer = PreRegistroResponseSerializer({
                    'codigo_visita': visita.codigo_visita,
                    'visita': visita
                })
                
                return Response({"data": response_serializer.data}, status=status.HTTP_201_CREATED)
                
        except Exception as e:
            logger.exception(f"Error en pre-registro: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al procesar el pre-registro.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class CheckInView(APIView):
    """
    POST /api/sedes/{sede_id}/visitas/{id}/check-in/
    Content-Type: multipart/form-data
    
    Realiza check-in transaccional con select_for_update(nowait=True) en Carnet.
    Valida foto, actualiza Visitante, cambia estados, asigna carnet.
    Programa alerta en Redis ZSET.
    """
    parser_classes = [MultiPartParser, FormParser]
    
    def post(self, request, sede_id, id):
        # Validar visita
        try:
            visita = Visita.objects.select_related('visitante', 'carnet').get(id=id, sede_id=sede_id)
        except Visita.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Visita no encontrada.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        if visita.estado != 'PRE_REGISTRADO':
            return Response({
                "error": {
                    "code": "INVALID_STATE",
                    "message": f"Solo visitas PRE_REGISTRADO pueden hacer check-in. Estado actual: {visita.get_estado_display()}",
                    "details": []
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Validar serializer con contexto
        serializer = CheckInSerializer(
            data=request.data,
            context={'request': request, 'visita_id': str(visita.id)}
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
        
        data = serializer.validated_data
        start_time = time.perf_counter()
        
        try:
            with transaction.atomic():
                # Bloquear y obtener carnet con select_for_update(nowait=True)
                carnet = Carnet.objects.select_for_update(nowait=True).get(
                    id=data['carnet_id'], sede_id=sede_id, estado='DISPONIBLE', activo=True
                )
                
                # Procesar foto: sanitizar y cifrar
                foto_file = request.FILES['foto']
                storage_path, foto_hash = sanitizar_y_cifrar_foto(foto_file, str(visita.visitante.id))
                
                # Actualizar Visitante con datos de foto
                visitante = visita.visitante
                datos_anteriores_visitante = {
                    'foto_storage_path': visitante.foto_storage_path,
                    'foto_hash_sha256': visitante.foto_hash_sha256,
                    'foto_actualizada_en': visitante.foto_actualizada_en.isoformat() if visitante.foto_actualizada_en else None,
                }
                
                visitante.foto_storage_path = storage_path
                visitante.foto_hash_sha256 = foto_hash
                visitante.foto_actualizada_en = timezone.now()
                visitante.save(update_fields=[
                    'foto_storage_path', 'foto_hash_sha256', 'foto_actualizada_en', 'actualizado_en'
                ])
                
                # Actualizar Visita
                datos_anteriores_visita = {
                    'estado': visita.estado,
                    'hora_entrada': visita.hora_entrada,
                    'carnet': str(visita.carnet_id) if visita.carnet_id else None,
                    'hora_asignacion_carnet': visita.hora_asignacion_carnet.isoformat() if visita.hora_asignacion_carnet else None,
                }
                
                visita.estado = 'EN_INSTALACIONES'
                visita.hora_entrada = timezone.now()
                visita.carnet = carnet
                visita.hora_asignacion_carnet = timezone.now()
                if data.get('observaciones_recepcion'):
                    visita.observaciones_recepcion = data['observaciones_recepcion']
                if data.get('observaciones_seguridad'):
                    visita.observaciones_seguridad = data['observaciones_seguridad']
                visita.save(update_fields=[
                    'estado', 'hora_entrada', 'carnet', 'hora_asignacion_carnet',
                    'observaciones_recepcion', 'observaciones_seguridad', 'actualizado_en'
                ])
                
                # Actualizar Carnet
                carnet.estado = 'ASIGNADO'
                carnet.save(update_fields=['estado', 'actualizado_en'])
                
                # Estacionamiento si es vehicular
                if visita.tipo_ingreso == 'VEHICULAR':
                    Estacionamiento.objects.create(
                        sede=sede,
                        visita=visita,
                        placa=data['placa'].upper(),
                        marca_modelo=data.get('marca_modelo', ''),
                        color=data.get('color', ''),
                        zona=data['zona'],
                        nivel=data.get('nivel', ''),
                        plaza_numero=data['plaza_numero'],
                        estado='OCUPADO',
                    )
                
                # Programar alerta en Redis ZSET
                programar_alerta_carnet(visita, carnet)
                
                # Auditoría
                log_audit(
                    request,
                    action=AuditAction.CHECK_IN,
                    entidad=AuditEntity.VISITA,
                    entidad_id=visita.id,
                    datos_anteriores=datos_anteriores_visita,
                    datos_nuevos={
                        'estado': visita.estado,
                        'hora_entrada': visita.hora_entrada.isoformat(),
                        'carnet_numero': carnet.numero,
                        'carnet_id': str(carnet.id),
                    }
                )
                
                log_audit(
                    request,
                    action=AuditAction.CHECK_IN,
                    entidad=AuditEntity.VISITANTE,
                    entidad_id=visitante.id,
                    datos_anteriores=datos_anteriores_visitante,
                    datos_nuevos={
                        'foto_storage_path': storage_path,
                        'foto_hash_sha256': foto_hash,
                        'foto_actualizada_en': timezone.now().isoformat(),
                    }
                )
                
                # Métricas Prometheus
                duration = time.perf_counter() - start_time
                record_checkin(sede_id, 'success', duration)
                update_active_visitas(sede_id, Visita.objects.filter(sede_id=sede_id, estado='EN_INSTALACIONES').count())
                update_carnets_disponibles(sede_id, Carnet.objects.filter(sede_id=sede_id, estado='DISPONIBLE', activo=True).count())
                update_alertas_programadas(sede_id, get_alertas_programadas_count(sede_id))
                
                perf_logger.info(
                    f"Check-in completed for visita {visita.codigo_visita}",
                    extra={
                        'request_id': getattr(request, 'request_id', '-'),
                        'sede_id': sede_id,
                        'visita_id': str(visita.id),
                        'duration_ms': round(duration * 1000, 2),
                        'action': 'check_in',
                    }
                )
                
                # Respuesta
                visita.refresh_from_db()
                response_serializer = VisitaSerializer(visita)
                return Response({"data": response_serializer.data}, status=status.HTTP_200_OK)
                
        except Carnet.DoesNotExist:
            duration = time.perf_counter() - start_time
            record_checkin(sede_id, 'conflict', duration)
            return Response({
                "error": {
                    "code": "CARNET_NOT_AVAILABLE",
                    "message": "El carnet no está disponible (puede estar en uso por otra recepción simultánea).",
                    "details": []
                }
            }, status=status.HTTP_409_CONFLICT)
        except Exception as e:
            duration = time.perf_counter() - start_time
            record_checkin(sede_id, 'error', duration)
            logger.exception(f"Error en check-in: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al procesar el check-in.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class CheckOutView(APIView):
    """
    POST /api/sedes/{sede_id}/visitas/{id}/check-out/
    
    Realiza check-out: valida estado EN_INSTALACIONES, requiere estado_carnet.
    Si DEVUELTO: Carnet→DISPONIBLE, cancela alerta.
    Si otro: Carnet→estado, crea Incidente (ALTA para EXTRAVIADO/RETENIDO, MEDIA para DAÑADO).
    Actualiza Visita: FINALIZADA, hora_salida, hora_devolucion_carnet, cerrado_por.
    Libera Estacionamiento si existe.
    """
    parser_classes = [JSONParser]
    
    def post(self, request, sede_id, id):
        # Validar visita
        try:
            visita = Visita.objects.select_related('visitante', 'carnet').get(id=id, sede_id=sede_id)
        except Visita.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Visita no encontrada.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        if visita.estado != 'EN_INSTALACIONES':
            return Response({
                "error": {
                    "code": "INVALID_STATE",
                    "message": f"Solo visitas EN_INSTALACIONES pueden hacer check-out. Estado actual: {visita.get_estado_display()}",
                    "details": []
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if not visita.carnet:
            return Response({
                "error": {"code": "NO_CARNET", "message": "La visita no tiene carnet asignado.", "details": []}
            }, status=status.HTTP_400_BAD_REQUEST)
        
        serializer = CheckOutSerializer(data=request.data, context={'request': request, 'visita_id': str(visita.id)})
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
        estado_carnet = data['estado_carnet']
        
        try:
            with transaction.atomic():
                carnet = visita.carnet
                now = timezone.now()
                
                # Actualizar Carnet según estado
                datos_anteriores_carnet = {'estado': carnet.estado}
                
                if estado_carnet == 'DEVUELTO':
                    carnet.estado = 'DISPONIBLE'
                    carnet.save(update_fields=['estado', 'actualizado_en'])
                    # Cancelar alerta
                    cancelar_alerta_carnet(visita)
                else:
                    carnet.estado = estado_carnet
                    carnet.save(update_fields=['estado', 'actualizado_en'])
                    # Cancelar alerta (ya no aplica)
                    cancelar_alerta_carnet(visita)
                    
                    # Crear Incidente
                    severidad_map = {
                        'EXTRAVIADO': 'ALTA',
                        'RETENIDO': 'ALTA',
                        'DAÑADO': 'MEDIA',
                    }
                    Incidente.objects.create(
                        sede=visita.sede,
                        visita=visita,
                        descripcion=data.get('incidente_descripcion', f"Carnet reportado como {estado_carnet}"),
                        severidad=severidad_map.get(estado_carnet, 'MEDIA'),
                        reportado_por=request.user if request.user.is_authenticated else None,
                    )
                
                # Actualizar Visita
                datos_anteriores_visita = {
                    'estado': visita.estado,
                    'hora_salida': visita.hora_salida,
                    'hora_devolucion_carnet': visita.hora_devolucion_carnet,
                    'cerrado_por': str(visita.cerrado_por_id) if visita.cerrado_por_id else None,
                }
                
                visita.estado = 'FINALIZADA'
                visita.hora_salida = now
                visita.hora_devolucion_carnet = now
                visita.cerrado_por = request.user if request.user.is_authenticated else None
                if data.get('observaciones_seguridad'):
                    visita.observaciones_seguridad = data['observaciones_seguridad']
                visita.save(update_fields=[
                    'estado', 'hora_salida', 'hora_devolucion_carnet', 'cerrado_por',
                    'observaciones_seguridad', 'actualizado_en'
                ])
                
                # Liberar Estacionamiento si existe
                try:
                    estacionamiento = visita.estacionamiento
                    if estacionamiento and estacionamiento.estado == 'OCUPADO':
                        estacionamiento.estado = 'LIBERADO'
                        estacionamiento.hora_liberacion = now
                        estacionamiento.save(update_fields=['estado', 'hora_liberacion', 'actualizado_en'])
                except Estacionamiento.DoesNotExist:
                    pass
                
                # Auditoría
                log_audit(
                    request,
                    action=AuditAction.CHECK_OUT,
                    entidad=AuditEntity.VISITA,
                    entidad_id=visita.id,
                    datos_anteriores=datos_anteriores_visita,
                    datos_nuevos={
                        'estado': visita.estado,
                        'hora_salida': now.isoformat(),
                        'hora_devolucion_carnet': now.isoformat(),
                        'carnet_estado_final': estado_carnet,
                        'cerrado_por': request.user.username if request.user.is_authenticated else 'system',
                    }
                )
                
                log_audit(
                    request,
                    action=AuditAction.CHECK_OUT,
                    entidad=AuditEntity.CARNET,
                    entidad_id=carnet.id,
                    datos_anteriores=datos_anteriores_carnet,
                    datos_nuevos={
                        'estado': carnet.estado,
                        'visita': visita.codigo_visita,
                    }
                )
                
                # Métricas Prometheus
                update_active_visitas(sede_id, Visita.objects.filter(sede_id=sede_id, estado='EN_INSTALACIONES').count())
                update_carnets_disponibles(sede_id, Carnet.objects.filter(sede_id=sede_id, estado='DISPONIBLE', activo=True).count())
                update_alertas_programadas(sede_id, get_alertas_programadas_count(sede_id))
                
                perf_logger.info(
                    f"Check-out completed for visita {visita.codigo_visita}",
                    extra={
                        'request_id': getattr(request, 'request_id', '-'),
                        'sede_id': sede_id,
                        'visita_id': str(visita.id),
                        'action': 'check_out',
                        'carnet_final_state': estado_carnet,
                    }
                )
                
                # Respuesta
                visita.refresh_from_db()
                response_serializer = VisitaSerializer(visita)
                return Response({"data": response_serializer.data}, status=status.HTTP_200_OK)
                
        except Exception as e:
            logger.exception(f"Error en check-out: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al procesar el check-out.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class FotoVisitanteView(APIView):
    """
    GET /api/sedes/{sede_id}/visitantes/{id}/foto/
    
    RBAC: solo recepcion, seguridad, admin_sede, super_admin.
    Descifra foto usando image_service.descifrar_foto().
    Verifica integridad con hash.
    Retorna StreamingHttpResponse con image/webp.
    Auditoría: VIEW_SENSITIVE en Visitante.
    """
    ROLES_PERMITIDOS = ['recepcion', 'seguridad', 'admin_sede', 'super_admin']
    
    def get(self, request, sede_id, id):
        # Validar autenticación y RBAC
        if not request.user.is_authenticated:
            return Response({
                "error": {"code": "UNAUTHORIZED", "message": "Autenticación requerida.", "details": []}
            }, status=status.HTTP_401_UNAUTHORIZED)
        
        # Verificar rol en la sede
        if request.user.rol_global == 'super_admin':
            pass  # Super admin tiene acceso a todo
        else:
            usuario_sede = request.user.sedes_asignadas.filter(sede_id=sede_id).first()
            if not usuario_sede or usuario_sede.rol not in self.ROLES_PERMITIDOS:
                return Response({
                    "error": {
                        "code": "FORBIDDEN",
                        "message": "No tiene permisos para ver fotos de visitantes (requiere rol: recepcion, seguridad, admin_sede o super_admin).",
                        "details": []
                    }
                }, status=status.HTTP_403_FORBIDDEN)
        
        # Validar visitante
        try:
            visitante = Visitante.objects.get(id=id)
            # Verificar que el visitante tenga visitas en esta sede (opcional pero recomendado)
            if not visita_visitante_en_sede(visitante, sede_id):
                return Response({
                    "error": {"code": "NOT_FOUND", "message": "Visitante no encontrado en esta sede.", "details": []}
                }, status=status.HTTP_404_NOT_FOUND)
        except Visitante.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Visitante no encontrado.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        if not visitante.foto_storage_path or not visitante.foto_hash_sha256:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "El visitante no tiene foto registrada.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        try:
            # Descifrar foto
            imagen_bytes = descifrar_foto(visitante.foto_storage_path, str(visitante.id))
            
            # Verificar integridad
            if not verificar_integridad_foto(visitante.foto_storage_path, visitante.foto_hash_sha256, str(visitante.id)):
                logger.error(f"Fallo de integridad en foto de visitante {visitante.id}")
                return Response({
                    "error": {"code": "INTEGRITY_ERROR", "message": "La foto no pasa la verificación de integridad.", "details": []}
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            # Auditoría: VIEW_SENSITIVE
            log_audit(
                request,
                action=AuditAction.VISITANTE_VIEW_SENSITIVE,
                entidad=AuditEntity.VISITANTE,
                entidad_id=visitante.id,
                datos_nuevos={'campo': 'foto', 'accion': 'descarga/visualizacion'}
            )
            
            # Streaming response
            def generate():
                yield imagen_bytes
            
            response = StreamingHttpResponse(generate(), content_type='image/webp')
            response['Content-Length'] = len(imagen_bytes)
            response['Cache-Control'] = 'private, max-age=0, no-store'
            return response
            
        except ValueError as e:
            logger.error(f"Error descifrando foto: {e}")
            return Response({
                "error": {"code": "DECRYPTION_ERROR", "message": "Error al descifrar la foto.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        except Exception as e:
            logger.exception(f"Error inesperado en foto: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al obtener la foto.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


def visita_visitante_en_sede(visitante, sede_id):
    """Verifica si un visitante tiene visitas en una sede."""
    return Visita.objects.filter(visitante=visitante, sede_id=sede_id).exists()


# Vistas existentes reutilizadas/extendidas
class VisitasActivasListView(APIView):
    """Retorna las visitas actualmente dentro de la sede activa."""
    def get(self, request, sede_id):
        visitas = Visita.objects.filter(estado='EN_INSTALACIONES').select_related('visitante', 'departamento', 'carnet')
        serializer = VisitaListSerializer(visitas, many=True)
        return Response({"data": serializer.data})


class BuscarVisitaView(APIView):
    """Busca visita por DNI o código único de visita."""
    def get(self, request, sede_id):
        dni = request.query_params.get('dni')
        codigo = request.query_params.get('codigo')

        qs = Visita.objects.select_related('visitante', 'departamento', 'carnet')
        if codigo:
            visita = qs.filter(codigo_visita=codigo).first()
        elif dni:
            visita = qs.filter(visitante__dni=dni, estado__in=['PRE_REGISTRADO', 'EN_INSTALACIONES']).first()
        else:
            return Response({"error": {"code": "PARAM_REQUIRED", "message": "Debe enviar dni o codigo.", "details": []}}, status=400)

        if not visita:
            return Response({"error": {"code": "NOT_FOUND", "message": "Visita no encontrada.", "details": []}}, status=404)

        serializer = VisitaSerializer(visita)
        return Response({"data": serializer.data})