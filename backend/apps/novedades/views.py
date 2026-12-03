"""
Vistas para el Libro Digital de Novedades.
API completa: turnos, entradas, adjuntos, PDF, QR, estadísticas.
"""
import logging
from django.db import transaction, models
from django.db.models import Count, Q
from django.utils import timezone
from django.http import FileResponse, Http404
from rest_framework.views import APIView
from rest_framework.viewsets import ViewSet
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.decorators import action

from .models import TurnoGuardia, EntradaNovedad, AdjuntoNovedad, CronogramaGuardia
from .serializers import (
    TurnoGuardiaSerializer, TurnoGuardiaListSerializer, TurnoAbrirSerializer,
    TurnoCerrarSerializer, EntradaNovedadSerializer, EntradaNovedadListSerializer,
    EntradaNovedadCreateSerializer, AdjuntoNovedadSerializer, AdjuntoUploadSerializer,
    QRValidateSerializer, PDFGenerateSerializer, StatsSerializer, CronogramaGuardiaSerializer,
)
from .filters import TurnoGuardiaFilter, EntradaNovedadFilter
from .permissions import (
    HasNovedadesRole, HasCronogramaRole, CanCreateNovedad, CanCloseTurno, CanGeneratePDF,
    CanViewEstadisticas, IsPublicQRValidation, NovedadesPermissionMixin
)
from .services import (
    TurnoService, FeErratasService, HashService, PDFService, NotificationService, ConflictError
)

logger = logging.getLogger('scgv.novedades.views')


# ==============================================================================
# VIEWSETS PRINCIPALES
# ==============================================================================

