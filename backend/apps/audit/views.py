"""
Vistas para el módulo de Auditoría (AuditLog).
Implementa API de consulta, filtrado, exportación CSV y gestión de incidentes.
"""
import csv
import logging
from datetime import datetime
from django.db import transaction
from django.db.models import Q
from django.http import StreamingHttpResponse
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.viewsets import ViewSet
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import JSONParser
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated

from .models import Auditoria, Incidente
from .serializers import (
    AuditoriaSerializer, AuditoriaListSerializer, AuditoriaExportSerializer,
    IncidenteSerializer, IncidenteCreateSerializer,
)
from apps.visitors.models import Visita
from apps.core.audit import log_audit, AuditAction, AuditEntity, verify_audit_integrity
from apps.core.metrics import update_alertas_programadas
from apps.core.permissions import HasSedePermission

logger = logging.getLogger('scgv.audit')


def serialize_for_audit(obj):
    """
    Convierte objetos datetime a strings ISO para serialización JSON en auditoría.
    """
    if isinstance(obj, datetime):
        return obj.isoformat()
    elif isinstance(obj, dict):
        return {k: serialize_for_audit(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [serialize_for_audit(v) for v in obj]
    return obj


class AuditoriaViewSet(ViewSet):
    """
    ViewSet para consultar y exportar registros de auditoría.
    
    Endpoints:
    - GET    /api/sedes/{sede_id}/auditoria/           -> list (con filtros avanzados)
    - GET    /api/sedes/{sede_id}/auditoria/{id}/      -> retrieve
    - GET    /api/sedes/{sede_id}/auditoria/export/    -> export CSV
    - GET    /api/sedes/{sede_id}/auditoria/integridad/ -> verificar integridad
    """
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {
        'list': ['auditoria.ver'],
        'retrieve': ['auditoria.ver'],
        'export': ['auditoria.exportar'],
        'integridad': ['auditoria.integridad'],
    }
    
    def get_queryset(self, request, sede_id):
        """Base queryset con filtros de sede."""
        # Super_admin puede ver cross-sede si pasa sede_id explícito
        if request.user.rol_global == 'super_admin':
            sede_filter = request.query_params.get('sede_id')
            if sede_filter:
                return Auditoria.objects.filter(sede_id=sede_filter)
            return Auditoria.objects.all()
        
        # Usuarios normales: solo su sede (RLS via middleware)
        return Auditoria.objects.filter(sede_id=sede_id)
    
    def list(self, request, sede_id=None):
        """Lista registros de auditoría con filtros combinables."""
        import ipaddress
        import uuid
        from django.core.exceptions import ValidationError as DjangoValidationError
        from django.db import DataError
        from apps.core.query_params import parse_pagination_params

        queryset = self.get_queryset(request, sede_id).select_related('sede', 'usuario').order_by('-timestamp')

        try:
            # Filtros
            fecha_inicio = request.query_params.get('fecha_inicio')
            if fecha_inicio:
                queryset = queryset.filter(timestamp__gte=fecha_inicio)

            fecha_fin = request.query_params.get('fecha_fin')
            if fecha_fin:
                queryset = queryset.filter(timestamp__lte=fecha_fin)

            accion = request.query_params.get('accion')
            if accion:
                queryset = queryset.filter(accion=accion)

            entidad = request.query_params.get('entidad')
            if entidad:
                queryset = queryset.filter(entidad=entidad)

            entidad_id = request.query_params.get('entidad_id')
            if entidad_id:
                queryset = queryset.filter(entidad_id=entidad_id)

            username = request.query_params.get('username')
            if username:
                queryset = queryset.filter(username__icontains=username)

            ip_origen = request.query_params.get('ip_origen')
            if ip_origen:
                ipaddress.ip_address(ip_origen)
                queryset = queryset.filter(ip_origen=ip_origen)

            correlation_id = request.query_params.get('correlation_id')
            if correlation_id:
                uuid.UUID(correlation_id)
                queryset = queryset.filter(correlation_id=correlation_id)

            request_id = request.query_params.get('request_id')
            if request_id:
                uuid.UUID(request_id)
                queryset = queryset.filter(request_id=request_id)

            # Búsqueda en datos JSON (PostgreSQL)
            search = request.query_params.get('search')
            if search:
                queryset = queryset.filter(
                    Q(datos_anteriores__icontains=search) |
                    Q(datos_nuevos__icontains=search) |
                    Q(metadata__icontains=search)
                )

            # Paginación y evaluación temprana de filtros tipados (UUID/IP/Fecha)
            page, page_size = parse_pagination_params(request.query_params, default_size=50, max_size=200)
            start = (page - 1) * page_size
            end = start + page_size

            total = queryset.count()
            items = list(queryset[start:end])
        except (ValueError, DjangoValidationError, DataError):
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": "Parámetros de filtro o paginación inválidos.", "details": []}
            }, status=status.HTTP_400_BAD_REQUEST)
        
        serializer = AuditoriaListSerializer(items, many=True)
        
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
        """Obtiene detalle de un registro de auditoría."""
        try:
            auditoria = self.get_queryset(request, sede_id).select_related('sede', 'usuario').get(id=pk)
        except Auditoria.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Registro de auditoría no encontrado.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = AuditoriaSerializer(auditoria)
        return Response({"data": serializer.data})
    
    @action(detail=False, methods=['get'], url_path='export')
    def export(self, request, sede_id=None):
        """Exporta registros de auditoría a CSV (streaming para grandes volúmenes)."""
        # Validar parámetros
        export_serializer = AuditoriaExportSerializer(data=request.query_params)
        if not export_serializer.is_valid():
            return Response({
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Parámetros de exportación inválidos.",
                    "details": export_serializer.errors
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        
        params = export_serializer.validated_data
        queryset = self.get_queryset(request, sede_id).order_by('-timestamp')
        
        # Aplicar mismos filtros que list
        if params.get('fecha_inicio'):
            queryset = queryset.filter(timestamp__gte=params['fecha_inicio'])
        if params.get('fecha_fin'):
            queryset = queryset.filter(timestamp__lte=params['fecha_fin'])
        if params.get('accion'):
            queryset = queryset.filter(accion=params['accion'])
        if params.get('entidad'):
            queryset = queryset.filter(entidad=params['entidad'])
        if params.get('usuario'):
            queryset = queryset.filter(username__icontains=params['usuario'])
        if params.get('sede_id'):
            queryset = queryset.filter(sede_id=params['sede_id'])
        
        # Límite de seguridad
        max_rows = 100000
        if queryset.count() > max_rows:
            return Response({
                "error": {
                    "code": "TOO_MANY_ROWS",
                    "message": f"La exportación excede {max_rows:,} filas. Ajuste los filtros.",
                    "details": []
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Streaming CSV response
        def generate_csv():
            yield '\ufeff'  # BOM para Excel
            writer = None
            
            # Headers
            headers = [
                'ID', 'Timestamp', 'Sede', 'Usuario', 'Username', 'Rol',
                'Acción', 'Entidad', 'Entidad ID', 'IP Origen',
                'User Agent', 'Correlation ID', 'Request ID',
                'Datos Anteriores', 'Datos Nuevos', 'Metadata', 'Integrity Hash'
            ]
            yield ','.join(f'"{h}"' for h in headers) + '\n'
            
            for audit in queryset.iterator(chunk_size=500):
                row = [
                    str(audit.id),
                    audit.timestamp.isoformat() if audit.timestamp else '',
                    str(audit.sede.codigo) if audit.sede else '',
                    str(audit.usuario.username) if audit.usuario else '',
                    audit.username or '',
                    audit.rol or '',
                    audit.accion or '',
                    audit.entidad or '',
                    audit.entidad_id or '',
                    str(audit.ip_origen) if audit.ip_origen else '',
                    (audit.user_agent or '')[:200],  # Truncar
                    str(audit.correlation_id) if audit.correlation_id else '',
                    str(audit.request_id) if audit.request_id else '',
                    audit.datos_anteriores if audit.datos_anteriores else '',
                    audit.datos_nuevos if audit.datos_nuevos else '',
                    audit.metadata if audit.metadata else '',
                    audit.integrity_hash or '',
                ]
                # Escape CSV + protección contra CSV Formula Injection
                def _safe_csv_cell(val) -> str:
                    s = str(val)
                    if s and s[0] in ('=', '+', '-', '@', '\t', '\r'):
                        s = "'" + s
                    return '"' + s.replace('"', '""') + '"'

                escaped = [_safe_csv_cell(v) for v in row]
                yield ','.join(escaped) + '\n'
        
        response = StreamingHttpResponse(
            generate_csv(),
            content_type='text/csv; charset=utf-8'
        )
        filename = f"auditoria_{timezone.now().strftime('%Y%m%d_%H%M%S')}.csv"
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response
    
    @action(detail=False, methods=['get'], url_path='integridad')
    def integridad(self, request, sede_id=None):
        """Verifica la integridad de la cadena de hashes de auditoría.
        
        Nota: No se registra esta verificación en la bitácora de auditoría para evitar
        dependencias circulares (la verificación no puede auditarse a sí misma).
        """
        # Solo super_admin y auditor pueden verificar integridad
        if request.user.rol_global not in ['super_admin', 'auditor_global']:
            if hasattr(request.user, 'sedes_asignadas'):
                usuario_sede = request.user.sedes_asignadas.filter(sede_id=sede_id).first()
                if not usuario_sede or usuario_sede.rol not in ['auditor_local']:
                    return Response({
                        "error": {"code": "FORBIDDEN", "message": "Permisos insuficientes.", "details": []}
                    }, status=status.HTTP_403_FORBIDDEN)
        
        # Parámetros
        from apps.core.query_params import parse_positive_int
        try:
            limit = parse_positive_int(request.query_params.get('limit'), default=1000, max_value=10000)
        except ValueError:
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": "Parámetro limit inválido.", "details": []}
            }, status=status.HTTP_400_BAD_REQUEST)
        target_sede = request.query_params.get('sede_id') if request.user.rol_global == 'super_admin' else sede_id
        
        result = verify_audit_integrity(sede_id=target_sede, limit=limit)
        
        return Response({"data": result})


class IncidenteViewSet(ViewSet):
    """
    ViewSet para gestión de Incidentes de Seguridad.
    
    Endpoints:
    - GET    /api/sedes/{sede_id}/incidentes/          -> list (auditor, admin_sede)
    - POST   /api/sedes/{sede_id}/incidentes/          -> create (seguridad, admin_sede)
    - GET    /api/sedes/{sede_id}/incidentes/{id}/     -> retrieve
    - PATCH  /api/sedes/{sede_id}/incidentes/{id}/     -> partial_update (admin_sede)
    """
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {
        'list': ['incidentes.ver'],
        'retrieve': ['incidentes.ver'],
        'create': ['incidentes.crear'],
        'partial_update': ['incidentes.editar'],
    }
    
    def get_queryset(self, request, sede_id):
        if request.user.rol_global == 'super_admin':
            return Incidente.objects.all()
        return Incidente.objects.filter(sede_id=sede_id)
    
    def list(self, request, sede_id=None):
        """Lista incidentes con filtros."""
        queryset = self.get_queryset(request, sede_id).select_related(
            'sede', 'visita', 'visita__visitante', 'reportado_por'
        ).order_by('-creado_en')
        
        # Filtros
        severidad = request.query_params.get('severidad')
        if severidad:
            queryset = queryset.filter(severidad=severidad)
        
        fecha_inicio = request.query_params.get('fecha_inicio')
        if fecha_inicio:
            queryset = queryset.filter(creado_en__gte=fecha_inicio)
        
        fecha_fin = request.query_params.get('fecha_fin')
        if fecha_fin:
            queryset = queryset.filter(creado_en__lte=fecha_fin)
        
        visita_id = request.query_params.get('visita_id')
        if visita_id:
            queryset = queryset.filter(visita_id=visita_id)
        
        # Paginación
        page = int(request.query_params.get('page', 1))
        page_size = min(int(request.query_params.get('page_size', 50)), 200)
        start = (page - 1) * page_size
        end = start + page_size
        
        total = queryset.count()
        items = queryset[start:end]
        
        serializer = IncidenteSerializer(items, many=True)
        
        return Response({
            "data": serializer.data,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": (total + page_size - 1) // page_size,
            }
        })
    
    def create(self, request, sede_id=None):
        """Crea un incidente (rol: seguridad, admin_sede)."""
        # Verificar permisos
        allowed_roles = ['seguridad', 'admin_sede', 'super_admin']
        user_role = request.user.rol_global
        if user_role not in allowed_roles:
            if hasattr(request.user, 'sedes_asignadas'):
                usuario_sede = request.user.sedes_asignadas.filter(sede_id=sede_id).first()
                if not usuario_sede or usuario_sede.rol not in allowed_roles:
                    return Response({
                        "error": {"code": "FORBIDDEN", "message": "Rol no autorizado para crear incidentes.", "details": []}
                    }, status=status.HTTP_403_FORBIDDEN)
            else:
                return Response({
                    "error": {"code": "FORBIDDEN", "message": "Rol no autorizado para crear incidentes.", "details": []}
                }, status=status.HTTP_403_FORBIDDEN)
        
        # Ensure request.sede_id is set (middleware should do this, but fallback to URL param)
        if not hasattr(request, 'sede_id') or not request.sede_id:
            request.sede_id = sede_id
        
        serializer = IncidenteCreateSerializer(data=request.data, context={'request': request, 'sede_id': sede_id})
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
                incidente = Incidente.objects.create(**serializer.validated_data)
                
                log_audit(
                    request,
                    action=AuditAction.CONFIG_CHANGE,  # No hay acción específica para incidente
                    entidad=AuditEntity.INCIDENTE,
                    entidad_id=incidente.id,
                    datos_nuevos={
                        'descripcion': incidente.descripcion,
                        'severidad': incidente.severidad,
                        'visita': str(incidente.visita_id),
                    }
                )
                
                response_serializer = IncidenteSerializer(incidente)
                return Response({"data": response_serializer.data}, status=status.HTTP_201_CREATED)
                
        except Exception as e:
            logger.exception(f"Error creando incidente: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al crear el incidente.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def retrieve(self, request, sede_id=None, pk=None):
        """Obtiene detalle de un incidente."""
        try:
            incidente = self.get_queryset(request, sede_id).select_related(
                'sede', 'visita', 'visita__visitante', 'reportado_por'
            ).get(id=pk)
        except Incidente.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Incidente no encontrado.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = IncidenteSerializer(incidente)
        return Response({"data": serializer.data})
    
    def partial_update(self, request, sede_id=None, pk=None):
        """Actualiza un incidente (solo admin_sede, super_admin)."""
        # Verificar permisos
        allowed_roles = ['admin_sede', 'super_admin']
        user_role = request.user.rol_global
        if user_role not in allowed_roles:
            if hasattr(request.user, 'sedes_asignadas'):
                usuario_sede = request.user.sedes_asignadas.filter(sede_id=sede_id).first()
                if not usuario_sede or usuario_sede.rol not in allowed_roles:
                    return Response({
                        "error": {"code": "FORBIDDEN", "message": "Solo admin_sede o super_admin pueden actualizar incidentes.", "details": []}
                    }, status=status.HTTP_403_FORBIDDEN)
            else:
                return Response({
                    "error": {"code": "FORBIDDEN", "message": "Solo admin_sede o super_admin pueden actualizar incidentes.", "details": []}
                }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            incidente = self.get_queryset(request, sede_id).get(id=pk)
        except Incidente.DoesNotExist:
            return Response({
                "error": {"code": "NOT_FOUND", "message": "Incidente no encontrado.", "details": []}
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Solo permitir actualizar severidad y descripción
        campos_permitidos = {'severidad', 'descripcion'}
        datos_entrada = {k: v for k, v in request.data.items() if k in campos_permitidos}
        
        if not datos_entrada:
            return Response({
                "error": {
                    "code": "NO_VALID_FIELDS",
                    "message": f"Solo se pueden actualizar: {', '.join(campos_permitidos)}.",
                    "details": []
                }
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            with transaction.atomic():
                datos_anteriores = {
                    'severidad': incidente.severidad,
                    'descripcion': incidente.descripcion,
                }
                
                for campo, valor in datos_entrada.items():
                    setattr(incidente, campo, valor)
                incidente.save(update_fields=list(datos_entrada.keys()) + ['actualizado_en'])
                
                log_audit(
                    request,
                    action=AuditAction.CONFIG_CHANGE,
                    entidad=AuditEntity.INCIDENTE,
                    entidad_id=incidente.id,
                    datos_anteriores=datos_anteriores,
                    datos_nuevos=datos_entrada,
                )
                
                response_serializer = IncidenteSerializer(incidente)
                return Response({"data": response_serializer.data}, status=status.HTTP_200_OK)
                
        except Exception as e:
            logger.exception(f"Error actualizando incidente: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al actualizar el incidente.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


