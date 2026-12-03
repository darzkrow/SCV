"""
Endpoints de Garita Offline-First (10s Entrada / 3-5s Salida),
Seed Nacional, Sincronización Outbox y KPIs segmentados con Redis.
"""
import uuid
import logging
from datetime import timedelta

from django.core.cache import cache
from django.db import transaction
from django.db.models import Prefetch
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import status
from rest_framework.parsers import JSONParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.badges.models import Carnet
from apps.core.permissions import (
    HasSedePermission,
    apply_scope_filter,
    get_descendant_sede_ids,
    resolve_user_scope,
)
from apps.tenants.models import ConfiguracionSede, Departamento, Sede, SedeUnidad
from apps.visitors.cedula_api import (
    FOUND as CEDULA_FOUND,
    RATE_LIMITED as CEDULA_RATE_LIMITED,
    lookup_cedula,
)
from apps.visitors.models import (
    Empresa,
    MarcaVehiculo,
    ModeloVehiculo,
    OutboxSyncLog,
    SeedNacionalPadron,
    Visita,
    Visitante,
)

logger = logging.getLogger('scgv.garita')


def _normalize_cedula(raw: str) -> str:
    clean = (raw or '').strip().upper().replace(' ', '')
    if not clean:
        return ''
    if '-' in clean and clean[0] in ('V', 'E', 'P', 'J', 'G'):
        return clean
    digits = ''.join(ch for ch in clean if ch.isdigit())
    return f"V-{digits}" if digits else clean


def _invalidate_kpi_cache(sede: Sede, area_id: str | None = None):
    keys = ['kpi:global', f'kpi:sede:{sede.id}']
    if sede.estado:
        keys.append(f'kpi:estado:{sede.estado}')
    if area_id:
        keys.append(f'kpi:area:{area_id}')
    cache.delete_many(keys)