class TurnoGuardiaViewSet(NovedadesPermissionMixin, ViewSet):
    """
    ViewSet para gestión de turnos de guardia.
    
    Endpoints:
    - GET    /api/sedes/{sede_id}/novedades/turnos/           -> list (con filtros)
    - POST   /api/sedes/{sede_id}/novedades/turnos/           -> abrir turno
    - GET    /api/sedes/{sede_id}/novedades/turnos/{id}/      -> retrieve
    - POST   /api/sedes/{sede_id}/novedades/turnos/{id}/cerrar/ -> cerrar turno
    - GET    /api/sedes/{sede_id}/novedades/turnos/{id}/pdf/  -> generar PDF
    - GET    /api/sedes/{sede_id}/novedades/turnos/activo/    -> turno activo actual
    - GET    /api/sedes/{sede_id}/novedades/turnos/stats/     -> estadísticas
    """
    
    filterset_class = TurnoGuardiaFilter
    
    def get_queryset(self, request, sede_id):
        return TurnoGuardia.objects.filter(sede_id=sede_id).select_related(
            'guardia_relevo', 'supervisor_cierre'
        ).prefetch_related('entradas__guardia').order_by('-fecha', '-hora_inicio')
    
    def list(self, request, sede_id=None):
        """Lista turnos con filtros y paginación."""
        queryset = self.get_queryset(request, sede_id)
        
        # Aplicar filtros
        filterset = TurnoGuardiaFilter(request.query_params, queryset=queryset)
        if not filterset.is_valid():
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": "Filtros inválidos.", "details": filterset.errors}
            }, status=status.HTTP_400_BAD_REQUEST)
        
        queryset = filterset.qs
        
        # Paginación
        from apps.core.query_params import parse_pagination_params
        try:
            page, page_size = parse_pagination_params(request.query_params, default_size=20, max_size=100)
        except ValueError:
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": "Parámetros de paginación inválidos.", "details": []}
            }, status=status.HTTP_400_BAD_REQUEST)
        start = (page - 1) * page_size
        end = start + page_size
        
        total = queryset.count()
        items = queryset[start:end]
        
        serializer = TurnoGuardiaListSerializer(items, many=True)
        return Response({
            "data": serializer.data,
            "pagination": {
                "page": page, "page_size": page_size,
                "total": total, "total_pages": (total + page_size - 1) // page_size,
            }
        })
    
    def create(self, request, sede_id=None):
        """Abre un nuevo turno de guardia."""
        payload = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)
        if not payload.get('guardia_id'):
            payload.pop('guardia_id', None)
        if not payload.get('turno'):
            payload.pop('turno', None)
        if not payload.get('fecha'):
            payload.pop('fecha', None)

        serializer = TurnoAbrirSerializer(data=payload)
        if not serializer.is_valid():
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": "Datos inválidos.", "details": serializer.errors}
            }, status=status.HTTP_400_BAD_REQUEST)
        
        data = serializer.validated_data
        guardia_id = str(data.get('guardia_id') or request.user.id)
        turno = data.get('turno')
        fecha = data.get('fecha')
        observaciones = data.get('observaciones', '')
        
        try:
            nuevo_turno = TurnoService.abrir_turno(
                sede_id=sede_id,
                guardia_id=guardia_id,
                turno=turno,
                fecha=fecha,
                observaciones=observaciones
            )
        except ConflictError as e:
            return Response({
                "error": {"code": "CONFLICT", "message": str(e), "details": []}
            }, status=status.HTTP_409_CONFLICT)
        except ValueError as e:
            return Response({
                "error": {"code": "INVALID_DATA", "message": str(e), "details": []}
            }, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.exception(f"Error abriendo turno: {e}")
            return Response({
                "error": {"code": "INTERNAL_ERROR", "message": "Error interno al abrir turno.", "details": []}
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        serializer = TurnoGuardiaSerializer(nuevo_turno)
        return Response({"data": serializer.data}, status=status.HTTP_201_CREATED)
    
    def retrieve(self, request, sede_id=None, pk=None):
        """Obtiene detalle de un turno con sus entradas."""
        try:
            turno = TurnoGuardia.objects.select_related(
                'guardia_relevo', 'supervisor_cierre'
            ).prefetch_related(
                'entradas__guardia', 'entradas__adjuntos', 'entradas__ubicacion'
            ).get(id=pk, sede_id=sede_id)
        except TurnoGuardia.DoesNotExist:
            return Response({"error": {"code": "NOT_FOUND", "message": "Turno no encontrado."}}, status=404)
        
        serializer = TurnoGuardiaSerializer(turno)
        return Response({"data": serializer.data})
    
    @action(detail=True, methods=['post'], url_path='cerrar')
    def cerrar(self, request, sede_id=None, pk=None):
        """Cierra un turno (calcula seal_hash y firma)."""
        payload = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)
        if not payload.get('supervisor_id'):
            payload.pop('supervisor_id', None)

        serializer = TurnoCerrarSerializer(data=payload)
        if not serializer.is_valid():
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": "Datos inválidos.", "details": serializer.errors}
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            supervisor_id = str(serializer.validated_data.get('supervisor_id') or request.user.id)
            turno = TurnoService.cerrar_turno(
                turno_id=pk,
                supervisor_id=supervisor_id,
                observaciones=serializer.validated_data.get('observaciones', '')
            )
        except ValueError as e:
            return Response({"error": {"code": "INVALID_STATE", "message": str(e)}}, status=400)
        except Exception as e:
            logger.exception(f"Error cerrando turno: {e}")
            return Response({"error": {"code": "INTERNAL_ERROR", "message": "Error interno."}}, status=500)
        
        serializer = TurnoGuardiaSerializer(turno)
        return Response({"data": serializer.data})
    
    @action(detail=True, methods=['get'], url_path='pdf')
    def pdf(self, request, sede_id=None, pk=None):
        """Genera y descarga PDF oficial del turno."""
        try:
            turno = TurnoGuardia.objects.get(id=pk, sede_id=sede_id)
        except TurnoGuardia.DoesNotExist:
            return Response({"error": {"code": "NOT_FOUND", "message": "Turno no encontrado."}}, status=404)
        
        if not turno.is_closed:
            return Response({"error": {"code": "INVALID_STATE", "message": "Solo turnos cerrados pueden generar PDF."}}, status=400)
        
        try:
            pdf_bytes, hmac_hash = PDFService.generate_pdf_with_hmac_metadata(turno)
        except ValueError as e:
            return Response({"error": {"code": "INVALID_STATE", "message": str(e)}}, status=400)
        except Exception as e:
            logger.exception(f"Error generando PDF: {e}")
            return Response({"error": {"code": "INTERNAL_ERROR", "message": "Error generando PDF."}}, status=500)
        
        from django.http import HttpResponse
        response = HttpResponse(pdf_bytes, content_type='application/pdf')
        filename = f"libro_novedades_{turno.numero_folio}_{timezone.now().strftime('%Y%m%d')}.pdf"
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        response['X-PDF-HMAC'] = hmac_hash
        return response
    
    @action(detail=False, methods=['get'], url_path='activo')
    def activo(self, request, sede_id=None):
        """Obtiene el turno activo actual de la sede."""
        turno = TurnoService.get_turno_activo(sede_id)
        if not turno:
            return Response({"data": None, "message": "No hay turno activo en esta sede."})
        
        serializer = TurnoGuardiaSerializer(turno)
        return Response({"data": serializer.data})
    
    @action(detail=False, methods=['get'], url_path='stats')
    def stats(self, request, sede_id=None):
        """Estadísticas del libro de novedades por sede."""
        # Parámetros de fecha
        fecha_inicio = request.query_params.get('fecha_inicio')
        fecha_fin = request.query_params.get('fecha_fin')
        
        queryset = TurnoGuardia.objects.filter(sede_id=sede_id)
        if fecha_inicio:
            queryset = queryset.filter(fecha__gte=fecha_inicio)
        if fecha_fin:
            queryset = queryset.filter(fecha__lte=fecha_fin)
        
        # Agregaciones
        stats = queryset.aggregate(
            total_turnos=Count('id'),
            turnos_abiertos=Count('id', filter=Q(is_closed=False)),
            turnos_cerrados=Count('id', filter=Q(is_closed=True)),
        )
        
        # Entradas agregadas
        from apps.novedades.models import EntradaNovedad
        entradas_qs = EntradaNovedad.objects.filter(turno__sede_id=sede_id)
        if fecha_inicio:
            entradas_qs = entradas_qs.filter(created_at__date__gte=fecha_inicio)
        if fecha_fin:
            entradas_qs = entradas_qs.filter(created_at__date__lte=fecha_fin)
        
        stats['total_entradas'] = entradas_qs.count()
        
        # Por tipo
        stats['entradas_por_tipo'] = dict(
            entradas_qs.values('tipo').annotate(c=Count('id')).values_list('tipo', 'c')
        )
        
        # Por severidad
        stats['entradas_por_severidad'] = dict(
            entradas_qs.values('severidad').annotate(c=Count('id')).values_list('severidad', 'c')
        )
        
        # Por guardia
        stats['entradas_por_guardia'] = dict(
            entradas_qs.values('guardia__username').annotate(c=Count('id')).values_list('guardia__username', 'c')
        )
        
        # Turnos sin cerrar
        turnos_abiertos = TurnoGuardia.objects.filter(sede_id=sede_id, is_closed=False).values(
            'id', 'numero_folio', 'fecha', 'turno', 'guardia_relevo__username'
        )
        stats['turnos_sin_cerrar'] = list(turnos_abiertos)
        
        serializer = StatsSerializer(stats)
        return Response({"data": serializer.data})


class EntradaNovedadViewSet(NovedadesPermissionMixin, ViewSet):
    """
    ViewSet para gestión de entradas de novedad.
    
    Endpoints:
    - GET    /api/sedes/{sede_id}/novedades/entradas/           -> list (con filtros)
    - POST   /api/sedes/{sede_id}/novedades/entradas/           -> crear entrada
    - GET    /api/sedes/{sede_id}/novedades/entradas/{id}/      -> retrieve
    - PATCH  /api/sedes/{sede_id}/novedades/entradas/{id}/      -> Fe de Erratas (partial_update)
    - POST   /api/sedes/{sede_id}/novedades/entradas/{id}/adjuntos/ -> subir adjuntos
    """
    
    filterset_class = EntradaNovedadFilter
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    permission_map = {
        'list': ['novedades.ver'],
        'retrieve': ['novedades.ver'],
        'create': ['novedades.crear'],
        'partial_update': ['novedades.crear'],
        'pdf': ['novedades.pdf', 'novedades.ver'],
    }
    
    def get_queryset(self, request, sede_id):
        return EntradaNovedad.objects.filter(
            turno__sede_id=sede_id
        ).select_related(
            'turno', 'guardia', 'ubicacion', 'visita_ref', 'vehiculo_ref', 'alerta_ref', 'corrige_a'
        ).prefetch_related('adjuntos').order_by('turno', 'numero_entrada')
    
    def list(self, request, sede_id=None):
        """Lista entradas con filtros avanzados y paginación."""
        queryset = self.get_queryset(request, sede_id)
        
        filterset = EntradaNovedadFilter(request.query_params, queryset=queryset)
        if not filterset.is_valid():
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": "Filtros inválidos.", "details": filterset.errors}
            }, status=status.HTTP_400_BAD_REQUEST)
        
        queryset = filterset.qs
        
        from apps.core.query_params import parse_pagination_params
        try:
            page, page_size = parse_pagination_params(request.query_params, default_size=50, max_size=200)
        except ValueError:
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": "Parámetros de paginación inválidos.", "details": []}
            }, status=status.HTTP_400_BAD_REQUEST)
        start = (page - 1) * page_size
        end = start + page_size
        
        total = queryset.count()
        items = queryset[start:end]
        
        serializer = EntradaNovedadListSerializer(items, many=True)
        return Response({
            "data": serializer.data,
            "pagination": {
                "page": page, "page_size": page_size,
                "total": total, "total_pages": (total + page_size - 1) // page_size,
            }
        })
    
    def create(self, request, sede_id=None):
        """Crea nueva entrada de novedad (inmutable tras confirmar)."""
        serializer = EntradaNovedadCreateSerializer(
            data=request.data,
            context={'request': request, 'sede_id': str(sede_id) if sede_id else None},
        )
        if not serializer.is_valid():
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": "Datos inválidos.", "details": serializer.errors}
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Obtener turno activo
        turno = TurnoService.get_turno_activo(sede_id)
        if not turno:
            return Response({
                "error": {"code": "NO_ACTIVE_TURNO", "message": "No hay turno activo en esta sede."}
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if turno.is_closed:
            return Response({
                "error": {"code": "TURNO_CLOSED", "message": "El turno actual está cerrado."}
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            with transaction.atomic():
                # Bloquear el turno para evitar colisiones concurrentes en numero_entrada
                turno = TurnoGuardia.objects.select_for_update().get(id=turno.id)
                if turno.is_closed:
                    return Response({
                        "error": {"code": "TURNO_CLOSED", "message": "El turno actual está cerrado."}
                    }, status=status.HTTP_400_BAD_REQUEST)

                ultimo = turno.entradas.aggregate(max_num=models.Max('numero_entrada'))['max_num'] or 0
                numero_entrada = ultimo + 1

                validated = dict(serializer.validated_data)
                adjuntos_files = validated.pop('adjuntos', [])
                if not (validated.get('reportado_por_nombre') or '').strip():
                    validated['reportado_por_nombre'] = (
                        request.user.get_full_name() or request.user.username
                    )
                else:
                    validated['reportado_por_nombre'] = validated['reportado_por_nombre'].strip()
                validated['reportado_por_dni'] = (validated.get('reportado_por_dni') or '').strip()

                # Crear entrada
                entrada = EntradaNovedad.objects.create(
                    sede_id=sede_id,
                    turno=turno,
                    numero_entrada=numero_entrada,
                    guardia=request.user,
                    **validated,
                )
                
                # Calcular y guardar entry_hash
                entrada.entry_hash = entrada.compute_hash()
                entrada.is_locked = True
                entrada.save(update_fields=['entry_hash', 'is_locked'])
                
                # Procesar adjuntos (convertidos a WebP y almacenados en ficherobyte)
                for f in adjuntos_files:
                    _guardar_adjunto_novedad(entrada, f)
                
                logger.info(f"Entrada creada: turno {turno.numero_folio} # {entrada.numero_entrada} por {request.user.username}")

        except Exception as e:
            from apps.core.services.image_service import PhotoValidationError
            if isinstance(e, PhotoValidationError):
                return Response({"error": {"code": "VALIDATION_ERROR", "message": str(e)}}, status=400)
            logger.exception(f"Error creando entrada: {e}")
            return Response({"error": {"code": "INTERNAL_ERROR", "message": "Error interno."}}, status=500)
        
        serializer = EntradaNovedadSerializer(entrada)
        return Response({"data": serializer.data}, status=status.HTTP_201_CREATED)
    
    def retrieve(self, request, sede_id=None, pk=None):
        """Obtiene detalle de una entrada."""
        try:
            entrada = self.get_queryset(request, sede_id).get(id=pk)
        except EntradaNovedad.DoesNotExist:
            return Response({"error": {"code": "NOT_FOUND", "message": "Entrada no encontrada."}}, status=404)
        
        serializer = EntradaNovedadSerializer(entrada)
        return Response({"data": serializer.data})

    @action(detail=True, methods=['get'], url_path='pdf')
    def pdf(self, request, sede_id=None, pk=None):
        """Genera y descarga el PDF individual de un asiento del libro de novedades."""
        try:
            entrada = self.get_queryset(request, sede_id).get(id=pk)
        except EntradaNovedad.DoesNotExist:
            return Response({"error": {"code": "NOT_FOUND", "message": "Asiento no encontrado."}}, status=404)

        try:
            pdf_bytes, hmac_hash = PDFService.generate_entrada_pdf(entrada)
        except Exception as e:
            logger.exception(f"Error generando PDF del asiento: {e}")
            return Response({"error": {"code": "INTERNAL_ERROR", "message": "Error generando PDF del asiento."}}, status=500)

        from django.http import HttpResponse
        response = HttpResponse(pdf_bytes, content_type='application/pdf')
        filename = f"asiento_{entrada.turno.numero_folio}_n{entrada.numero_entrada}.pdf"
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        response['X-PDF-HMAC'] = hmac_hash
        return response
    
    def partial_update(self, request, sede_id=None, pk=None):
        """
        Fe de Erratas: solo permite agregar corrección vinculada a entrada original.
        La entrada original NO se modifica (inmutable).
        """
        try:
            entrada_original = self.get_queryset(request, sede_id).get(id=pk)
        except EntradaNovedad.DoesNotExist:
            return Response({"error": {"code": "NOT_FOUND", "message": "Entrada no encontrada."}}, status=404)
        
        if not entrada_original.is_locked:
            return Response({"error": {"code": "NOT_LOCKED", "message": "Solo se puede corregir entradas confirmadas."}}, status=400)
        
        if entrada_original.tipo == 'fe_erratas':
            return Response({"error": {"code": "INVALID_TYPE", "message": "No se puede corregir una Fe de Erratas."}}, status=400)
        
        # Datos para Fe de Erratas (sanitizados con bleach)
        from .serializers import sanitize_rich_html
        descripcion = sanitize_rich_html(request.data.get('descripcion') or '')
        motivo = sanitize_rich_html(request.data.get('motivo') or '')

        if not descripcion:
            return Response({"error": {"code": "MISSING_DESCRIPCION", "message": "Descripción de corrección requerida."}}, status=400)
        
        try:
            fe_erratas = FeErratasService.crear_fe_erratas(
                entrada_original=entrada_original,
                guardia_id=request.user.id,
                descripcion_corregida=descripcion,
                motivo=motivo
            )
            
            # Notificar
            NotificationService.notificar_fe_erratas(fe_erratas, request.user)
            
        except ValueError as e:
            return Response({"error": {"code": "INVALID_DATA", "message": str(e)}}, status=400)
        except Exception as e:
            logger.exception(f"Error creando Fe de Erratas: {e}")
            return Response({"error": {"code": "INTERNAL_ERROR", "message": "Error interno."}}, status=500)
        
        serializer = EntradaNovedadSerializer(fe_erratas)
        return Response({"data": serializer.data}, status=status.HTTP_201_CREATED)
    
    @action(detail=True, methods=['post'], url_path='adjuntos', parser_classes=[MultiPartParser, FormParser])
    def upload_adjuntos(self, request, sede_id=None, pk=None):
        """Sube adjuntos a una entrada existente."""
        try:
            entrada = self.get_queryset(request, sede_id).get(id=pk)
        except EntradaNovedad.DoesNotExist:
            return Response({"error": {"code": "NOT_FOUND", "message": "Entrada no encontrada."}}, status=404)
        
        if entrada.adjuntos.count() >= 3:
            return Response({"error": {"code": "MAX_ADJUNTOS", "message": "Máximo 3 adjuntos por entrada."}}, status=400)
        
        serializer = AdjuntoUploadSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"error": {"code": "VALIDATION_ERROR", "details": serializer.errors}}, status=400)
        
        files = serializer.validated_data['archivos']
        adjuntos_creados = []
        from apps.core.services.image_service import PhotoValidationError

        try:
            for f in files:
                adjuntos_creados.append(_guardar_adjunto_novedad(entrada, f))
        except PhotoValidationError as e:
            return Response({"error": {"code": "VALIDATION_ERROR", "message": str(e)}}, status=400)
        
        serializer = AdjuntoNovedadSerializer(adjuntos_creados, many=True)
        return Response({"data": serializer.data}, status=status.HTTP_201_CREATED)


# ==============================================================================
# ENDPOINTS ESPECIALES: QR, VALIDACIÓN, ESTADÍSTICAS
# ==============================================================================

def _guardar_adjunto_novedad(entrada: EntradaNovedad, file_obj) -> AdjuntoNovedad:
    """Convierte a WebP, cifra en FicheroByte y crea el registro AdjuntoNovedad con tamano_bytes real."""
    from apps.core.models import FicheroByte
    from apps.core.services.image_service import sanitizar_y_cifrar_foto

    storage_path, file_hash = sanitizar_y_cifrar_foto(
        file_obj, str(entrada.id), entidad_tipo='novedad_adjunto'
    )
    webp_size = file_obj.size
    if storage_path.startswith('db://ficherobyte/'):
        fid = storage_path.split('db://ficherobyte/', 1)[1].strip()
        fb_size = FicheroByte.objects.filter(id=fid).values_list('tamano_bytes', flat=True).first()
        if fb_size is not None:
            webp_size = fb_size

    return AdjuntoNovedad.objects.create(
        entrada=entrada,
        archivo=storage_path,
        mime_type='image/webp',
        tamano_bytes=webp_size,
        checksum=file_hash,
    )


class AdjuntoNovedadDownloadView(APIView):
    """
    GET /api/sedes/{sede_id}/novedades/adjuntos/{adjunto_id}/
    Descifra y sirve el adjunto WebP desde FicheroByte validando acceso a la sede.
    """
    permission_classes = [HasNovedadesRole]

    def get(self, request, sede_id=None, adjunto_id=None):
        import hashlib
        import hmac
        from django.http import StreamingHttpResponse
        from apps.core.services.image_service import descifrar_foto

        adjunto = (
            AdjuntoNovedad.objects.select_related('entrada__turno')
            .filter(id=adjunto_id, entrada__turno__sede_id=sede_id)
            .first()
        )
        if not adjunto or not adjunto.archivo:
            return Response({"error": {"code": "NOT_FOUND", "message": "Adjunto no encontrado."}}, status=404)

        try:
            imagen_bytes = descifrar_foto(str(adjunto.archivo), str(adjunto.entrada_id))
        except ValueError:
            return Response({"error": {"code": "NOT_FOUND", "message": "Archivo de adjunto no encontrado."}}, status=404)

        if adjunto.checksum:
            actual_hash = hashlib.sha256(imagen_bytes).hexdigest()
            if not hmac.compare_digest(actual_hash, adjunto.checksum):
                return Response(
                    {"error": {"code": "INTEGRITY_ERROR", "message": "El adjunto no pasa la verificación de integridad."}},
                    status=500,
                )

        response = StreamingHttpResponse(iter([imagen_bytes]), content_type='image/webp')
        response['Content-Length'] = len(imagen_bytes)
        response['Cache-Control'] = 'private, max-age=0, no-store'
        response['X-Content-Type-Options'] = 'nosniff'
        response['Content-Disposition'] = 'inline; filename="imagen.webp"'
        return response


class QRValidateView(APIView):
    """
    GET /api/sedes/{sede_id}/novedades/validate/{folio}/
    
    Valida QR Ed25519 (público con token) o verifica un folio cerrado (autenticado con permiso en la sede).
    """
    permission_classes = [IsPublicQRValidation]

    def get(self, request, sede_id=None, folio=None):
        qr_token = request.query_params.get('token') or request.headers.get('X-QR-Token')

        if not qr_token:
            user = getattr(request, 'user', None)
            if not user or not user.is_authenticated:
                return Response({"valid": False, "error": "AUTHENTICATION_REQUIRED"}, status=401)
            is_global = getattr(user, 'rol_global', '') in ('super_admin', 'auditor_global')
            has_sede_role = user.sedes_asignadas.filter(
                sede_id=sede_id, rol__in=['seguridad', 'admin_sede', 'auditor_local']
            ).exists()
            if not (is_global or has_sede_role):
                return Response({"valid": False, "error": "FORBIDDEN"}, status=403)

        # Buscar turno por folio dentro de la sede
        try:
            turno = TurnoGuardia.objects.get(sede_id=sede_id, numero_folio=folio)
        except TurnoGuardia.DoesNotExist:
            return Response({"valid": False, "error": "FOLIO_NOT_FOUND"}, status=404)

        if not turno.is_closed:
            return Response({"valid": False, "error": "TURNO_NOT_CLOSED"}, status=400)

        turno_payload = TurnoGuardiaSerializer(turno).data

        if not qr_token:
            payload_res = {
                "valid": True,
                "folio": folio,
                "seal_hash": turno.seal_hash,
                "match": True,
                "turno": turno_payload,
            }
            return Response({**payload_res, "data": payload_res})

        result = HashService.verify_qr_offline(qr_token)
        if not result['valid']:
            return Response({
                "valid": False,
                "error": result['error'],
                "folio": folio,
            }, status=400)

        payload = result['payload']
        if payload.get('folio') != folio:
            return Response({"valid": False, "error": "FOLIO_MISMATCH"}, status=400)
        if str(payload.get('sede_id')) != str(sede_id):
            return Response({"valid": False, "error": "SEDE_MISMATCH"}, status=400)

        seal_match = hmac.compare_digest(payload.get('seal', ''), turno.seal_hash)
        if not seal_match:
            return Response({
                "valid": False,
                "match": False,
                "error": "SEAL_MISMATCH",
                "folio": folio,
            }, status=400)

        payload_res = {
            "valid": True,
            "folio": folio,
            "seal_hash": turno.seal_hash,
            "match": True,
            "timestamp": payload.get('exp'),
            "turno": turno_payload,
        }
        return Response({**payload_res, "data": payload_res})


class ValidarQRPublicoView(APIView):
    """
    GET /api/novedades/validate/{folio}/
    
    Endpoint público global (sin sede_id en URL) para validación QR.
    """
    authentication_classes = []
    permission_classes = [IsPublicQRValidation]
    
    def get(self, request, folio=None):
        qr_token = request.query_params.get('token') or request.headers.get('X-QR-Token')
        
        if not qr_token:
            return Response({"valid": False, "error": "MISSING_TOKEN"}, status=400)
        
        result = HashService.verify_qr_offline(qr_token)
        
        if not result['valid']:
            return Response({"valid": False, "error": result['error']}, status=400)
        
        payload = result['payload']
        sede_id = payload.get('sede_id')
        folio_payload = payload.get('folio')
        
        # Verificar folio coincide
        if folio_payload != folio:
            return Response({"valid": False, "error": "FOLIO_MISMATCH"}, status=400)
        
        # Buscar turno en BD (usando all_objects para evitar filtrado por X-Sede-Id en endpoint público)
        try:
            turno = TurnoGuardia.all_objects.get(sede_id=sede_id, numero_folio=folio)
        except TurnoGuardia.DoesNotExist:
            return Response({"valid": False, "error": "FOLIO_NOT_FOUND"}, status=404)
        
        if not turno.is_closed:
            return Response({"valid": False, "error": "TURNO_NOT_CLOSED"}, status=400)
        
        seal_match = hmac.compare_digest(payload.get('seal', ''), turno.seal_hash)
        if not seal_match:
            return Response({
                "valid": False,
                "match": False,
                "error": "SEAL_MISMATCH",
                "folio": folio,
            }, status=400)
        
        return Response({
            "valid": seal_match,
            "folio": folio,
            "sede_id": sede_id,
            "seal_hash": turno.seal_hash,
            "match": seal_match,
            "timestamp": payload.get('exp'),
        })


# Importar módulos necesarios
import hmac
from django.db import models


class CronogramaGuardiaViewSet(ViewSet):
    """
    ViewSet para Cronograma de Guardia por Sede.
    Endpoints:
    - GET    /api/sedes/{sede_id}/novedades/cronograma/
    - POST   /api/sedes/{sede_id}/novedades/cronograma/
    - PATCH  /api/sedes/{sede_id}/novedades/cronograma/{id}/
    - DELETE /api/sedes/{sede_id}/novedades/cronograma/{id}/
    - GET    /api/sedes/{sede_id}/novedades/cronograma/en-turno/
    - GET    /api/sedes/{sede_id}/novedades/cronograma/guardias/
    """
    permission_classes = [HasCronogramaRole]

    def list(self, request, sede_id=None):
        qs = CronogramaGuardia.objects.filter(sede_id=sede_id, activo=True).select_related('guardia_usuario', 'puesto_area')
        fecha = request.query_params.get('fecha')
        fecha_inicio = request.query_params.get('fecha_inicio')
        fecha_fin = request.query_params.get('fecha_fin')
        turno = request.query_params.get('turno')
        if fecha:
            qs = qs.filter(fecha=fecha)
        if fecha_inicio:
            qs = qs.filter(fecha__gte=fecha_inicio)
        if fecha_fin:
            qs = qs.filter(fecha__lte=fecha_fin)
        if turno:
            qs = qs.filter(turno=turno)
        serializer = CronogramaGuardiaSerializer(qs.order_by('fecha', 'turno', 'puesto'), many=True)
        return Response({"data": serializer.data})

    def create(self, request, sede_id=None):
        serializer = CronogramaGuardiaSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": "Datos inválidos.", "details": serializer.errors}
            }, status=status.HTTP_400_BAD_REQUEST)
        item = serializer.save(sede_id=sede_id, creado_por=request.user)
        return Response({"data": CronogramaGuardiaSerializer(item).data}, status=status.HTTP_201_CREATED)

    def partial_update(self, request, sede_id=None, pk=None):
        try:
            item = CronogramaGuardia.objects.get(id=pk, sede_id=sede_id, activo=True)
        except CronogramaGuardia.DoesNotExist:
            return Response({"error": {"code": "NOT_FOUND", "message": "Registro no encontrado."}}, status=404)
        serializer = CronogramaGuardiaSerializer(item, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response({
                "error": {"code": "VALIDATION_ERROR", "message": "Datos inválidos.", "details": serializer.errors}
            }, status=status.HTTP_400_BAD_REQUEST)
        item = serializer.save()
        return Response({"data": CronogramaGuardiaSerializer(item).data})

    def destroy(self, request, sede_id=None, pk=None):
        try:
            item = CronogramaGuardia.objects.get(id=pk, sede_id=sede_id, activo=True)
        except CronogramaGuardia.DoesNotExist:
            return Response({"error": {"code": "NOT_FOUND", "message": "Registro no encontrado."}}, status=404)
        item.activo = False
        item.save(update_fields=['activo', 'actualizado_en'])
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False, methods=['get'], url_path='en-turno')
    def en_turno(self, request, sede_id=None):
        """Retorna el turno actual por hora local de la sede y los guardias asignados hoy."""
        from zoneinfo import ZoneInfo
        from apps.tenants.models import Sede
        sede = Sede.objects.filter(id=sede_id).first()
        tz = ZoneInfo(sede.timezone if sede and sede.timezone else 'America/Caracas')
        hoy = timezone.now().astimezone(tz).date()
        turno_actual = TurnoService.get_turno_actual(str(sede_id))

        asignados_ahora = CronogramaGuardia.objects.filter(
            sede_id=sede_id, fecha=hoy, turno=turno_actual, activo=True
        ).select_related('guardia_usuario', 'puesto_area')

        programados_hoy = CronogramaGuardia.objects.filter(
            sede_id=sede_id, fecha=hoy, activo=True
        ).select_related('guardia_usuario', 'puesto_area').order_by('turno', 'puesto')

        from apps.tenants.models import AreaSede
        areas = AreaSede.objects.filter(sede_id=sede_id, activo=True).order_by('nombre')
        ahora_list = list(asignados_ahora)
        puestos_cobertura = []
        for area in areas:
            match = next(
                (
                    g for g in ahora_list
                    if g.puesto_area_id == area.id
                    or (g.puesto or '').strip().lower() == area.nombre.strip().lower()
                ),
                None,
            )
            puestos_cobertura.append({
                "id": str(area.id),
                "nombre": area.nombre,
                "codigo": area.codigo,
                "descripcion": area.descripcion,
                "guardia_actual": CronogramaGuardiaSerializer(match).data if match else None,
            })

        return Response({
            "data": {
                "fecha": hoy.isoformat(),
                "turno_actual": turno_actual,
                "turno_actual_display": dict(TurnoGuardia.TURNOS).get(turno_actual, turno_actual),
                "en_turno_ahora": CronogramaGuardiaSerializer(ahora_list, many=True).data,
                "programados_hoy": CronogramaGuardiaSerializer(programados_hoy, many=True).data,
                "puestos_cobertura": puestos_cobertura,
            }
        })

    @action(detail=False, methods=['get', 'post', 'delete'], url_path='puestos')
    def puestos(self, request, sede_id=None):
        """
        Catálogo de puestos/puntos de vigilancia de la sede (AreaSede).
        GET    /api/sedes/{sede_id}/novedades/cronograma/puestos/
        POST   /api/sedes/{sede_id}/novedades/cronograma/puestos/  { nombre, descripcion? }
        DELETE /api/sedes/{sede_id}/novedades/cronograma/puestos/?id=<uuid>
        """
        from apps.tenants.models import AreaSede
        import re

        if request.method == 'GET':
            areas = AreaSede.objects.filter(sede_id=sede_id, activo=True).order_by('nombre')
            return Response({
                "data": [
                    {
                        "id": str(a.id),
                        "nombre": a.nombre,
                        "codigo": a.codigo,
                        "descripcion": a.descripcion,
                    }
                    for a in areas
                ]
            })

        if request.method == 'POST':
            nombre = ' '.join((request.data.get('nombre') or '').split())
            descripcion = (request.data.get('descripcion') or '').strip()
            if not nombre:
                return Response(
                    {"error": {"code": "VALIDATION_ERROR", "message": "El nombre del puesto es obligatorio."}},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            existing = AreaSede.objects.filter(sede_id=sede_id, nombre__iexact=nombre).first()
            if existing:
                if not existing.activo:
                    existing.activo = True
                    existing.descripcion = descripcion or existing.descripcion
                    existing.save(update_fields=['activo', 'descripcion'])
                return Response({
                    "data": {
                        "id": str(existing.id),
                        "nombre": existing.nombre,
                        "codigo": existing.codigo,
                        "descripcion": existing.descripcion,
                    }
                }, status=status.HTTP_200_OK)

            base_code = re.sub(r'[^A-Z0-9]+', '_', nombre.upper()).strip('_')[:15] or 'PUESTO'
            codigo = base_code
            idx = 1
            while AreaSede.objects.filter(sede_id=sede_id, codigo=codigo).exists():
                idx += 1
                codigo = f"{base_code[:12]}_{idx}"
            area = AreaSede.objects.create(
                sede_id=sede_id,
                nombre=nombre,
                codigo=codigo,
                descripcion=descripcion,
                activo=True,
            )
            return Response({
                "data": {
                    "id": str(area.id),
                    "nombre": area.nombre,
                    "codigo": area.codigo,
                    "descripcion": area.descripcion,
                }
            }, status=status.HTTP_201_CREATED)

        # DELETE
        puesto_id = request.query_params.get('id') or request.data.get('id')
        if not puesto_id:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Debe indicar el id del puesto."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        area = AreaSede.objects.filter(id=puesto_id, sede_id=sede_id, activo=True).first()
        if not area:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Puesto no encontrado."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        area.activo = False
        area.save(update_fields=['activo'])
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False, methods=['get'], url_path='guardias')
    def guardias(self, request, sede_id=None):
        """Lista usuarios con rol seguridad o admin_sede asignados a la sede."""
        from apps.tenants.models import UsuarioSede
        us_qs = UsuarioSede.objects.filter(
            sede_id=sede_id,
            rol__in=['seguridad', 'admin_sede'],
            usuario__is_active=True,
        ).select_related('usuario').order_by('usuario__nombre_completo', 'usuario__username')
        data = [
            {
                'id': str(us.usuario.id),
                'username': us.usuario.username,
                'nombre_completo': us.usuario.get_full_name(),
                'rol': us.rol,
            }
            for us in us_qs
        ]
        return Response({"data": data})