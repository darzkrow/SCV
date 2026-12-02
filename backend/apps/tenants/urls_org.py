from django.urls import path
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from .models import Organizacion, Sede, OrganizacionConfig
from .serializers import SedeSerializer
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
        org = request.user.organizacion or Organizacion.objects.filter(activa=True).first()
        if not org:
            return Response({"error": "No existe una organización activa."}, status=status.HTTP_404_NOT_FOUND)
        cfg, _ = OrganizacionConfig.objects.get_or_create(
            organizacion=org,
            defaults={'nombre_corto': org.nombre[:50], 'nombre_completo': org.nombre},
        )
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
            'retencion_fotos_dias': cfg.retencion_fotos_dias,
            'retencion_visitas_dias': cfg.retencion_visitas_dias,
            'retencion_auditoria_dias': cfg.retencion_auditoria_dias,
            'retencion_novedades_dias': cfg.retencion_novedades_dias,
            'max_visitas_dia_por_sede': cfg.max_visitas_dia_por_sede,
            'max_carnets_por_sede': cfg.max_carnets_por_sede,
            'tiempo_gracia_alerta_minutos': cfg.tiempo_gracia_alerta_minutos,
            'max_intentos_whatsapp': cfg.max_intentos_whatsapp,
        }
        return Response(data)

    def patch(self, request):
        if request.user.rol_global != 'super_admin':
            return Response({"error": "Solo super_admin puede editar la configuración."}, status=status.HTTP_403_FORBIDDEN)
        org = request.user.organizacion or Organizacion.objects.filter(activa=True).first()
        if not org:
            return Response({"error": "No existe una organización activa."}, status=status.HTTP_404_NOT_FOUND)
        cfg, _ = OrganizacionConfig.objects.get_or_create(
            organizacion=org,
            defaults={'nombre_corto': org.nombre[:50], 'nombre_completo': org.nombre},
        )
        updatable = [
            'nombre_corto', 'nombre_completo', 'logo_url', 'favicon_url',
            'color_primario', 'color_secundario', 'color_acento', 'color_fondo', 'color_texto', 'fuente_url',
            'dominio_personalizado', 'subdominio_default', 'pais_codigo_iso', 'zona_horaria_default',
            'formato_hora_12h', 'retencion_fotos_dias', 'retencion_visitas_dias',
            'retencion_auditoria_dias', 'retencion_novedades_dias', 'max_visitas_dia_por_sede',
            'max_carnets_por_sede', 'tiempo_gracia_alerta_minutos', 'max_intentos_whatsapp',
        ]
        for field in updatable:
            if field in request.data and request.data[field] is not None:
                setattr(cfg, field, request.data[field])
        cfg.actualizado_por = request.user
        cfg.save()
        return Response({"status": "ok", "nombre_corto": cfg.nombre_corto})


urlpatterns = [
    path('', OrganizacionInfoView.as_view(), name='org-info'),
    path('config/', OrganizacionConfigView.as_view(), name='org-config'),
    path('sedes/', SedesListView.as_view(), name='org-sedes-list'),
    path('sedes/<uuid:pk>/', SedeDetailView.as_view(), name='org-sede-detail'),
]