class SeedNacionalLookupView(APIView):
    """
    GET /api/sedes/{sede_id}/seed-nacional/{cedula}/
    Consulta rápida al Padrón/Seed Nacional (Redis -> Tabla local -> Directorio visitantes).
    """
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'get': ['visitantes.ver', 'visitantes.checkin', 'visitantes.crear']}

    def get(self, request, sede_id, cedula):
        norm = _normalize_cedula(cedula)
        if not norm:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Cédula inválida."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        cache_key = f"seed:nacional:{norm}"
        cached = cache.get(cache_key)
        if cached:
            return Response({"data": cached, "source": "redis"})

        padron = SeedNacionalPadron.objects.filter(cedula=norm).first()
        if padron:
            data = {
                "cedula": padron.cedula,
                "tipo_doc": padron.tipo_doc,
                "nombres": padron.nombres,
                "apellidos": padron.apellidos,
                "nombre_completo": f"{padron.nombres} {padron.apellidos}".strip(),
            }
            cache.set(cache_key, data, timeout=3600)
            return Response({"data": data, "source": "seed_nacional"})

        vis = Visitante.objects.filter(dni=norm).first()
        if vis:
            parts = (vis.nombre_completo or '').split()
            mid = max(1, len(parts) // 2)
            data = {
                "cedula": vis.dni,
                "tipo_doc": vis.tipo_documento,
                "nombres": ' '.join(parts[:mid]),
                "apellidos": ' '.join(parts[mid:]),
                "nombre_completo": vis.nombre_completo,
            }
            cache.set(cache_key, data, timeout=1800)
            return Response({"data": data, "source": "directorio_local"})

        # Último recurso: caché SQLite local / API Cedula.com.ve (respeta 70 consultas/hora)
        estado, data, fuente = lookup_cedula(norm)
        if estado == CEDULA_FOUND:
            # Se replica en el padrón local para que viaje en el bundle offline de Garita
            SeedNacionalPadron.objects.update_or_create(
                cedula=data['cedula'],
                defaults={
                    'tipo_doc': data['tipo_doc'],
                    'nombres': data['nombres'],
                    'apellidos': data['apellidos'],
                },
            )
            cache.set(cache_key, data, timeout=3600)
            return Response({"data": data, "source": fuente})
        if estado == CEDULA_RATE_LIMITED:
            return Response(
                {"error": {
                    "code": "RATE_LIMITED",
                    "message": "Límite horario de consultas de cédula alcanzado. Ingrese el nombre manualmente.",
                }},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        return Response(
            {"error": {"code": "NOT_FOUND", "message": "Cédula no encontrada en Seed Nacional."}},
            status=status.HTTP_404_NOT_FOUND,
        )


class GaritaBundleView(APIView):
    """
    GET /api/sedes/{sede_id}/garita/bundle/
    Descarga el paquete aislado de esta sede y sus hijos para operar 100% offline.
    """
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'get': ['visitantes.ver', 'visitantes.checkin']}

    def get(self, request, sede_id):
        try:
            sede = Sede.objects.get(id=sede_id, activa=True)
        except Sede.DoesNotExist:
            return Response({"error": {"code": "NOT_FOUND", "message": "Sede no encontrada."}}, status=404)

        sede_ids = get_descendant_sede_ids(str(sede.id))
        hoy = timezone.localdate()

        pre_regs = (
            Visita.objects.filter(sede_id__in=sede_ids, estado='PRE_REGISTRADO', fecha_cita=hoy)
            .select_related('visitante', 'departamento', 'sede_unidad')
            .order_by('hora_cita_estimada', 'creado_en')[:500]
        )
        activas = (
            Visita.objects.filter(sede_id__in=sede_ids, estado='EN_INSTALACIONES')
            .select_related('visitante', 'departamento', 'sede_unidad', 'carnet')
            .order_by('-hora_entrada')[:500]
        )
        carnets = Carnet.objects.filter(sede_id__in=sede_ids, activo=True).order_by('numero')
        unidades = SedeUnidad.objects.filter(sede_id__in=sede_ids, activa=True).select_related('area')
        deptos = Departamento.objects.filter(sede_id__in=sede_ids, activo=True).order_by('nombre')
        seed_rows = SeedNacionalPadron.objects.all().order_by('-actualizado_en')[:1000]
        marcas_vehiculo = MarcaVehiculo.objects.filter(activa=True).prefetch_related(
            Prefetch('modelos', queryset=ModeloVehiculo.objects.filter(activo=True).order_by('nombre'))
        ).order_by('tipo_vehiculo', 'nombre')

        return Response({
            "data": {
                "sede": {
                    "id": str(sede.id),
                    "codigo": sede.codigo,
                    "nombre": sede.nombre,
                    "estado": sede.estado,
                    "sede_ids_alcance": sede_ids,
                },
                "sync_ts": timezone.now().isoformat(),
                "pre_registros_hoy": [
                    {
                        "id": str(v.id),
                        "codigo_visita": v.codigo_visita,
                        "cedula": v.visitante.dni,
                        "nombre_completo": v.visitante.nombre_completo,
                        "sede_id": str(v.sede_id),
                        "departamento_id": str(v.departamento_id),
                        "departamento_nombre": v.departamento.nombre,
                        "sede_unidad_id": str(v.sede_unidad_id) if v.sede_unidad_id else None,
                        "anfitrion_nombre": v.anfitrion_nombre,
                        "motivo_categoria": v.motivo_categoria,
                        "placa_vehiculo": v.placa_vehiculo,
                        "vehiculo_marca_modelo": v.vehiculo_marca_modelo,
                        "vehiculo_color": v.vehiculo_color,
                        "tipo_ingreso": v.tipo_ingreso,
                    }
                    for v in pre_regs
                ],
                "visitas_activas": [
                    {
                        "id": str(v.id),
                        "codigo_visita": v.codigo_visita,
                        "visitante_id": str(v.visitante_id),
                        "cedula": v.visitante.dni,
                        "nombre_completo": v.visitante.nombre_completo,
                        "sede_id": str(v.sede_id),
                        "departamento_nombre": v.departamento.nombre,
                        "sede_unidad_id": str(v.sede_unidad_id) if v.sede_unidad_id else None,
                        "carnet_id": str(v.carnet_id) if v.carnet_id else None,
                        "carnet_numero": v.carnet.numero if v.carnet else None,
                        "placa_vehiculo": v.placa_vehiculo,
                        "vehiculo_marca_modelo": v.vehiculo_marca_modelo,
                        "vehiculo_color": v.vehiculo_color,
                        "rol_vehiculo": v.rol_vehiculo,
                        "grupo_vehiculo_id": str(v.grupo_vehiculo_id) if v.grupo_vehiculo_id else None,
                        "equipos_declarados": v.equipos_declarados or [],
                        "hora_entrada": v.hora_entrada.isoformat() if v.hora_entrada else None,
                    }
                    for v in activas
                ],
                "carnets": [
                    {
                        "id": str(c.id),
                        "sede_id": str(c.sede_id),
                        "numero": c.numero,
                        "estado": c.estado,
                    }
                    for c in carnets
                ],
                "sede_unidades": [
                    {
                        "id": str(u.id),
                        "sede_id": str(u.sede_id),
                        "area_id": str(u.area_id),
                        "area_nombre": u.area.nombre,
                        "naturaleza": u.area.naturaleza,
                        "nombre_local": u.nombre_local,
                    }
                    for u in unidades
                ],
                "departamentos": [
                    {"id": str(d.id), "sede_id": str(d.sede_id), "nombre": d.nombre}
                    for d in deptos
                ],
                "seed_local": [
                    {
                        "cedula": s.cedula,
                        "tipo_doc": s.tipo_doc,
                        "nombres": s.nombres,
                        "apellidos": s.apellidos,
                        "nombre_completo": f"{s.nombres} {s.apellidos}".strip(),
                    }
                    for s in seed_rows
                ],
                "vehiculos_catalogo": {
                    "tipos": [
                        {"value": code, "label": label}
                        for code, label in MarcaVehiculo.TIPOS_VEHICULO
                    ],
                    "marcas": [
                        {
                            "id": str(m.id),
                            "tipo_vehiculo": m.tipo_vehiculo,
                            "nombre": m.nombre,
                            "modelos": [
                                {"id": str(mod.id), "nombre": mod.nombre}
                                for mod in m.modelos.all()
                            ],
                        }
                        for m in marcas_vehiculo
                    ],
                },
                "empresas": [
                    {"id": str(e.id), "nombre": e.nombre, "rif": e.rif}
                    for e in Empresa.objects.filter(organizacion=sede.organizacion, activa=True).order_by('nombre')
                ],
            }
        })


class OutboxSyncView(APIView):
    """
    POST /api/sedes/{sede_id}/sync/outbox/
    Procesa lotes de eventos offline (CHECK_IN, CHECK_OUT, CIERRE_GRUPAL, INCIDENCIA_CARNET)
    con idempotencia por evento_id en Redis + PostgreSQL y detección de conflictos.
    """
    parser_classes = [JSONParser]
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'post': ['visitantes.checkin', 'visitantes.checkout']}

    def post(self, request, sede_id):
        try:
            sede = Sede.objects.get(id=sede_id, activa=True)
        except Sede.DoesNotExist:
            return Response({"error": {"code": "NOT_FOUND", "message": "Sede no encontrada."}}, status=404)

        MAX_OUTBOX_BATCH = 200
        eventos = request.data.get('eventos')
        if not isinstance(eventos, list):
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Se requiere la lista 'eventos'."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(eventos) > MAX_OUTBOX_BATCH:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": f"El lote excede el máximo permitido ({MAX_OUTBOX_BATCH} eventos)."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        resultados = []
        for ev in eventos:
            ev_id_raw = ev.get('evento_id')
            tipo = ev.get('tipo_evento', '')
            payload = ev.get('payload') or {}
            ts_local = parse_datetime(str(ev.get('timestamp_local') or '')) or timezone.now()

            try:
                ev_uuid = uuid.UUID(str(ev_id_raw))
            except (ValueError, TypeError):
                resultados.append({"evento_id": ev_id_raw, "estado": "REJECTED", "detalle": "evento_id UUID inválido"})
                continue

            dedup_key = f"outbox:dedup:{ev_uuid}"
            if cache.get(dedup_key) or OutboxSyncLog.objects.filter(evento_id=ev_uuid).exists():
                resultados.append({"evento_id": str(ev_uuid), "estado": "SYNCED", "detalle": "Idempotente (ya procesado)"})
                continue

            estado_sync = 'SYNCED'
            detalle = ''
            try:
                with transaction.atomic():
                    if tipo == 'CHECK_IN':
                        estado_sync, detalle = self._process_checkin(sede, request.user, payload, ts_local)
                    elif tipo in ('CHECK_OUT', 'INCIDENCIA_CARNET'):
                        estado_sync, detalle = self._process_checkout(sede, request.user, payload, ts_local, tipo)
                    elif tipo == 'CIERRE_GRUPAL':
                        estado_sync, detalle = self._process_group_checkout(sede, request.user, payload, ts_local)
                    else:
                        estado_sync = 'REJECTED'
                        detalle = f"Tipo de evento no soportado: {tipo}"

                    OutboxSyncLog.objects.create(
                        evento_id=ev_uuid,
                        sede=sede,
                        usuario=request.user,
                        tipo_evento=tipo,
                        payload=payload,
                        estado_sync=estado_sync,
                        detalle_conflicto=detalle,
                        timestamp_local=ts_local,
                    )
                cache.set(dedup_key, 1, timeout=86400)
                _invalidate_kpi_cache(sede)
            except Exception as exc:
                logger.exception("Error procesando evento outbox %s: %s", ev_uuid, exc)
                estado_sync = 'REJECTED'
                detalle = 'Error procesando evento.'

            resultados.append({"evento_id": str(ev_uuid), "estado": estado_sync, "detalle": detalle})

        return Response({"data": {"resultados": resultados}})

    def _process_checkin(self, sede, user, payload, ts_local):
        cedula = _normalize_cedula(payload.get('cedula', ''))
        if not cedula:
            return 'REJECTED', 'Cédula requerida'

        nombre = ' '.join(str(payload.get('nombre_completo') or 'VISITANTE CONTINGENCIA').split()).upper()
        tipo_doc = cedula.split('-')[0] if '-' in cedula else 'V'
        visitante, _ = Visitante.objects.get_or_create(
            organizacion=sede.organizacion,
            dni=cedula,
            defaults={
                'tipo_documento': tipo_doc,
                'nombre_completo': nombre,
                'telefono_e164': payload.get('telefono') or '+584120000000',
                'consentimiento_datos': True,
                'consentimiento_fecha': ts_local,
            },
        )

        # Anti-passback: si ya tiene visita abierta, marcar conflicto conciliado
        if Visita.objects.filter(sede=sede, visitante=visitante, estado='EN_INSTALACIONES').exists():
            return 'CONFLICT', f'El visitante {cedula} ya tenía una visita activa en esta sede.'

        depto = (
            Departamento.objects.filter(id=payload.get('departamento_id'), sede=sede).first()
            or Departamento.objects.filter(sede=sede, activo=True).first()
        )
        if not depto:
            return 'REJECTED', 'No existe departamento activo en la sede'

        carnet = None
        carnet_num = (payload.get('carnet_numero') or '').strip()
        if payload.get('carnet_id'):
            carnet = Carnet.objects.select_for_update().filter(id=payload['carnet_id'], sede=sede).first()
        elif carnet_num:
            carnet = Carnet.objects.select_for_update().filter(numero__iexact=carnet_num, sede=sede).first()

        conflict_msg = ''
        if carnet and carnet.estado != 'DISPONIBLE':
            conflict_msg = f'Carnet {carnet.numero} ya estaba en estado {carnet.estado}; entrada registrada sin carnet exclusivo.'
            carnet = None
        elif carnet:
            carnet.estado = 'ASIGNADO'
            carnet.save(update_fields=['estado', 'actualizado_en'])

        sede_unidad_id = payload.get('sede_unidad_id')
        sede_unidad = SedeUnidad.objects.filter(id=sede_unidad_id, sede=sede).first() if sede_unidad_id else None

        empresa_obj = None
        if payload.get('empresa_id'):
            empresa_obj = Empresa.objects.filter(id=payload['empresa_id'], organizacion=sede.organizacion).first()
        empresa_nombre = (payload.get('empresa_procedencia') or '').strip()
        if empresa_obj and not empresa_nombre:
            empresa_nombre = empresa_obj.nombre

        # Si proviene de un Pre-Registro existente, promoverlo a EN_INSTALACIONES para que no siga apareciendo pendiente
        pre_reg_visita = None
        if payload.get('pre_registro_id'):
            pre_reg_visita = Visita.objects.filter(
                id=payload['pre_registro_id'], sede=sede, estado='PRE_REGISTRADO'
            ).first()
        if not pre_reg_visita:
            pre_reg_visita = Visita.objects.filter(
                sede=sede, visitante=visitante, estado='PRE_REGISTRADO', fecha_cita=ts_local.date()
            ).first()

        visita_fields = dict(
            departamento=depto,
            sede_unidad=sede_unidad,
            anfitrion_nombre=payload.get('anfitrion_nombre') or 'Oficina Receptora',
            motivo_categoria=payload.get('motivo_categoria') or 'PERSONAL',
            empresa=empresa_obj,
            empresa_procedencia=empresa_nombre[:150],
            familiar_de_empleado=(payload.get('familiar_de_empleado') or '').strip()[:150],
            parentesco=(payload.get('parentesco') or '').strip()[:60],
            origen=payload.get('origen') or ('PREREGISTRO' if pre_reg_visita else 'CONTINGENCIA'),
            hora_entrada=ts_local,
            estado='EN_INSTALACIONES',
            tipo_ingreso='VEHICULAR' if payload.get('placa_vehiculo') else 'PEATONAL',
            placa_vehiculo=(payload.get('placa_vehiculo') or '').upper(),
            vehiculo_marca_modelo=(payload.get('vehiculo_marca_modelo') or '').strip().upper()[:80],
            vehiculo_color=(payload.get('vehiculo_color') or '').strip().upper()[:40],
            rol_vehiculo=payload.get('rol_vehiculo') or 'N/A',
            grupo_vehiculo_id=payload.get('grupo_vehiculo_id') or None,
            equipos_declarados=payload.get('equipos_declarados') or [],
            carnet=carnet,
            hora_asignacion_carnet=ts_local if carnet else None,
            creado_offline=True,
        )

        if pre_reg_visita:
            for k, v in visita_fields.items():
                setattr(pre_reg_visita, k, v)
            pre_reg_visita.save()
            visita_obj = pre_reg_visita
        else:
            visita_kwargs = dict(
                sede=sede,
                visitante=visitante,
                fecha_cita=ts_local.date(),
                creado_por=user,
                **visita_fields,
            )
            if payload.get('visita_id'):
                visita_kwargs['id'] = uuid.UUID(str(payload['visita_id']))
            visita_obj = Visita.objects.create(**visita_kwargs)

        from apps.notifications.webpush import notificar_llegada_en_sede
        notificar_llegada_en_sede(visita_obj)

        # Foto opcional enviada desde Garita (base64 data URL o base64 puro)
        foto_b64 = payload.get('foto_base64')
        if foto_b64 and isinstance(foto_b64, str):
            try:
                import base64
                from django.core.files.base import ContentFile
                from apps.core.services import sanitizar_y_cifrar_foto

                raw_b64 = foto_b64.split(',', 1)[1] if ',' in foto_b64 else foto_b64
                img_bytes = base64.b64decode(raw_b64)
                if img_bytes:
                    file_obj = ContentFile(img_bytes, name='garita_foto.jpg')
                    storage_path, file_hash = sanitizar_y_cifrar_foto(file_obj, str(visitante.id))
                    visitante.foto_storage_path = storage_path
                    visitante.foto_hash_sha256 = file_hash
                    visitante.foto_actualizada_en = timezone.now()
                    visitante.save(update_fields=['foto_storage_path', 'foto_hash_sha256', 'foto_actualizada_en', 'actualizado_en'])
            except Exception as exc:
                logger.warning('No se pudo procesar foto_base64 en OutboxSyncView: %s', exc)

        return ('CONFLICT', conflict_msg) if conflict_msg else ('SYNCED', '')

    def _liberar_estacionamiento(self, visita, ts_local):
        est = getattr(visita, 'estacionamiento', None)
        if est and est.estado == 'OCUPADO':
            est.estado = 'LIBERADO'
            est.hora_liberacion = ts_local
            est.save(update_fields=['estado', 'hora_liberacion', 'actualizado_en'])

    def _checkout_single_visita(self, sede, user, visita, ts_local, tipo):
        if visita.estado != 'EN_INSTALACIONES':
            return 'SYNCED', 'Ya cerrada administrativamente'

        visita.estado = 'FINALIZADA'
        visita.hora_salida = ts_local
        visita.hora_devolucion_carnet = ts_local
        visita.cerrado_por = user
        visita.save(update_fields=['estado', 'hora_salida', 'hora_devolucion_carnet', 'cerrado_por', 'actualizado_en'])
        self._liberar_estacionamiento(visita, ts_local)

        if visita.carnet and visita.carnet.estado == 'ASIGNADO':
            visita.carnet.estado = 'EXTRAVIADO' if tipo == 'INCIDENCIA_CARNET' else 'DISPONIBLE'
            visita.carnet.save(update_fields=['estado', 'actualizado_en'])

            if tipo == 'INCIDENCIA_CARNET':
                from apps.novedades.services.turno_service import TurnoService
                inv = TurnoService.obtener_inventario_carnets(str(sede.id))
                TurnoService.asentar_entrada_automatica(
                    sede_id=str(sede.id),
                    usuario_id=str(user.id) if user else None,
                    tipo='incidente',
                    severidad='critico',
                    descripcion=(
                        f"INCIDENCIA DE CARNET EN GARITA ({visita.carnet.numero}): visitante "
                        f"{visita.visitante.nombre_completo} ({visita.visitante.dni}) se retiró sin devolver el carnet. "
                        f"Inventario disponible actual: {inv['disponibles']} de {inv['total']} carnets activos."
                    ),
                    acciones_tomadas=f"Carnet {visita.carnet.numero} marcado automáticamente como EXTRAVIADO.",
                )

        return 'SYNCED', ''

    def _process_checkout(self, sede, user, payload, ts_local, tipo):
        visita_ids = payload.get('visita_ids')
        if isinstance(visita_ids, list) and visita_ids:
            qs = Visita.objects.filter(id__in=visita_ids, sede=sede).select_related('carnet', 'visitante', 'estacionamiento')
            if not qs.exists():
                return 'CONFLICT', 'Visitas no encontradas o ya finalizadas previamente'
            for v in qs:
                self._checkout_single_visita(sede, user, v, ts_local, tipo)
            return 'SYNCED', f'{qs.count()} salidas procesadas'

        visita = None
        if payload.get('visita_id'):
            visita = Visita.objects.filter(id=payload['visita_id'], sede=sede).select_related('carnet', 'visitante', 'estacionamiento').first()
        if not visita and payload.get('cedula'):
            norm = _normalize_cedula(payload['cedula'])
            visita = Visita.objects.filter(sede=sede, visitante__dni=norm, estado='EN_INSTALACIONES').select_related('carnet', 'visitante', 'estacionamiento').first()

        if not visita:
            return 'CONFLICT', 'Visita no encontrada o ya finalizada previamente'
        return self._checkout_single_visita(sede, user, visita, ts_local, tipo)

    def _process_group_checkout(self, sede, user, payload, ts_local):
        ids = payload.get('visita_ids') or []
        for vid in ids:
            self._process_checkout(sede, user, {'visita_id': vid}, ts_local, 'CHECK_OUT')
        return 'SYNCED', f'{len(ids)} salidas procesadas'


