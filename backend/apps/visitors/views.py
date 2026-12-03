"""
Vistas operativas para el módulo de Visitantes.
Implementa los endpoints core: pre-registro, check-in, check-out, foto.
"""
import json
import logging
import time
from django.db import transaction, models
from django.utils import timezone
from django.http import StreamingHttpResponse
from rest_framework.views import APIView
from rest_framework.viewsets import ViewSet
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.permissions import IsAuthenticated
from apps.core.permissions import HasSedePermission, normalize_role, apply_scope_filter

from .models import Visitante, Visita, Empresa, normalizar_nombre_empresa, MarcaVehiculo, ModeloVehiculo
from .serializers import (
    PreRegistroSerializer, PreRegistroResponseSerializer,
    CheckInSerializer, CheckOutSerializer,
    VisitaSerializer, VisitaListSerializer, EmpresaSerializer
)
from apps.badges.models import Carnet
from apps.parking.models import Estacionamiento
from apps.audit.models import Incidente
from apps.tenants.models import Departamento, Sede, ConfiguracionSede, SedeUnidad
from apps.core.services import (
    sanitizar_y_cifrar_foto, descifrar_foto, verificar_integridad_foto,
    redis_zadd, redis_zrem, redis_zrange, redis_zcard, get_redis_client
)
from apps.core.services.image_service import PhotoValidationError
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
    Si la alerta de estadía está apagada en la sede, omite la programación.
    """
    try:
        from .views_garita import get_alerta_estadia_settings
        estadia_cfg = get_alerta_estadia_settings(visita.sede_id)
        if not estadia_cfg['activa']:
            logger.info(f"Alerta de estadía desactivada en sede {visita.sede_id}; omitiendo programación para {visita.codigo_visita}")
            return

        r = get_redis_client()
        if r is None:
            logger.warning("Redis no disponible, no se pudo programar alerta")
            return
        
        # Obtener tiempo de gracia de configuración de sede (default al umbral de estadía o 30 min)
        tiempo_gracia_minutos = estadia_cfg.get('tiempo_max_minutos', 120)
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
        if isinstance(miembros, list):
            for miembro in miembros:
                if not isinstance(miembro, (bytes, str)):
                    continue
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
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'post': ['visitantes.crear', 'visitantes.preregistrar']}
    
    def post(self, request, sede_id):
        # Validar sede
        try:
            sede = Sede.objects.get(id=sede_id)
        except Sede.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Sede no encontrada.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Agregar contexto de sede al serializer
        serializer = PreRegistroSerializer(data=request.data, context={'request': request, 'sede_id': str(sede_id)})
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
                
                # Resolver SedeUnidad y Departamento (compatibilidad dual matriz + departamentos)
                sede_unidad = None
                if data.get('sede_unidad'):
                    sede_unidad = SedeUnidad.objects.select_related('area').get(id=data['sede_unidad'], sede=sede)

                if data.get('departamento'):
                    departamento = Departamento.objects.get(
                        id=data['departamento'], sede=sede, activo=True
                    )
                elif sede_unidad:
                    departamento, _ = Departamento.objects.get_or_create(
                        sede=sede,
                        codigo=sede_unidad.area.codigo[:20],
                        defaults={'nombre': sede_unidad.nombre_local[:100], 'activo': True},
                    )
                else:
                    raise Departamento.DoesNotExist("No se indicó departamento ni sede_unidad.")

                # Resolver empresa del catálogo normalizado si aplica
                empresa_obj = None
                empresa_nombre = (data.get('empresa_procedencia') or '').strip()
                if data.get('motivo_categoria') == 'EMPRESA':
                    if data.get('empresa'):
                        empresa_obj = Empresa.objects.filter(
                            id=data['empresa'], organizacion=sede.organizacion
                        ).first()
                        if empresa_obj:
                            empresa_nombre = empresa_obj.nombre
                    elif empresa_nombre:
                        norm = normalizar_nombre_empresa(empresa_nombre)
                        empresa_obj, _ = Empresa.objects.get_or_create(
                            organizacion=sede.organizacion,
                            nombre_normalizado=norm,
                            defaults={'nombre': empresa_nombre},
                        )
                        empresa_nombre = empresa_obj.nombre

                anfitrion_resuelto = (data.get('anfitrion_nombre') or '').strip()
                if not anfitrion_resuelto:
                    if getattr(request.user, 'jefe_inmediato_id', None) and request.user.jefe_inmediato:
                        jefe = request.user.jefe_inmediato
                        anfitrion_resuelto = (jefe.nombre_completo or jefe.username).strip()
                    else:
                        anfitrion_resuelto = (request.user.nombre_completo or request.user.username).strip()

                # Crear Visita (sin carnet ni puesto; se asignan en Recepción durante Check-in)
                visita = Visita.objects.create(
                    sede=sede,
                    sede_unidad=sede_unidad,
                    visitante=visitante,
                    departamento=departamento,
                    anfitrion_nombre=anfitrion_resuelto,
                    motivo_categoria=data.get('motivo_categoria', 'PERSONAL'),
                    empresa=empresa_obj,
                    empresa_procedencia=empresa_nombre,
                    familiar_de_empleado=data.get('familiar_de_empleado', ''),
                    parentesco=data.get('parentesco', ''),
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
                
        except (SedeUnidad.DoesNotExist, Departamento.DoesNotExist):
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "El departamento o unidad seleccionada no pertenece a esta sede o está inactiva."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except PhotoValidationError as e:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": str(e)}},
                status=status.HTTP_400_BAD_REQUEST,
            )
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
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'post': ['visitantes.checkin']}
    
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
            context={'request': request, 'sede_id': str(sede_id), 'visita_id': str(visita.id)}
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
                # Bloquear Visita para evitar doble check-in concurrente
                visita = Visita.objects.select_for_update(of=('self',)).select_related('visitante', 'carnet').get(
                    id=id, sede_id=sede_id
                )
                if visita.estado != 'PRE_REGISTRADO':
                    return Response({
                        "error": {
                            "code": "INVALID_STATE",
                            "message": f"Solo visitas PRE_REGISTRADO pueden hacer check-in. Estado actual: {visita.get_estado_display()}",
                            "details": []
                        }
                    }, status=status.HTTP_400_BAD_REQUEST)

                # Bloquear y obtener carnet con select_for_update(nowait=True) si aplica
                carnet_obj = data.get('carnet')
                carnet = None
                if carnet_obj:
                    carnet = Carnet.objects.select_for_update(nowait=True).get(
                        id=carnet_obj.id, sede_id=sede_id, estado='DISPONIBLE', activo=True
                    )
                elif data.get('carnet_id'):
                    carnet = Carnet.objects.select_for_update(nowait=True).get(
                        id=data['carnet_id'], sede_id=sede_id, estado='DISPONIBLE', activo=True
                    )
                
                # Procesar foto opcional: sanitizar y cifrar si se envió
                visitante = visita.visitante
                datos_anteriores_visitante = {
                    'foto_storage_path': visitante.foto_storage_path,
                    'foto_hash_sha256': visitante.foto_hash_sha256,
                    'foto_actualizada_en': visitante.foto_actualizada_en.isoformat() if visitante.foto_actualizada_en else None,
                }
                foto_file = request.FILES.get('foto')
                storage_path: str | None = None
                foto_hash: str | None = None
                if foto_file:
                    storage_path, foto_hash = sanitizar_y_cifrar_foto(foto_file, str(visitante.id))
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
                visita.hora_asignacion_carnet = timezone.now() if carnet else None
                if data.get('tipo_ingreso'):
                    visita.tipo_ingreso = data['tipo_ingreso']
                if data.get('rol_vehiculo'):
                    visita.rol_vehiculo = data['rol_vehiculo']
                if data.get('observaciones_recepcion'):
                    visita.observaciones_recepcion = data['observaciones_recepcion']
                if data.get('observaciones_seguridad'):
                    visita.observaciones_seguridad = data['observaciones_seguridad']
                visita.save(update_fields=[
                    'estado', 'hora_entrada', 'carnet', 'hora_asignacion_carnet',
                    'tipo_ingreso', 'rol_vehiculo', 'observaciones_recepcion', 'observaciones_seguridad', 'actualizado_en'
                ])
                
                # Actualizar Carnet y alerta solo si se asignó carnet físico
                if carnet:
                    carnet.estado = 'ASIGNADO'
                    carnet.save(update_fields=['estado', 'actualizado_en'])
                    programar_alerta_carnet(visita, carnet)
                
                # Estacionamiento si es vehicular
                if visita.tipo_ingreso == 'VEHICULAR':
                    Estacionamiento.objects.create(
                        sede=visita.sede,
                        visita=visita,
                        placa=data['placa'].upper(),
                        marca_modelo=data.get('marca_modelo', ''),
                        color=data.get('color', ''),
                        zona=data['zona'],
                        nivel=data.get('nivel', ''),
                        plaza_numero=data['plaza_numero'],
                        estado='OCUPADO',
                    )
                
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
                        'carnet_numero': carnet.numero if carnet else 'SIN_CARNET',
                        'carnet_id': str(carnet.id) if carnet else None,
                    }
                )
                
                if foto_file:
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
                from apps.notifications.webpush import notificar_llegada_en_sede
                notificar_llegada_en_sede(visita)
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
        except PhotoValidationError as e:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": str(e)}},
                status=status.HTTP_400_BAD_REQUEST,
            )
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
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'post': ['visitantes.checkout']}
    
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
            # Permitir salida de visitas sin carnet (ej. conductores en área externa/estacionamiento)
            with transaction.atomic():
                now = timezone.now()
                datos_anteriores_visita = {
                    'estado': visita.estado,
                    'hora_salida': visita.hora_salida,
                }
                visita.estado = 'FINALIZADA'
                visita.hora_salida = now
                visita.cerrado_por = request.user
                visita.save(update_fields=['estado', 'hora_salida', 'cerrado_por', 'actualizado_en'])

                est = getattr(visita, 'estacionamiento', None)
                if est and est.estado == 'OCUPADO':
                    est.estado = 'LIBERADO'
                    est.hora_liberacion = now
                    est.save(update_fields=['estado', 'hora_liberacion', 'actualizado_en'])

                log_audit(
                    request,
                    action=AuditAction.CHECK_OUT,
                    entidad=AuditEntity.VISITA,
                    entidad_id=visita.id,
                    datos_anteriores=datos_anteriores_visita,
                    datos_nuevos={
                        'estado': visita.estado,
                        'hora_salida': now.isoformat(),
                        'carnet_estado_final': 'SIN_CARNET',
                        'cerrado_por': request.user.username if request.user.is_authenticated else 'system',
                    }
                )
                update_active_visitas(sede_id, Visita.objects.filter(sede_id=sede_id, estado='EN_INSTALACIONES').count())
                visita.refresh_from_db()
                return Response({"data": VisitaSerializer(visita).data}, status=status.HTTP_200_OK)
        
        serializer = CheckOutSerializer(data=request.data, context={'request': request, 'sede_id': str(sede_id), 'visita_id': str(visita.id)})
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

                    # Asiento automático inmutable en Libro de Novedades del turno activo
                    from apps.novedades.services.turno_service import TurnoService
                    inv = TurnoService.obtener_inventario_carnets(str(sede_id))
                    motivo_txt = data.get('incidente_descripcion') or f"Carnet reportado como {estado_carnet}"
                    TurnoService.asentar_entrada_automatica(
                        sede_id=str(sede_id),
                        usuario_id=str(request.user.id) if request.user.is_authenticated else None,
                        tipo='incidente',
                        severidad='critico' if estado_carnet == 'EXTRAVIADO' else 'moderado',
                        descripcion=(
                            f"INCIDENCIA DE CARNET ({carnet.numero}): marcado como {estado_carnet} al registrar salida "
                            f"de {visita.visitante.nombre_completo} ({visita.visitante.dni}). "
                            f"Detalle: {motivo_txt}. "
                            f"Inventario disponible actual: {inv['disponibles']} de {inv['total']} carnets activos."
                        ),
                        acciones_tomadas=f"Carnet {carnet.numero} bloqueado en inventario e incidente registrado.",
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
                
        except PhotoValidationError as e:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": str(e)}},
                status=status.HTTP_400_BAD_REQUEST,
            )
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
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {
        'get': ['visitantes.foto'],
        'post': ['visitantes.crear', 'visitantes.checkin', 'visitantes.foto'],
    }

    def post(self, request, sede_id, id):
        foto = request.FILES.get('foto')
        if not foto:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Debe adjuntar una imagen en 'foto'."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            sede = Sede.objects.get(id=sede_id)
            visitante = Visitante.objects.get(id=id, organizacion_id=sede.organizacion_id)
        except (Sede.DoesNotExist, Visitante.DoesNotExist):
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Visitante no encontrado."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            storage_path, file_hash = sanitizar_y_cifrar_foto(foto, str(visitante.id))
            visitante.foto_storage_path = storage_path
            visitante.foto_hash_sha256 = file_hash
            visitante.foto_actualizada_en = timezone.now()
            visitante.save(update_fields=['foto_storage_path', 'foto_hash_sha256', 'foto_actualizada_en', 'actualizado_en'])
            log_audit(
                request,
                action=AuditAction.FOTO_UPLOAD,
                entidad=AuditEntity.VISITANTE,
                entidad_id=visitante.id,
                datos_nuevos={'hash': file_hash},
            )
            return Response({"data": {"visitante_id": str(visitante.id), "foto_actualizada": True}}, status=status.HTTP_200_OK)
        except PhotoValidationError as e:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": str(e)}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            logger.exception(f"Error guardando foto de visitante {id}: {e}")
            return Response(
                {"error": {"code": "INTERNAL_ERROR", "message": "No se pudo procesar la foto."}},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
    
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
            if not usuario_sede or normalize_role(usuario_sede.rol) not in self.ROLES_PERMITIDOS:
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
            import hashlib
            import hmac

            # Descifrar foto (una sola lectura y descifrado AES-GCM)
            imagen_bytes = descifrar_foto(visitante.foto_storage_path, str(visitante.id))

            # Verificar integridad SHA-256 en memoria
            actual_hash = hashlib.sha256(imagen_bytes).hexdigest()
            if not hmac.compare_digest(actual_hash, visitante.foto_hash_sha256):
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
            response['X-Content-Type-Options'] = 'nosniff'
            response['Content-Disposition'] = 'inline; filename="imagen.webp"'
            return response
            
        except ValueError as e:
            logger.error(f"Error descifrando foto: {e}")
            return Response({
                "error": {"code": "DECRYPTION_ERROR", "message": "Error al descifrar la foto.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        except PhotoValidationError as e:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": str(e)}},
                status=status.HTTP_400_BAD_REQUEST,
            )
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
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'get': ['visitantes.ver']}

    def get(self, request, sede_id):
        visitas = (
            Visita.objects.filter(sede_id=sede_id, estado='EN_INSTALACIONES')
            .select_related('sede', 'sede_unidad', 'sede_unidad__area', 'visitante', 'departamento', 'carnet', 'estacionamiento')
            .order_by('-hora_entrada', '-creado_en')
        )
        visitas = apply_scope_filter(visitas, request.user, sede_id=str(sede_id))
        serializer = VisitaListSerializer(visitas, many=True)
        return Response({"data": serializer.data})


class VisitaListView(APIView):
    """Lista paginada de todas las visitas de la sede con filtros."""
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'get': ['visitantes.ver']}

    def get(self, request, sede_id):
        qs = (
            Visita.objects.filter(sede_id=sede_id)
            .select_related('sede', 'sede_unidad', 'sede_unidad__area', 'visitante', 'departamento', 'carnet', 'estacionamiento')
            .order_by('-creado_en')
        )
        qs = apply_scope_filter(qs, request.user, sede_id=str(sede_id))
        
        # Filtros
        estado = request.query_params.get('estado')
        if estado:
            qs = qs.filter(estado=estado)
        
        tipo_ingreso = request.query_params.get('tipo_ingreso')
        if tipo_ingreso:
            qs = qs.filter(tipo_ingreso=tipo_ingreso)
        
        fecha_cita = request.query_params.get('fecha_cita')
        if fecha_cita:
            qs = qs.filter(fecha_cita=fecha_cita)
        
        # Paginación
        try:
            page = int(request.query_params.get('page', 1))
            page_size = int(request.query_params.get('page_size', 50))
        except (TypeError, ValueError):
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Parámetros de paginación inválidos.", "details": []}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if page < 1 or page_size < 1:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Los parámetros page y page_size deben ser mayores o iguales a 1.", "details": []}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        page_size = min(page_size, 200)
        start = (page - 1) * page_size
        end = start + page_size
        
        total = qs.count()
        visitas = qs[start:end]
        
        serializer = VisitaListSerializer(visitas, many=True)
        
        return Response({
            "data": serializer.data,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": (total + page_size - 1) // page_size,
            }
        })


class VisitanteListView(APIView):
    """Lista paginada de visitantes (directorio global)."""
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'get': ['visitantes.ver']}

    def get(self, request, sede_id):
        # Filtrar visitantes que tienen visitas en esta sede
        qs = Visitante.objects.filter(visitas__sede_id=sede_id).distinct().order_by('nombre_completo')
        
        # Filtros opcionales
        q = request.query_params.get('q')
        if q:
            qs = qs.filter(
                models.Q(nombre_completo__icontains=q) |
                models.Q(dni__icontains=q)
            )
        
        # Paginación
        try:
            page = int(request.query_params.get('page', 1))
            page_size = int(request.query_params.get('page_size', 50))
        except (TypeError, ValueError):
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Parámetros de paginación inválidos.", "details": []}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if page < 1 or page_size < 1:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Los parámetros page y page_size deben ser mayores o iguales a 1.", "details": []}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        page_size = min(page_size, 200)
        start = (page - 1) * page_size
        end = start + page_size
        
        total = qs.count()
        visitantes = list(qs[start:end])
        visitante_ids = [v.id for v in visitantes]
        
        # Enriquecer con datos de visitas y última ubicación (sede + departamento)
        from django.db.models import Count
        visitantes_con_visitas = Visitante.objects.filter(id__in=visitante_ids).annotate(
            visitas_totales=Count('visitas', filter=models.Q(visitas__sede_id=sede_id)),
            ultima_visita_fecha=models.Max('visitas__creado_en', filter=models.Q(visitas__sede_id=sede_id))
        )
        visitantes_dict = {v.id: v for v in visitantes_con_visitas}

        # Última visita por visitante en la sede (priorizando EN_INSTALACIONES y luego la más reciente)
        ultimas_visitas = {}
        visitas_recientes = (
            Visita.objects.filter(visitante_id__in=visitante_ids, sede_id=sede_id)
            .select_related('sede', 'departamento', 'carnet')
            .order_by('-creado_en')
        )
        for vis in visitas_recientes:
            existing = ultimas_visitas.get(vis.visitante_id)
            if existing is None or (existing.estado != 'EN_INSTALACIONES' and vis.estado == 'EN_INSTALACIONES'):
                ultimas_visitas[vis.visitante_id] = vis
        
        # Serializar
        data = []
        for v in visitantes:
            v_enriched = visitantes_dict.get(v.id)
            ultima_v = ultimas_visitas.get(v.id)
            data.append({
                'id': str(v.id),
                'dni': v.dni,
                'tipo_documento': v.tipo_documento,
                'nombre_completo': v.nombre_completo,
                'telefono_e164': v.telefono_e164,
                'visitas_totales': v_enriched.visitas_totales if v_enriched else 0,
                'ultima_visita': v_enriched.ultima_visita_fecha.isoformat() if v_enriched and v_enriched.ultima_visita_fecha else None,
                'consentimiento': v.consentimiento_datos,
                'consentimiento_datos': v.consentimiento_datos,
                'bloqueado': False,
                'ultima_sede_id': str(ultima_v.sede_id) if ultima_v and ultima_v.sede_id else None,
                'ultima_sede_codigo': ultima_v.sede.codigo if ultima_v and ultima_v.sede else None,
                'ultima_sede_nombre': ultima_v.sede.nombre if ultima_v and ultima_v.sede else None,
                'ultimo_departamento_id': str(ultima_v.departamento_id) if ultima_v and ultima_v.departamento_id else None,
                'ultimo_departamento_codigo': ultima_v.departamento.codigo if ultima_v and ultima_v.departamento else None,
                'ultimo_departamento_nombre': ultima_v.departamento.nombre if ultima_v and ultima_v.departamento else None,
                'ultimo_anfitrion': ultima_v.anfitrion_nombre if ultima_v else None,
                'ultimo_estado': ultima_v.estado if ultima_v else None,
                'ultimo_carnet': ultima_v.carnet.numero if ultima_v and ultima_v.carnet else None,
            })
        
        return Response({
            "data": data,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": (total + page_size - 1) // page_size,
            }
        })


class VisitaVisitanteListView(APIView):
    """Lista paginada de visitas de un visitante específico."""
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'get': ['visitantes.ver']}

    def get(self, request, sede_id, visitante_id):
        # Verificar que el visitante existe
        try:
            visitante = Visitante.objects.get(id=visitante_id)
        except Visitante.DoesNotExist:
            return Response({"error": {"code": "NOT_FOUND", "message": "Visitante no encontrado.", "details": []}}, status=404)

        qs = (
            Visita.objects.filter(visitante=visitante, sede_id=sede_id)
            .select_related('sede', 'departamento', 'carnet')
            .order_by('-creado_en')
        )
        
        # Paginación
        try:
            page = int(request.query_params.get('page', 1))
            page_size = int(request.query_params.get('page_size', 50))
        except (TypeError, ValueError):
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Parámetros de paginación inválidos.", "details": []}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if page < 1 or page_size < 1:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Los parámetros page y page_size deben ser mayores o iguales a 1.", "details": []}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        page_size = min(page_size, 200)
        start = (page - 1) * page_size
        end = start + page_size
        
        total = qs.count()
        visitas = qs[start:end]
        
        serializer = VisitaListSerializer(visitas, many=True)
        
        return Response({
            "data": serializer.data,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": (total + page_size - 1) // page_size,
            }
        })


class BuscarVisitaView(APIView):
    """Busca visita por DNI o código único de visita."""
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'get': ['visitantes.ver']}

    def get(self, request, sede_id):
        dni = request.query_params.get('dni')
        codigo = request.query_params.get('codigo')

        qs = Visita.objects.filter(sede_id=sede_id).select_related('sede', 'visitante', 'departamento', 'carnet')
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


class EmpresaListCreateView(APIView):
    """
    GET  /api/sedes/{sede_id}/empresas/?q=...  -> Lista/busca empresas de la organización
    POST /api/sedes/{sede_id}/empresas/        -> Registra empresa validando duplicados normalizados
    """
    parser_classes = [JSONParser]
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {
        'get': ['visitantes.ver'],
        'post': ['visitantes.crear'],
    }

    def get(self, request, sede_id):
        try:
            sede = Sede.objects.get(id=sede_id)
        except Sede.DoesNotExist:
            return Response({"error": "Sede no encontrada."}, status=status.HTTP_404_NOT_FOUND)

        qs = Empresa.objects.filter(organizacion=sede.organizacion, activa=True).order_by('nombre')
        q = (request.query_params.get('q') or '').strip()
        if q:
            q_norm = normalizar_nombre_empresa(q)
            from django.db.models import Q
            qs = qs.filter(Q(nombre_normalizado__icontains=q_norm) | Q(rif__icontains=q))
        limit = min(int(request.query_params.get('limit', 50)), 200)
        return Response({"data": EmpresaSerializer(qs[:limit], many=True).data})

    def post(self, request, sede_id):
        try:
            sede = Sede.objects.get(id=sede_id)
        except Sede.DoesNotExist:
            return Response({"error": "Sede no encontrada."}, status=status.HTTP_404_NOT_FOUND)

        nombre = (request.data.get('nombre') or '').strip()
        rif = (request.data.get('rif') or '').strip().upper()
        if not nombre:
            return Response({"error": {"code": "VALIDATION_ERROR", "message": "El nombre de la empresa es obligatorio."}}, status=status.HTTP_400_BAD_REQUEST)

        norm = normalizar_nombre_empresa(nombre)
        existente = Empresa.objects.filter(organizacion=sede.organizacion, nombre_normalizado=norm).first()
        if existente:
            return Response({
                "error": {
                    "code": "DUPLICATE_EMPRESA",
                    "message": f"Ya existe una empresa similar registrada: '{existente.nombre}'. Selecciónela de la lista.",
                },
                "data": EmpresaSerializer(existente).data,
            }, status=status.HTTP_409_CONFLICT)

        empresa = Empresa.objects.create(organizacion=sede.organizacion, nombre=nombre, rif=rif)
        return Response({"data": EmpresaSerializer(empresa).data}, status=status.HTTP_201_CREATED)


def _serialize_vip(visitante, sede_id):
    visita_activa = (
        Visita.objects.filter(visitante=visitante, sede_id=sede_id, estado='EN_INSTALACIONES')
        .select_related('departamento', 'carnet')
        .first()
    )
    carnet_perm = visitante.carnet_permanente
    return {
        'id': str(visitante.id),
        'tipo_documento': visitante.tipo_documento,
        'dni': visitante.dni,
        'nombre_completo': visitante.nombre_completo,
        'telefono_e164': visitante.telefono_e164,
        'cargo_institucional': visitante.cargo_institucional,
        'carnet_permanente': str(carnet_perm.id) if carnet_perm else None,
        'carnet_permanente_numero': carnet_perm.numero if carnet_perm else None,
        'carnet_permanente_sede': str(carnet_perm.sede_id) if carnet_perm else None,
        'en_instalaciones': visita_activa is not None,
        'visita_activa_id': str(visita_activa.id) if visita_activa else None,
        'visita_activa_codigo': visita_activa.codigo_visita if visita_activa else None,
        'visita_activa_entrada': visita_activa.hora_entrada.isoformat() if visita_activa and visita_activa.hora_entrada else None,
        'visita_activa_departamento': visita_activa.departamento.nombre if visita_activa and visita_activa.departamento else None,
        'visita_activa_carnet': visita_activa.carnet.numero if visita_activa and visita_activa.carnet else None,
    }


def _resolve_carnet_for_vip(sede_id, carnet_id=None, carnet_numero=None):
    import uuid as _uuid
    from rest_framework.exceptions import ValidationError as DRFValidationError
    if carnet_id:
        try:
            parsed_id = _uuid.UUID(str(carnet_id))
        except (ValueError, TypeError):
            raise DRFValidationError({"carnet_id": ["El identificador del carnet no es un UUID válido."]})
        return Carnet.objects.filter(id=parsed_id, sede_id=sede_id, activo=True).first()
    if carnet_numero:
        raw = str(carnet_numero).strip().upper()
        c = Carnet.objects.filter(sede_id=sede_id, numero__iexact=raw, activo=True).first()
        if c:
            return c
    return None


class AutoridadVIPListCreateView(APIView):
    """
    GET  /api/sedes/{sede_id}/vip/ -> Lista autoridades VIP (Ministro, Presidente, etc.)
    POST /api/sedes/{sede_id}/vip/ -> Registra o promueve una autoridad VIP con carnet permanente opcional
    """
    parser_classes = [JSONParser]
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {
        'get': ['visitantes.ver'],
        'post': ['visitantes.crear'],
    }

    def get(self, request, sede_id):
        try:
            sede = Sede.objects.get(id=sede_id)
        except Sede.DoesNotExist:
            return Response({"error": {"code": "NOT_FOUND", "message": "Sede no encontrada."}}, status=404)

        vips = (
            Visitante.objects.filter(organizacion=sede.organizacion, es_vip=True)
            .select_related('carnet_permanente')
            .order_by('cargo_institucional', 'nombre_completo')
        )
        return Response({"data": [_serialize_vip(v, sede_id) for v in vips]})

    def post(self, request, sede_id):
        try:
            sede = Sede.objects.get(id=sede_id)
        except Sede.DoesNotExist:
            return Response({"error": {"code": "NOT_FOUND", "message": "Sede no encontrada."}}, status=404)

        tipo_doc = (request.data.get('tipo_documento') or 'V').strip().upper()
        raw_dni = (request.data.get('dni') or '').strip().upper()
        if raw_dni and not raw_dni.startswith(f'{tipo_doc}-'):
            dni = f'{tipo_doc}-{raw_dni.lstrip("VEJGP-")}'
        else:
            dni = raw_dni
        nombre = ' '.join((request.data.get('nombre_completo') or '').split()).upper()
        cargo = ' '.join((request.data.get('cargo_institucional') or '').split()).upper()
        telefono = (request.data.get('telefono_e164') or '+584120000000').strip()
        carnet_id = request.data.get('carnet_id')
        carnet_numero = request.data.get('carnet_numero')

        if not dni or not nombre or not cargo:
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": "Cédula/DNI, nombre completo y cargo institucional son obligatorios."}
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                carnet_obj = None
                if carnet_id or carnet_numero:
                    carnet_obj = _resolve_carnet_for_vip(sede_id, carnet_id=carnet_id, carnet_numero=carnet_numero)
                    if not carnet_obj:
                        return Response({
                            "error": {"code": "NOT_FOUND", "message": "Carnet no encontrado en esta sede."}
                        }, status=status.HTTP_404_NOT_FOUND)
                    if carnet_obj.estado not in ('DISPONIBLE', 'VIP_PERMANENTE'):
                        return Response({
                            "error": {"code": "CARNET_NOT_AVAILABLE", "message": f"El carnet {carnet_obj.numero} está en estado {carnet_obj.estado}."}
                        }, status=status.HTTP_409_CONFLICT)

                visitante, created = Visitante.objects.get_or_create(
                    organizacion=sede.organizacion,
                    dni=dni,
                    defaults={
                        'tipo_documento': tipo_doc,
                        'nombre_completo': nombre,
                        'telefono_e164': telefono,
                        'consentimiento_datos': True,
                        'consentimiento_fecha': timezone.now(),
                        'es_vip': True,
                        'cargo_institucional': cargo,
                        'carnet_permanente': carnet_obj,
                    },
                )
                if not created:
                    if visitante.carnet_permanente and carnet_obj and visitante.carnet_permanente_id != carnet_obj.id:
                        old_c = visitante.carnet_permanente
                        if old_c.estado == 'VIP_PERMANENTE':
                            old_c.estado = 'DISPONIBLE'
                            old_c.save(update_fields=['estado', 'actualizado_en'])
                    visitante.tipo_documento = tipo_doc
                    visitante.nombre_completo = nombre
                    visitante.telefono_e164 = telefono
                    visitante.es_vip = True
                    visitante.cargo_institucional = cargo
                    if carnet_obj is not None:
                        visitante.carnet_permanente = carnet_obj
                    visitante.save()

                if carnet_obj and carnet_obj.estado != 'VIP_PERMANENTE':
                    carnet_obj.estado = 'VIP_PERMANENTE'
                    carnet_obj.save(update_fields=['estado', 'actualizado_en'])

                return Response({"data": _serialize_vip(visitante, sede_id)}, status=status.HTTP_201_CREATED)
        except PhotoValidationError as e:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": str(e)}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            from rest_framework.exceptions import ValidationError as DRFValidationError
            if isinstance(e, DRFValidationError):
                raise
            logger.exception(f"Error creando autoridad VIP: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": str(e)}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class AutoridadVIPDetailView(APIView):
    """
    PATCH  /api/sedes/{sede_id}/vip/{id}/ -> Actualiza datos o carnet permanente VIP
    DELETE /api/sedes/{sede_id}/vip/{id}/ -> Desactiva condición VIP y libera carnet
    """
    parser_classes = [JSONParser]
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {
        'patch': ['visitantes.crear'],
        'delete': ['visitantes.crear'],
    }

    def patch(self, request, sede_id, id):
        try:
            sede = Sede.objects.get(id=sede_id)
            visitante = Visitante.objects.get(id=id, organizacion=sede.organizacion)
        except (Sede.DoesNotExist, Visitante.DoesNotExist):
            return Response({"error": {"code": "NOT_FOUND", "message": "Autoridad VIP no encontrada."}}, status=404)

        with transaction.atomic():
            if 'nombre_completo' in request.data and request.data['nombre_completo']:
                visitante.nombre_completo = ' '.join(str(request.data['nombre_completo']).split()).upper()
            if 'cargo_institucional' in request.data and request.data['cargo_institucional']:
                visitante.cargo_institucional = ' '.join(str(request.data['cargo_institucional']).split()).upper()
            if 'telefono_e164' in request.data and request.data['telefono_e164']:
                visitante.telefono_e164 = str(request.data['telefono_e164']).strip()

            if 'carnet_id' in request.data or 'carnet_numero' in request.data:
                carnet_id = request.data.get('carnet_id')
                carnet_numero = request.data.get('carnet_numero')
                if visitante.carnet_permanente and visitante.carnet_permanente.estado == 'VIP_PERMANENTE':
                    visitante.carnet_permanente.estado = 'DISPONIBLE'
                    visitante.carnet_permanente.save(update_fields=['estado', 'actualizado_en'])
                if carnet_id or carnet_numero:
                    carnet_obj = _resolve_carnet_for_vip(sede_id, carnet_id=carnet_id, carnet_numero=carnet_numero)
                    if not carnet_obj:
                        return Response({"error": {"code": "NOT_FOUND", "message": "Carnet no encontrado en esta sede."}}, status=404)
                    if carnet_obj.estado not in ('DISPONIBLE', 'VIP_PERMANENTE'):
                        return Response({"error": {"code": "CARNET_NOT_AVAILABLE", "message": f"Carnet {carnet_obj.numero} no disponible."}}, status=409)
                    carnet_obj.estado = 'VIP_PERMANENTE'
                    carnet_obj.save(update_fields=['estado', 'actualizado_en'])
                    visitante.carnet_permanente = carnet_obj
                else:
                    visitante.carnet_permanente = None

            visitante.es_vip = True
            visitante.save()
        return Response({"data": _serialize_vip(visitante, sede_id)})

    def delete(self, request, sede_id, id):
        try:
            sede = Sede.objects.get(id=sede_id)
            visitante = Visitante.objects.get(id=id, organizacion=sede.organizacion, es_vip=True)
        except (Sede.DoesNotExist, Visitante.DoesNotExist):
            return Response({"error": {"code": "NOT_FOUND", "message": "Autoridad VIP no encontrada."}}, status=404)

        with transaction.atomic():
            if visitante.carnet_permanente and visitante.carnet_permanente.estado == 'VIP_PERMANENTE':
                visitante.carnet_permanente.estado = 'DISPONIBLE'
                visitante.carnet_permanente.save(update_fields=['estado', 'actualizado_en'])
            visitante.es_vip = False
            visitante.carnet_permanente = None
            visitante.save(update_fields=['es_vip', 'carnet_permanente', 'actualizado_en'])
        return Response(status=status.HTTP_204_NO_CONTENT)


class AutoridadVIPIngresoDirectoView(APIView):
    """
    POST /api/sedes/{sede_id}/vip/{id}/ingreso-directo/
    Registra paso directo (EN_INSTALACIONES) en 1 clic usando el carnet permanente o un carnet indicado.
    """
    parser_classes = [JSONParser]
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'post': ['visitantes.checkin']}

    def post(self, request, sede_id, id):
        try:
            sede = Sede.objects.get(id=sede_id)
            visitante = Visitante.objects.select_related('carnet_permanente').get(
                id=id, organizacion=sede.organizacion, es_vip=True
            )
        except (Sede.DoesNotExist, Visitante.DoesNotExist):
            return Response({"error": {"code": "NOT_FOUND", "message": "Autoridad VIP no encontrada."}}, status=404)

        if Visita.objects.filter(visitante=visitante, sede_id=sede_id, estado='EN_INSTALACIONES').exists():
            return Response({
                "error": {"code": "ALREADY_INSIDE", "message": f"{visitante.nombre_completo} ya tiene un ingreso activo en esta sede."}
            }, status=status.HTTP_409_CONFLICT)

        carnet = None
        if request.data.get('carnet_id') or request.data.get('carnet_numero'):
            carnet = _resolve_carnet_for_vip(
                sede_id,
                carnet_id=request.data.get('carnet_id'),
                carnet_numero=request.data.get('carnet_numero'),
            )
        elif visitante.carnet_permanente and str(visitante.carnet_permanente.sede_id) == str(sede_id):
            carnet = visitante.carnet_permanente

        if not carnet:
            return Response({
                "error": {"code": "CARNET_REQUIRED", "message": "Asigne un carnet permanente o indique un carnet para el pase directo."}
            }, status=status.HTTP_400_BAD_REQUEST)

        depto = None
        if request.data.get('departamento_id'):
            depto = Departamento.objects.filter(id=request.data['departamento_id'], sede_id=sede_id, activo=True).first()
        if not depto:
            depto = (
                Departamento.objects.filter(sede_id=sede_id, activo=True, nombre__icontains='presiden').first()
                or Departamento.objects.filter(sede_id=sede_id, activo=True, nombre__icontains='despacho').first()
                or Departamento.objects.filter(sede_id=sede_id, activo=True).first()
            )
        if not depto:
            return Response({
                "error": {"code": "NO_DEPARTAMENTO", "message": "No hay departamentos activos en esta sede."}
            }, status=status.HTTP_400_BAD_REQUEST)

        now = timezone.now()
        with transaction.atomic():
            visitante = Visitante.objects.select_for_update().get(id=visitante.id)
            if Visita.objects.filter(visitante=visitante, sede_id=sede_id, estado='EN_INSTALACIONES').exists():
                return Response({
                    "error": {"code": "ALREADY_INSIDE", "message": f"{visitante.nombre_completo} ya tiene un ingreso activo en esta sede."}
                }, status=status.HTTP_409_CONFLICT)

            if carnet.estado == 'DISPONIBLE':
                carnet.estado = 'ASIGNADO'
                carnet.save(update_fields=['estado', 'actualizado_en'])

            visita = Visita.objects.create(
                sede=sede,
                visitante=visitante,
                departamento=depto,
                anfitrion_nombre=request.data.get('anfitrion_nombre') or f"DESPACHO / {visitante.cargo_institucional}",
                motivo_categoria='PERSONAL',
                fecha_cita=now.date(),
                hora_entrada=now,
                estado='EN_INSTALACIONES',
                tipo_ingreso=request.data.get('tipo_ingreso') or 'PEATONAL',
                numero_acompanantes=int(request.data.get('numero_acompanantes') or 0),
                carnet=carnet,
                hora_asignacion_carnet=now,
                observaciones_recepcion=f"ACCESO DIRECTO AUTORIDAD VIP ({visitante.cargo_institucional})",
                creado_por=request.user,
            )

            log_audit(
                request,
                action=AuditAction.CHECK_IN,
                entidad=AuditEntity.VISITA,
                entidad_id=visita.id,
                datos_nuevos={
                    'codigo_visita': visita.codigo_visita,
                    'vip': True,
                    'cargo': visitante.cargo_institucional,
                    'carnet': carnet.numero,
                },
            )

        return Response({
            "data": {
                "vip": _serialize_vip(visitante, sede_id),
                "visita": VisitaSerializer(visita).data,
            }
        }, status=status.HTTP_201_CREATED)


class AutoridadVIPSalidaDirectaView(APIView):
    """
    POST /api/sedes/{sede_id}/vip/{id}/salida-directa/
    Registra salida de autoridad VIP manteniendo su carnet permanente en VIP_PERMANENTE.
    """
    parser_classes = [JSONParser]
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'post': ['visitantes.checkout']}

    def post(self, request, sede_id, id):
        try:
            sede = Sede.objects.get(id=sede_id)
            visitante = Visitante.objects.select_related('carnet_permanente').get(
                id=id, organizacion=sede.organizacion, es_vip=True
            )
        except (Sede.DoesNotExist, Visitante.DoesNotExist):
            return Response({"error": {"code": "NOT_FOUND", "message": "Autoridad VIP no encontrada."}}, status=404)

        visita = (
            Visita.objects.filter(visitante=visitante, sede_id=sede_id, estado='EN_INSTALACIONES')
            .select_related('carnet')
            .first()
        )
        if not visita:
            return Response({"error": {"code": "NOT_FOUND", "message": "La autoridad no tiene ingreso activo en esta sede."}}, status=404)

        now = timezone.now()
        with transaction.atomic():
            visita.estado = 'FINALIZADA'
            visita.hora_salida = now
            visita.hora_devolucion_carnet = now
            visita.cerrado_por = request.user
            visita.save(update_fields=['estado', 'hora_salida', 'hora_devolucion_carnet', 'cerrado_por', 'actualizado_en'])

            if visita.carnet and visita.carnet.estado == 'ASIGNADO':
                # Si NO es carnet permanente VIP, devolverlo a DISPONIBLE
                if not (visitante.carnet_permanente_id and visitante.carnet_permanente_id == visita.carnet_id):
                    visita.carnet.estado = 'DISPONIBLE'
                    visita.carnet.save(update_fields=['estado', 'actualizado_en'])

        return Response({"data": _serialize_vip(visitante, sede_id)}, status=status.HTTP_200_OK)


class VehiculoCatalogoView(APIView):
    """
    GET /api/sedes/{sede_id}/vehiculos/catalogo/?tipo_vehiculo=MOTO
    POST /api/sedes/{sede_id}/vehiculos/catalogo/  -> Crea/activa marca y modelo
    Retorna el catálogo estructurado de Tipos de Vehículo -> Marcas -> Modelos.
    """
    parser_classes = [JSONParser]
    permission_classes = [IsAuthenticated]

    def get(self, request, sede_id):
        tipo = (request.query_params.get('tipo_vehiculo') or '').strip().upper()
        qs = MarcaVehiculo.objects.filter(activa=True).prefetch_related(
            models.Prefetch('modelos', queryset=ModeloVehiculo.objects.filter(activo=True).order_by('nombre'))
        ).order_by('tipo_vehiculo', 'nombre')
        if tipo:
            qs = qs.filter(tipo_vehiculo=tipo)

        tipos = [{"value": code, "label": label} for code, label in MarcaVehiculo.TIPOS_VEHICULO]
        marcas = [
            {
                "id": str(m.id),
                "tipo_vehiculo": m.tipo_vehiculo,
                "nombre": m.nombre,
                "modelos": [{"id": str(mod.id), "nombre": mod.nombre} for mod in m.modelos.all()],
            }
            for m in qs
        ]
        return Response({"data": {"tipos": tipos, "marcas": marcas}}, status=status.HTTP_200_OK)

    def post(self, request, sede_id):
        tipo = (request.data.get('tipo_vehiculo') or 'AUTOMOVIL').strip().upper()
        valid_tipos = {code for code, _ in MarcaVehiculo.TIPOS_VEHICULO}
        if tipo not in valid_tipos:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Tipo de vehículo inválido."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        marca_nombre = ' '.join((request.data.get('marca') or '').split())
        modelo_nombre = ' '.join((request.data.get('modelo') or '').split())
        if not marca_nombre:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "La marca es obligatoria."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        marca, _ = MarcaVehiculo.objects.get_or_create(
            tipo_vehiculo=tipo,
            nombre__iexact=marca_nombre,
            defaults={'nombre': marca_nombre, 'activa': True},
        ) if MarcaVehiculo.objects.filter(tipo_vehiculo=tipo, nombre__iexact=marca_nombre).exists() else (
            MarcaVehiculo.objects.create(tipo_vehiculo=tipo, nombre=marca_nombre, activa=True), True
        )
        if not marca.activa:
            marca.activa = True
            marca.save(update_fields=['activa', 'actualizado_en'])

        modelo_data = None
        if modelo_nombre:
            existing_mod = ModeloVehiculo.objects.filter(marca=marca, nombre__iexact=modelo_nombre).first()
            if existing_mod:
                if not existing_mod.activo:
                    existing_mod.activo = True
                    existing_mod.save(update_fields=['activo', 'actualizado_en'])
                modelo = existing_mod
            else:
                modelo = ModeloVehiculo.objects.create(marca=marca, nombre=modelo_nombre, activo=True)
            modelo_data = {"id": str(modelo.id), "nombre": modelo.nombre}

        return Response(
            {
                "data": {
                    "marca": {"id": str(marca.id), "tipo_vehiculo": marca.tipo_vehiculo, "nombre": marca.nombre},
                    "modelo": modelo_data,
                }
            },
            status=status.HTTP_201_CREATED,
        )