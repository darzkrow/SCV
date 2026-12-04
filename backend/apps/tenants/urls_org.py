from django.db.models import Count, Prefetch, Q
from django.urls import path
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from .models import Organizacion, Sede, AreaFuncional, SedeUnidad, Departamento, OrganizacionConfig, Usuario, UsuarioSede
from .serializers import SedeSerializer, AreaFuncionalSerializer, SedeUnidadSerializer
from .views_branding import OrganizacionInfoView

class SedesListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.rol_global == 'super_admin':
            sedes = Sede.objects.filter(activa=True).select_related('sede_principal')
        elif request.user.rol_global == 'auditor_global':
            sedes = Sede.objects.filter(activa=True).select_related('sede_principal')
            if request.user.organizacion_id:
                sedes = sedes.filter(organizacion_id=request.user.organizacion_id)
        else:
            sede_ids = request.user.sedes_asignadas.values_list('sede_id', flat=True)
            sedes = Sede.objects.filter(id__in=sede_ids, activa=True).select_related('sede_principal')

        estado = request.query_params.get('estado')
        if estado:
            sedes = sedes.filter(estado__iexact=estado)
        tipo_sede = request.query_params.get('tipo_sede')
        if tipo_sede:
            sedes = sedes.filter(tipo_sede=tipo_sede.upper())
        sede_principal = request.query_params.get('sede_principal')
        if sede_principal:
            sedes = sedes.filter(sede_principal_id=sede_principal)

        serializer = SedeSerializer(sedes, many=True)
        return Response({"data": serializer.data})

    def post(self, request):
        if request.user.rol_global != 'super_admin':
            return Response({"error": "Solo super_admin puede crear sedes o sucursales."}, status=status.HTTP_403_FORBIDDEN)

        serializer = SedeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        org = request.user.organizacion or Organizacion.objects.filter(activa=True).first()
        if not org:
            return Response({"error": "No existe una organización activa."}, status=status.HTTP_400_BAD_REQUEST)

        # Para SUCURSAL, usar su propio código como prefijo (ej. DC-02 -> DC-02-001) para evitar colisiones;
        # para PRINCIPAL, usar el prefijo de estado si se indicó.
        tipo_sede = serializer.validated_data.get('tipo_sede', 'PRINCIPAL')
        extra = {'organizacion': org}
        if not serializer.validated_data.get('prefijo_carnet'):
            if tipo_sede == 'SUCURSAL':
                extra['prefijo_carnet'] = serializer.validated_data['codigo']
            elif serializer.validated_data.get('sede_principal'):
                extra['prefijo_carnet'] = serializer.validated_data['sede_principal'].prefijo_carnet

        sede = serializer.save(**extra)
        return Response({"data": SedeSerializer(sede).data}, status=status.HTTP_201_CREATED)


class SedeDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        try:
            sede = Sede.objects.select_related('sede_principal').get(id=pk)
        except Sede.DoesNotExist:
            return Response({"error": "Sede no encontrada."}, status=status.HTTP_404_NOT_FOUND)
        if request.user.rol_global == 'auditor_global':
            if request.user.organizacion_id and sede.organizacion_id != request.user.organizacion_id:
                return Response({"error": "No tiene permisos para ver esta sede."}, status=status.HTTP_403_FORBIDDEN)
        elif request.user.rol_global != 'super_admin':
            if not request.user.sedes_asignadas.filter(sede_id=pk).exists():
                return Response({"error": "No tiene permisos para ver esta sede."}, status=status.HTTP_403_FORBIDDEN)
        return Response({"data": SedeSerializer(sede).data})

    def patch(self, request, pk):
        if request.user.rol_global != 'super_admin':
            return Response({"error": "Solo super_admin puede editar sedes."}, status=status.HTTP_403_FORBIDDEN)
        try:
            sede = Sede.objects.get(id=pk)
        except Sede.DoesNotExist:
            return Response({"error": "Sede no encontrada."}, status=status.HTTP_404_NOT_FOUND)
        serializer = SedeSerializer(sede, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        sede = serializer.save()
        return Response({"data": SedeSerializer(sede).data})

    def delete(self, request, pk):
        if request.user.rol_global != 'super_admin':
            return Response({"error": "Solo super_admin puede eliminar sedes."}, status=status.HTTP_403_FORBIDDEN)
        try:
            sede = Sede.objects.get(id=pk)
        except Sede.DoesNotExist:
            return Response({"error": "Sede no encontrada."}, status=status.HTTP_404_NOT_FOUND)
        sede.activa = False
        sede.save(update_fields=['activa'])
        return Response(status=status.HTTP_204_NO_CONTENT)


class OrganizacionConfigView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.rol_global != 'super_admin':
            return Response({"error": "Solo super_admin puede consultar la configuración global."}, status=status.HTTP_403_FORBIDDEN)
        org = request.user.organizacion
        if not org:
            return Response({"error": "El usuario no tiene organización asignada."}, status=status.HTTP_404_NOT_FOUND)
        cfg, _ = OrganizacionConfig.objects.get_or_create(
            organizacion=org,
            defaults={'nombre_corto': org.nombre[:50], 'nombre_completo': org.nombre},
        )
        masked_keys = {
            k: ("enc:****" if isinstance(v, str) and v.startswith("enc:") else (f"****{str(v)[-4:]}" if isinstance(v, str) and len(v) > 4 else "****"))
            for k, v in (cfg.api_keys_externas or {}).items()
        }
        data = {
            'nombre_corto': cfg.nombre_corto,
            'nombre_completo': cfg.nombre_completo,
            'logo_url': cfg.logo_url,
            'favicon_url': cfg.favicon_url,
            'color_primario': cfg.color_primario,
            'color_secundario': cfg.color_secundario,
            'color_acento': cfg.color_acento,
            'color_fondo': cfg.color_fondo,
            'color_texto': cfg.color_texto,
            'fuente_url': cfg.fuente_url,
            'dominio_personalizado': cfg.dominio_personalizado,
            'subdominio_default': cfg.subdominio_default,
            'pais_codigo_iso': cfg.pais_codigo_iso,
            'zona_horaria_default': cfg.zona_horaria_default,
            'formato_hora_12h': cfg.formato_hora_12h,
            'idioma_default': cfg.idioma_default,
            'tipos_documento_validos': cfg.tipos_documento_validos,
            'regex_documento_por_tipo': cfg.regex_documento_por_tipo,
            'prefijos_telefono_permitidos': cfg.prefijos_telefono_permitidos,
            'retencion_fotos_dias': cfg.retencion_fotos_dias,
            'retencion_visitas_dias': cfg.retencion_visitas_dias,
            'retencion_auditoria_dias': cfg.retencion_auditoria_dias,
            'retencion_novedades_dias': cfg.retencion_novedades_dias,
            'anonimizar_despues_retencion': cfg.anonimizar_despues_retencion,
            'max_visitas_dia_por_sede': cfg.max_visitas_dia_por_sede,
            'max_carnets_por_sede': cfg.max_carnets_por_sede,
            'tiempo_gracia_alerta_minutos': cfg.tiempo_gracia_alerta_minutos,
            'webhook_urls': cfg.webhook_urls,
            'api_keys_externas': masked_keys,
        }
        return Response(data)

    def patch(self, request):
        if request.user.rol_global != 'super_admin':
            return Response({"error": "Solo super_admin puede editar la configuración."}, status=status.HTTP_403_FORBIDDEN)
        org = request.user.organizacion
        if not org:
            return Response({"error": "El usuario no tiene organización asignada."}, status=status.HTTP_404_NOT_FOUND)
        cfg, _ = OrganizacionConfig.objects.get_or_create(
            organizacion=org,
            defaults={'nombre_corto': org.nombre[:50], 'nombre_completo': org.nombre},
        )
        for json_dict_field in ('webhook_urls', 'api_keys_externas'):
            if json_dict_field in request.data and request.data[json_dict_field] is not None:
                if not isinstance(request.data[json_dict_field], dict):
                    return Response(
                        {"error": f"El campo '{json_dict_field}' debe ser un objeto JSON."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
        updatable = [
            'nombre_corto', 'nombre_completo', 'logo_url', 'favicon_url',
            'color_primario', 'color_secundario', 'color_acento', 'color_fondo', 'color_texto', 'fuente_url',
            'dominio_personalizado', 'subdominio_default', 'pais_codigo_iso', 'zona_horaria_default',
            'formato_hora_12h', 'idioma_default', 'tipos_documento_validos', 'regex_documento_por_tipo',
            'prefijos_telefono_permitidos', 'retencion_fotos_dias', 'retencion_visitas_dias',
            'retencion_auditoria_dias', 'retencion_novedades_dias', 'anonimizar_despues_retencion',
            'max_visitas_dia_por_sede', 'max_carnets_por_sede', 'tiempo_gracia_alerta_minutos',
            'webhook_urls',
        ]
        for field in updatable:
            if field in request.data and request.data[field] is not None:
                setattr(cfg, field, request.data[field])
        if 'api_keys_externas' in request.data and request.data['api_keys_externas'] is not None:
            from apps.core.crypto import AESGCMCryptoService
            existing_keys = cfg.api_keys_externas or {}
            updated_keys = {}
            for k, val in request.data['api_keys_externas'].items():
                if isinstance(val, str) and (val.startswith('****') or val.startswith('enc:****')) and k in existing_keys:
                    updated_keys[k] = existing_keys[k]
                elif isinstance(val, str) and val:
                    updated_keys[k] = f"enc:{AESGCMCryptoService.cifrar(val.encode('utf-8'), associated_data=str(org.id)).hex()}"
            cfg.api_keys_externas = updated_keys
        cfg.actualizado_por = request.user
        cfg.save()
        return Response({"status": "ok", "nombre_corto": cfg.nombre_corto})


class AreasListCreateView(APIView):
    """Catálogo maestro de Unidades Funcionales (Áreas) de la organización."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        org = request.user.organizacion or Organizacion.objects.filter(activa=True).first()
        if not org:
            return Response({"data": []})
        qs = AreaFuncional.objects.filter(organizacion=org, activa=True).order_by('nombre')
        naturaleza = request.query_params.get('naturaleza')
        if naturaleza:
            qs = qs.filter(naturaleza=naturaleza.upper())
        return Response({"data": AreaFuncionalSerializer(qs, many=True).data})

    def post(self, request):
        if request.user.rol_global != 'super_admin':
            return Response({"error": "Solo super_admin puede crear áreas funcionales."}, status=status.HTTP_403_FORBIDDEN)
        org = request.user.organizacion or Organizacion.objects.filter(activa=True).first()
        if not org:
            return Response({"error": "No existe una organización activa."}, status=status.HTTP_400_BAD_REQUEST)
        serializer = AreaFuncionalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        area = serializer.save(organizacion=org)
        return Response({"data": AreaFuncionalSerializer(area).data}, status=status.HTTP_201_CREATED)


class AreaDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        if request.user.rol_global != 'super_admin':
            return Response({"error": "Solo super_admin puede editar áreas funcionales."}, status=status.HTTP_403_FORBIDDEN)
        try:
            area = AreaFuncional.objects.get(id=pk)
        except AreaFuncional.DoesNotExist:
            return Response({"error": "Área funcional no encontrada."}, status=status.HTTP_404_NOT_FOUND)
        serializer = AreaFuncionalSerializer(area, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        area = serializer.save()
        return Response({"data": AreaFuncionalSerializer(area).data})

    def delete(self, request, pk):
        if request.user.rol_global != 'super_admin':
            return Response({"error": "Solo super_admin puede desactivar áreas funcionales."}, status=status.HTTP_403_FORBIDDEN)
        try:
            area = AreaFuncional.objects.get(id=pk)
        except AreaFuncional.DoesNotExist:
            return Response({"error": "Área funcional no encontrada."}, status=status.HTTP_404_NOT_FOUND)
        area.activa = False
        area.save(update_fields=['activa'])
        return Response(status=status.HTTP_204_NO_CONTENT)


class SedeUnidadesListCreateView(APIView):
    """Oficinas reales (SedeUnidad) habilitadas dentro de una Sede física."""
    permission_classes = [IsAuthenticated]

    def get(self, request, sede_id):
        qs = SedeUnidad.objects.filter(sede_id=sede_id, activa=True).select_related('sede', 'area').order_by('nombre_local')
        area_id = request.query_params.get('area')
        if area_id:
            qs = qs.filter(area_id=area_id)
        return Response({"data": SedeUnidadSerializer(qs, many=True).data})

    def post(self, request, sede_id):
        if request.user.rol_global != 'super_admin':
            has_admin = request.user.sedes_asignadas.filter(
                sede_id=sede_id, rol__in=['admin_sede', 'admin_it']
            ).exists()
            if not has_admin:
                return Response({"error": "No tiene permisos para crear oficinas en esta sede."}, status=status.HTTP_403_FORBIDDEN)
        try:
            sede = Sede.objects.get(id=sede_id, activa=True)
        except Sede.DoesNotExist:
            return Response({"error": "Sede no encontrada."}, status=status.HTTP_404_NOT_FOUND)
        serializer = SedeUnidadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        unidad = serializer.save(sede=sede)
        return Response({"data": SedeUnidadSerializer(unidad).data}, status=status.HTTP_201_CREATED)


class SedeUnidadDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, sede_id, pk):
        if request.user.rol_global != 'super_admin':
            has_admin = request.user.sedes_asignadas.filter(
                sede_id=sede_id, rol__in=['admin_sede', 'admin_it']
            ).exists()
            if not has_admin:
                return Response({"error": "No tiene permisos para editar oficinas en esta sede."}, status=status.HTTP_403_FORBIDDEN)
        try:
            unidad = SedeUnidad.objects.get(id=pk, sede_id=sede_id)
        except SedeUnidad.DoesNotExist:
            return Response({"error": "Unidad no encontrada."}, status=status.HTTP_404_NOT_FOUND)
        serializer = SedeUnidadSerializer(unidad, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        unidad = serializer.save()
        return Response({"data": SedeUnidadSerializer(unidad).data})

    def delete(self, request, sede_id, pk):
        if request.user.rol_global != 'super_admin':
            return Response({"error": "Solo super_admin puede desactivar oficinas."}, status=status.HTTP_403_FORBIDDEN)
        try:
            unidad = SedeUnidad.objects.get(id=pk, sede_id=sede_id)
        except SedeUnidad.DoesNotExist:
            return Response({"error": "Unidad no encontrada."}, status=status.HTTP_404_NOT_FOUND)
        unidad.activa = False
        unidad.save(update_fields=['activa'])
        return Response(status=status.HTTP_204_NO_CONTENT)


class TerritorioCascadeView(APIView):
    """
    Devuelve la cascada Estado -> Sede Física -> Unidades Funcionales (SedeUnidad)
    para el selector de Pre-registro y vistas territoriales/funcionales.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        org = request.user.organizacion or Organizacion.objects.filter(activa=True).first()
        sedes_qs = Sede.objects.filter(activa=True).select_related('sede_principal').order_by('estado', 'nombre')
        if org:
            sedes_qs = sedes_qs.filter(organizacion=org)

        # Si el usuario no es global ni tiene alcance GLOBAL/AREA_FUNCIONAL, restringir a sus sedes/estados
        is_global = request.user.rol_global in ('super_admin', 'auditor_global')
        asignaciones = list(request.user.sedes_asignadas.all())
        has_cross_sede = is_global or any(
            a.tipo_alcance in ('GLOBAL', 'AREA_FUNCIONAL') for a in asignaciones
        )
        if not has_cross_sede:
            estados_alcance = [a.estado_alcance for a in asignaciones if a.tipo_alcance == 'ESTADO' and a.estado_alcance]
            sede_ids = [a.sede_id for a in asignaciones]
            if estados_alcance:
                from django.db.models import Q
                sedes_qs = sedes_qs.filter(Q(id__in=sede_ids) | Q(estado__in=estados_alcance))
            else:
                sedes_qs = sedes_qs.filter(id__in=sede_ids)

        sedes_list = list(sedes_qs)
        sede_ids_list = [s.id for s in sedes_list]
        unidades_qs = SedeUnidad.objects.filter(
            sede_id__in=sede_ids_list, activa=True, area__activa=True
        ).select_related('area', 'sede').order_by('nombre_local')

        # Si el usuario tiene alcance AREA_FUNCIONAL (no global), priorizar o filtrar si se pide ?solo_mi_area=1
        if request.query_params.get('solo_mi_area') == '1' and not is_global:
            area_ids = [a.area_id for a in asignaciones if a.area_id]
            if area_ids:
                unidades_qs = unidades_qs.filter(area_id__in=area_ids)

        unidades_by_sede = {}
        for u in unidades_qs:
            unidades_by_sede.setdefault(str(u.sede_id), []).append({
                'id': str(u.id),
                'sede': str(u.sede_id),
                'area': str(u.area_id),
                'area_codigo': u.area.codigo,
                'area_nombre': u.area.nombre,
                'area_naturaleza': u.area.naturaleza,
                'nombre_local': u.nombre_local,
                'piso_ubicacion': u.piso_ubicacion,
            })

        estados_map = {}
        for s in sedes_list:
            est = s.estado or 'Sin Estado'
            estados_map.setdefault(est, []).append({
                'id': str(s.id),
                'codigo': s.codigo,
                'nombre': s.nombre,
                'estado': est,
                'tipo_sede': s.tipo_sede,
                'sede_principal': str(s.sede_principal_id) if s.sede_principal_id else None,
                'unidades': unidades_by_sede.get(str(s.id), []),
            })

        estados_payload = [
            {'estado': est, 'sedes': sedes_arr}
            for est, sedes_arr in estados_map.items()
        ]
        return Response({'estados': estados_payload})


class EstructuraOrganizacionalView(APIView):
    """
    GET /api/organizacion/estructura/
    Devuelve la estructura organizacional completa (organización, sedes con coordenadas,
    unidades funcionales, departamentos y nodos jerárquicos de personal sin PII sensible).
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        is_global = user.rol_global in ('super_admin', 'auditor_global')

        if is_global:
            sedes_qs = Sede.objects.filter(activa=True)
            if user.organizacion_id:
                sedes_qs = sedes_qs.filter(organizacion_id=user.organizacion_id)
        else:
            sede_ids = list(user.sedes_asignadas.values_list('sede_id', flat=True))
            sedes_qs = Sede.objects.filter(id__in=sede_ids, activa=True)

        requested_sede_id = request.query_params.get('sede_id')
        if requested_sede_id:
            if not sedes_qs.filter(id=requested_sede_id).exists():
                return Response(
                    {'error': {'code': 'FORBIDDEN', 'message': 'No tiene acceso a la sede solicitada.'}},
                    status=status.HTTP_403_FORBIDDEN,
                )
            sedes_qs = sedes_qs.filter(id=requested_sede_id)

        sedes_qs = sedes_qs.select_related('organizacion', 'sede_principal').prefetch_related(
            Prefetch(
                'unidades_funcionales',
                queryset=SedeUnidad.objects.filter(activa=True, area__activa=True)
                .select_related('area')
                .order_by('nombre_local'),
            ),
            Prefetch(
                'departamentos',
                queryset=Departamento.objects.filter(activo=True).order_by('nombre'),
            ),
        ).annotate(
            personal_count=Count('operadores__usuario', filter=Q(operadores__usuario__is_active=True), distinct=True),
            visitas_activas_count=Count('visita_set', filter=Q(visita_set__estado='EN_INSTALACIONES'), distinct=True),
        ).order_by('tipo_sede', 'estado', 'codigo')

        sedes_list = list(sedes_qs)
        sede_ids_scope = [s.id for s in sedes_list]

        org_obj = user.organizacion or (sedes_list[0].organizacion if sedes_list else Organizacion.objects.filter(activa=True).first())
        org_payload = (
            {
                'id': str(org_obj.id),
                'nombre': org_obj.nombre,
                'rif': org_obj.rif,
            }
            if org_obj
            else None
        )

        sedes_payload = []
        for s in sedes_list:
            sedes_payload.append({
                'id': str(s.id),
                'codigo': s.codigo,
                'nombre': s.nombre,
                'tipo_sede': s.tipo_sede,
                'sede_principal': str(s.sede_principal_id) if s.sede_principal_id else None,
                'estado': s.estado,
                'ciudad': s.ciudad,
                'direccion': s.direccion,
                'latitud': float(s.latitud) if s.latitud is not None else None,
                'longitud': float(s.longitud) if s.longitud is not None else None,
                'personal_count': s.personal_count,
                'visitas_activas_count': s.visitas_activas_count,
                'unidades': [
                    {
                        'id': str(u.id),
                        'area_id': str(u.area_id),
                        'area_codigo': u.area.codigo,
                        'area_nombre': u.area.nombre,
                        'area_naturaleza': u.area.naturaleza,
                        'nombre_local': u.nombre_local,
                        'piso_ubicacion': u.piso_ubicacion,
                    }
                    for u in s.unidades_funcionales.all()
                ],
                'departamentos': [
                    {
                        'id': str(d.id),
                        'codigo': d.codigo,
                        'nombre': d.nombre,
                    }
                    for d in s.departamentos.all()
                ],
            })

        usuarios_qs = Usuario.objects.filter(
            is_active=True,
            sedes_asignadas__sede_id__in=sede_ids_scope,
        ).select_related('departamento').prefetch_related(
            Prefetch(
                'sedes_asignadas',
                queryset=UsuarioSede.objects.filter(sede_id__in=sede_ids_scope).select_related('sede'),
            )
        ).distinct().order_by('nombre_completo', 'username')

        personal_payload = []
        for u in usuarios_qs:
            asigs = list(u.sedes_asignadas.all())
            personal_payload.append({
                'id': str(u.id),
                'username': u.username,
                'nombre_completo': u.nombre_completo or u.username,
                'cargo': u.cargo,
                'rol_global': u.rol_global,
                'departamento_id': str(u.departamento_id) if u.departamento_id else None,
                'departamento_nombre': u.departamento.nombre if u.departamento else None,
                'jefe_inmediato_id': str(u.jefe_inmediato_id) if u.jefe_inmediato_id else None,
                'sede_ids': [str(a.sede_id) for a in asigs],
                'rol_principal': asigs[0].rol if asigs else u.rol_global,
            })

        return Response({
            'data': {
                'organizacion': org_payload,
                'sedes': sedes_payload,
                'personal': personal_payload,
            }
        })


urlpatterns = [
    path('', OrganizacionInfoView.as_view(), name='org-info'),
    path('config/', OrganizacionConfigView.as_view(), name='org-config'),
    path('estructura/', EstructuraOrganizacionalView.as_view(), name='org-estructura'),
    path('sedes/', SedesListView.as_view(), name='org-sedes-list'),
    path('sedes/<uuid:pk>/', SedeDetailView.as_view(), name='org-sede-detail'),
    path('areas/', AreasListCreateView.as_view(), name='org-areas-list'),
    path('areas/<uuid:pk>/', AreaDetailView.as_view(), name='org-area-detail'),
    path('territorio/', TerritorioCascadeView.as_view(), name='org-territorio'),
]