class SalidaGrupalView(APIView):
    """
    POST /api/sedes/{sede_id}/visitas/salida-grupal/
    Cierre simultáneo en 1 toque para ocupantes de un vehículo o múltiples visitas.
    """
    parser_classes = [JSONParser]
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'post': ['visitantes.checkout']}

    def post(self, request, sede_id):
        try:
            sede = Sede.objects.get(id=sede_id)
        except Sede.DoesNotExist:
            return Response({"error": {"code": "NOT_FOUND", "message": "Sede no encontrada."}}, status=404)

        visita_ids = request.data.get('visita_ids') or []
        grupo_id = request.data.get('grupo_vehiculo_id')
        carnet_extraviado = bool(request.data.get('carnet_extraviado', False))
        motivo_incidencia = request.data.get('motivo_incidencia', '')

        qs = Visita.objects.filter(sede_id=sede_id, estado='EN_INSTALACIONES').select_related('carnet', 'estacionamiento')
        if visita_ids:
            qs = qs.filter(id__in=visita_ids)
        elif grupo_id:
            qs = qs.filter(grupo_vehiculo_id=grupo_id)
        else:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Indique visita_ids o grupo_vehiculo_id."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        now = timezone.now()
        cerradas = 0
        with transaction.atomic():
            for v in qs:
                v.estado = 'FINALIZADA'
                v.hora_salida = now
                v.hora_devolucion_carnet = now
                v.cerrado_por = request.user
                if motivo_incidencia:
                    v.observaciones_seguridad = f"{v.observaciones_seguridad} | {motivo_incidencia}".strip(' |')
                v.save(update_fields=['estado', 'hora_salida', 'hora_devolucion_carnet', 'cerrado_por', 'observaciones_seguridad', 'actualizado_en'])
                est = getattr(v, 'estacionamiento', None)
                if est and est.estado == 'OCUPADO':
                    est.estado = 'LIBERADO'
                    est.hora_liberacion = now
                    est.save(update_fields=['estado', 'hora_liberacion', 'actualizado_en'])
                if v.carnet and v.carnet.estado == 'ASIGNADO':
                    v.carnet.estado = 'EXTRAVIADO' if carnet_extraviado else 'DISPONIBLE'
                    v.carnet.save(update_fields=['estado', 'actualizado_en'])
                cerradas += 1

        _invalidate_kpi_cache(sede)
        return Response({"data": {"cerradas": cerradas, "carnet_extraviado": carnet_extraviado}})


def _parse_bool_config(val, default=True) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, dict) and 'activa' in val:
        return bool(val['activa'])
    if isinstance(val, str):
        return val.strip().lower() in ('true', '1', 'si', 'yes', 'on')
    return default


def get_alerta_estadia_settings(sede_id) -> dict:
    """Obtiene si la alerta de estadía está activa y su umbral en minutos para la sede."""
    activa = True
    tiempo_max_minutos = 120
    try:
        configs = {
            c.clave: c.valor
            for c in ConfiguracionSede.objects.filter(
                sede_id=sede_id,
                clave__in=['ALERTA_ESTADIA_ACTIVA', 'TIEMPO_MAX_VISITA_MIN'],
            )
        }
        if 'ALERTA_ESTADIA_ACTIVA' in configs:
            activa = _parse_bool_config(configs['ALERTA_ESTADIA_ACTIVA'], default=True)
        if 'TIEMPO_MAX_VISITA_MIN' in configs:
            raw_min = configs['TIEMPO_MAX_VISITA_MIN']
            if isinstance(raw_min, dict) and 'minutos' in raw_min:
                raw_min = raw_min['minutos']
            tiempo_max_minutos = max(15, min(1440, int(raw_min)))
    except Exception:
        pass
    return {'activa': activa, 'tiempo_max_minutos': tiempo_max_minutos}


class KpisResumenView(APIView):
    """
    GET /api/sedes/{sede_id}/kpis/resumen/
    KPIs segmentados automáticamente por alcance (GLOBAL, ESTADO, SEDE, AREA_FUNCIONAL, OFICINA_LOCAL)
    y cacheados en Redis por 15-30s.
    """
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'get': ['visitantes.ver']}

    def get(self, request, sede_id):
        scope = resolve_user_scope(request.user, sede_id=str(sede_id))
        tipo = scope['tipo_alcance']

        if tipo == 'GLOBAL':
            cache_key = 'kpi:global'
        elif tipo == 'ESTADO':
            cache_key = f"kpi:estado:{scope.get('estado', '')}"
        elif tipo == 'AREA_FUNCIONAL':
            cache_key = f"kpi:area:{scope.get('area_id', '')}"
        elif tipo == 'OFICINA_LOCAL':
            cache_key = f"kpi:unidad:{scope.get('sede_unidad_id', '')}"
        else:
            cache_key = f"kpi:sede:{sede_id}"

        # Permitir filtros dinámicos solo si es GLOBAL (saltando caché general)
        has_dynamic_filter = any(
            request.query_params.get(k) for k in ('estado', 'filter_sede_id', 'area_id')
        )
        if not has_dynamic_filter:
            cached = cache.get(cache_key)
            if cached is not None:
                return Response({"data": cached, "scope": scope, "cached": True})

        qs = apply_scope_filter(Visita.objects.all(), request.user, sede_id=str(sede_id))
        if tipo == 'GLOBAL':
            if request.query_params.get('estado'):
                qs = qs.filter(sede__estado=request.query_params['estado'])
            if request.query_params.get('filter_sede_id'):
                qs = qs.filter(sede_id__in=get_descendant_sede_ids(request.query_params['filter_sede_id']))
            if request.query_params.get('area_id'):
                qs = qs.filter(sede_unidad__area_id=request.query_params['area_id'])

        hoy = timezone.localdate()
        estadia_cfg = get_alerta_estadia_settings(sede_id)
        if estadia_cfg['activa']:
            limite_excedido = timezone.now() - timedelta(minutes=estadia_cfg['tiempo_max_minutos'])
            tiempo_excedido = qs.filter(estado='EN_INSTALACIONES', hora_entrada__lt=limite_excedido).count()
        else:
            tiempo_excedido = 0

        resumen = {
            "visitas_activas": qs.filter(estado='EN_INSTALACIONES').count(),
            "entradas_hoy": qs.filter(hora_entrada__date=hoy).count(),
            "pre_registros_hoy": qs.filter(estado='PRE_REGISTRADO', fecha_cita=hoy).count(),
            "contingencias_hoy": qs.filter(hora_entrada__date=hoy, origen='CONTINGENCIA').count(),
            "tiempo_excedido": tiempo_excedido,
            "alerta_estadia_activa": estadia_cfg['activa'],
            "tiempo_max_visita_min": estadia_cfg['tiempo_max_minutos'],
            "por_motivo_hoy": {
                code: qs.filter(hora_entrada__date=hoy, motivo_categoria=code).count()
                for code, _ in Visita.MOTIVOS_VISITA
            },
        }

        if not has_dynamic_filter:
            cache.set(cache_key, resumen, timeout=30)

        return Response({"data": resumen, "scope": scope, "cached": False})


class AlertaEstadiaView(APIView):
    """
    GET / PATCH /api/sedes/{sede_id}/alerta-estadia/
    Permite activar o apagar la alerta de estadía de la sede y ajustar el umbral en minutos.
    """
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {
        'get': ['visitantes.ver'],
        'patch': ['config.editar', 'alertas.resolver'],
    }

    def get(self, request, sede_id):
        cfg = get_alerta_estadia_settings(sede_id)
        visitas_excedidas = []
        if cfg['activa']:
            limite = timezone.now() - timedelta(minutes=cfg['tiempo_max_minutos'])
            qs = (
                Visita.objects.filter(
                    sede_id=sede_id,
                    estado='EN_INSTALACIONES',
                    hora_entrada__lt=limite,
                )
                .select_related('visitante', 'carnet', 'sede_unidad')
                .order_by('hora_entrada')[:50]
            )
            ahora = timezone.now()
            for v in qs:
                mins = int((ahora - v.hora_entrada).total_seconds() // 60) if v.hora_entrada else 0
                visitas_excedidas.append({
                    'id': str(v.id),
                    'codigo_visita': v.codigo_visita,
                    'visitante_nombre': v.visitante.nombre_completo,
                    'visitante_dni': v.visitante.dni,
                    'carnet_numero': v.carnet.numero if v.carnet else None,
                    'oficina': v.sede_unidad.nombre_local if v.sede_unidad else (v.departamento.nombre if v.departamento_id else ''),
                    'hora_entrada': v.hora_entrada.isoformat() if v.hora_entrada else None,
                    'minutos_estadia': mins,
                })
        return Response({
            'data': {
                'activa': cfg['activa'],
                'tiempo_max_minutos': cfg['tiempo_max_minutos'],
                'visitas_excedidas': visitas_excedidas,
            }
        })

    def patch(self, request, sede_id):
        sede = Sede.objects.filter(id=sede_id, activa=True).first()
        if not sede:
            return Response({"error": "Sede no encontrada."}, status=status.HTTP_404_NOT_FOUND)

        if 'activa' in request.data:
            activa_val = bool(request.data['activa'])
            ConfiguracionSede.objects.update_or_create(
                sede=sede,
                clave='ALERTA_ESTADIA_ACTIVA',
                defaults={
                    'valor': 'true' if activa_val else 'false',
                    'descripcion': 'Activa o apaga las alertas y conteo por tiempo de estadía excedido en la sede',
                },
            )

        if 'tiempo_max_minutos' in request.data:
            try:
                mins = int(request.data['tiempo_max_minutos'])
            except (TypeError, ValueError):
                return Response(
                    {"error": "tiempo_max_minutos debe ser un número entero."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if mins < 15 or mins > 1440:
                return Response(
                    {"error": "tiempo_max_minutos debe estar entre 15 y 1440 minutos (24h)."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            ConfiguracionSede.objects.update_or_create(
                sede=sede,
                clave='TIEMPO_MAX_VISITA_MIN',
                defaults={
                    'valor': str(mins),
                    'descripcion': 'Tiempo máximo estándar de estadía en minutos',
                },
            )

        _invalidate_kpi_cache(sede)
        return self.get(request, sede_id)


class ReportesMetricasView(APIView):
    """
    GET /api/sedes/{sede_id}/reportes/metricas/?alcance=GLOBAL|SEDE&periodo=HOY|SEMANA|MES&filter_sede_id=...
    Métricas operativas agregadas a nivel global (todas las sedes permitidas) o por sede.
    """
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'get': ['visitantes.ver']}

    def get(self, request, sede_id):
        from datetime import datetime, time
        from django.db.models import Count, Q

        scope = resolve_user_scope(request.user, sede_id=str(sede_id))
        can_global = scope.get('tipo_alcance') in ('GLOBAL', 'ESTADO') or getattr(request.user, 'rol_global', '') in ('super_admin', 'auditor_global')
        alcance_req = (request.query_params.get('alcance') or ('GLOBAL' if can_global else 'SEDE')).upper()
        alcance = 'GLOBAL' if (alcance_req == 'GLOBAL' and can_global) else 'SEDE'

        periodo = (request.query_params.get('periodo') or 'HOY').upper()
        if periodo not in ('HOY', 'SEMANA', 'MES'):
            periodo = 'HOY'

        hoy = timezone.localdate()
        if periodo == 'HOY':
            start_date = hoy
        elif periodo == 'SEMANA':
            start_date = hoy - timedelta(days=7)
        else:
            start_date = hoy - timedelta(days=30)

        tz = timezone.get_current_timezone()
        start_dt = timezone.make_aware(datetime.combine(start_date, time.min), tz)

        visitas_qs = Visita.objects.select_related('sede', 'departamento', 'visitante')
        carnets_qs = Carnet.objects.filter(activo=True).select_related('sede')

        if alcance == 'GLOBAL':
            visitas_qs = apply_scope_filter(visitas_qs, request.user, sede_id=str(sede_id))
            carnets_qs = apply_scope_filter(carnets_qs, request.user, sede_id=str(sede_id))
            filter_sede_id = request.query_params.get('filter_sede_id')
            if filter_sede_id:
                sede_ids = get_descendant_sede_ids(filter_sede_id)
                visitas_qs = visitas_qs.filter(sede_id__in=sede_ids)
                carnets_qs = carnets_qs.filter(sede_id__in=sede_ids)
        else:
            sede_ids = get_descendant_sede_ids(str(sede_id))
            visitas_qs = visitas_qs.filter(sede_id__in=sede_ids)
            carnets_qs = carnets_qs.filter(sede_id__in=sede_ids)

        visitas_periodo = visitas_qs.filter(
            Q(hora_entrada__gte=start_dt) | Q(hora_entrada__isnull=True, fecha_cita__gte=start_date)
        )

        total = visitas_periodo.count()
        en_sitio = visitas_periodo.filter(estado='EN_INSTALACIONES').count()
        vehiculares = visitas_periodo.filter(tipo_ingreso='VEHICULAR').count()
        pct_vehicular = round((vehiculares / total) * 100) if total > 0 else 0

        duraciones_min = []
        buckets = {h: 0 for h in range(7, 18)}
        depto_counts = {}
        motivo_counts = {code: 0 for code, _ in Visita.MOTIVOS_VISITA}

        for v in visitas_periodo.values(
            'hora_entrada', 'hora_salida', 'creado_en', 'motivo_categoria', 'departamento__nombre'
        ):
            h_ent = v['hora_entrada']
            h_sal = v['hora_salida']
            if h_ent and h_sal and h_sal > h_ent:
                duraciones_min.append((h_sal - h_ent).total_seconds() / 60.0)
            ref = h_ent or v['creado_en']
            if ref:
                local_dt = timezone.localtime(ref, tz)
                if 7 <= local_dt.hour <= 17:
                    buckets[local_dt.hour] += 1
            depto_nom = v['departamento__nombre'] or 'Sin departamento'
            depto_counts[depto_nom] = depto_counts.get(depto_nom, 0) + 1
            cat = v['motivo_categoria'] or 'PERSONAL'
            motivo_counts[cat] = motivo_counts.get(cat, 0) + 1

        avg_minutos = round(sum(duraciones_min) / len(duraciones_min)) if duraciones_min else 0

        total_carnets = carnets_qs.count()
        incidencias_carnets = carnets_qs.filter(estado__in=['EXTRAVIADO', 'DAÑADO', 'RETENIDO']).count()
        retorno_pct = round(((total_carnets - incidencias_carnets) / total_carnets) * 100, 1) if total_carnets > 0 else 100.0

        hourly = [{'hora': f'{h:02d}h', 'visitas': buckets[h]} for h in range(7, 18)]

        denom = total or 1
        por_departamento = [
            {'nombre': nom, 'total': cnt, 'pct': f'{round((cnt / denom) * 100)}%'}
            for nom, cnt in sorted(depto_counts.items(), key=lambda x: x[1], reverse=True)[:8]
        ]

        motivo_labels = dict(Visita.MOTIVOS_VISITA)
        por_motivo = [
            {'categoria': code, 'label': motivo_labels.get(code, code), 'total': motivo_counts.get(code, 0)}
            for code, _ in Visita.MOTIVOS_VISITA
        ]

        sede_rows = (
            visitas_periodo.values('sede_id', 'sede__codigo', 'sede__nombre')
            .annotate(
                total=Count('id'),
                en_sitio=Count('id', filter=Q(estado='EN_INSTALACIONES')),
                vehiculares=Count('id', filter=Q(tipo_ingreso='VEHICULAR')),
            )
            .order_by('-total', 'sede__nombre')
        )
        carnet_sede_rows = {
            str(r['sede_id']): r
            for r in carnets_qs.values('sede_id').annotate(
                total=Count('id'),
                incidencias=Count('id', filter=Q(estado__in=['EXTRAVIADO', 'DAÑADO', 'RETENIDO'])),
            )
        }
        por_sede = []
        seen_sedes = set()
        for r in sede_rows:
            sid = str(r['sede_id'])
            seen_sedes.add(sid)
            c_info = carnet_sede_rows.get(sid, {})
            por_sede.append({
                'sede_id': sid,
                'codigo': r['sede__codigo'],
                'nombre': r['sede__nombre'],
                'total': r['total'],
                'en_sitio': r['en_sitio'],
                'vehiculares': r['vehiculares'],
                'carnets_total': c_info.get('total', 0),
                'incidencias_carnets': c_info.get('incidencias', 0),
            })

        # Incluir sedes que tienen carnets aunque no tengan visitas en el período
        if alcance == 'GLOBAL':
            extra_sedes = Sede.objects.filter(id__in=[sid for sid in carnet_sede_rows if sid not in seen_sedes], activa=True)
            for s in extra_sedes:
                c_info = carnet_sede_rows.get(str(s.id), {})
                por_sede.append({
                    'sede_id': str(s.id),
                    'codigo': s.codigo,
                    'nombre': s.nombre,
                    'total': 0,
                    'en_sitio': 0,
                    'vehiculares': 0,
                    'carnets_total': c_info.get('total', 0),
                    'incidencias_carnets': c_info.get('incidencias', 0),
                })

        visitas_export = [
            {
                'codigo_visita': v.codigo_visita,
                'visitante_nombre': v.visitante.nombre_completo if v.visitante else '',
                'visitante_dni': v.visitante.dni if v.visitante else '',
                'sede_nombre': f'{v.sede.codigo} - {v.sede.nombre}' if v.sede else '',
                'departamento_nombre': v.departamento.nombre if v.departamento else '',
                'tipo_ingreso': v.tipo_ingreso,
                'motivo_categoria': v.motivo_categoria,
                'estado': v.estado,
                'hora_entrada': v.hora_entrada.isoformat() if v.hora_entrada else '',
                'hora_salida': v.hora_salida.isoformat() if v.hora_salida else '',
            }
            for v in visitas_periodo.order_by('-creado_en')[:500]
        ]

        return Response({
            'data': {
                'alcance': alcance,
                'can_global': can_global,
                'periodo': periodo,
                'kpis': {
                    'total': total,
                    'en_sitio': en_sitio,
                    'avg_minutos': avg_minutos,
                    'pct_vehicular': pct_vehicular,
                    'retorno_carnets_pct': retorno_pct,
                    'incidencias_carnets': incidencias_carnets,
                    'total_carnets': total_carnets,
                },
                'hourly': hourly,
                'por_departamento': por_departamento,
                'por_motivo': por_motivo,
                'por_sede': por_sede,
                'visitas_export': visitas_export,
            }
        })
