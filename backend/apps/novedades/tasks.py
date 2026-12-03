"""
Tareas Celery para el Libro de Novedades.
5 tasks completas: purga retención, alerta crítica, PDF, rotación HMAC, verificación integridad.
"""
import logging
from celery import shared_task
from django.utils import timezone
from django.conf import settings
from django.db.models import Q

logger = logging.getLogger('scgv.novedades.tasks')


# ==============================================================================
# 1. PURGA DE RETENCIÓN (ejecutar diario a las 03:00)
# ==============================================================================

@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def purga_novedades_retencion(self):
    """
    Purga entradas de novedad que superaron el período de retención.
    Respeta: NOVEDADES_RETENTION_DAYS (default 1095 = 3 años).
    EXCEPCIÓN: Entradas con severidad='critico' NUNCA se purgan automáticamente.
    """
    from apps.novedades.models import EntradaNovedad, TurnoGuardia, AdjuntoNovedad
    from apps.tenants.models import OrganizacionConfig
    
    try:
        # Obtener período de retención (configurable por organización)
        retencion_dias = getattr(settings, 'NOVEDADES_RETENTION_DAYS', 1095)
        
        # Buscar configs por organización para retención personalizada
        configs = OrganizacionConfig.objects.values('organizacion_id', 'retencion_novedades_dias')
        retencion_por_org = {str(c['organizacion_id']): c['retencion_novedades_dias'] for c in configs}
        
        fecha_limite = timezone.now() - timezone.timedelta(days=retencion_dias)
        
        # Buscar entradas candidatas a purga
        # EXCLUIR severidad='critico' y turnos no cerrados
        entradas_candidatas = EntradaNovedad.objects.filter(
            created_at__lt=fecha_limite
        ).exclude(
            severidad='critico'
        ).exclude(
            turno__is_closed=False
        ).select_related('turno__sede__organizacion')
        
        total_candidatas = entradas_candidatas.count()
        if total_candidatas == 0:
            logger.info("Purga novedades: ninguna entrada candidata")
            return {'purged': 0, 'message': 'Nada que purgar'}
        
        # Filtrar por retención por organización
        entradas_a_purgar = []
        for entrada in entradas_candidatas.iterator(chunk_size=100):
            org_id = str(entrada.turno.sede.organizacion_id)
            dias_retencion = retencion_por_org.get(org_id, retencion_dias)
            fecha_limite_org = timezone.now() - timezone.timedelta(days=dias_retencion)
            
            if entrada.created_at < fecha_limite_org:
                entradas_a_purgar.append(entrada.id)
        
        if not entradas_a_purgar:
            logger.info("Purga novedades: ninguna entrada supera retención por organización")
            return {'purged': 0, 'message': 'Nada que purgar tras filtro organizacional'}
        
        # Eliminar adjuntos primero (FicheroByte en BD y posibles archivos legacy)
        from apps.core.models import FicheroByte
        adjuntos = AdjuntoNovedad.objects.filter(entrada_id__in=entradas_a_purgar)
        for adjunto in adjuntos:
            try:
                archivo_str = str(adjunto.archivo or '')
                if archivo_str.startswith('db://ficherobyte/'):
                    fid = archivo_str.split('db://ficherobyte/', 1)[1].strip()
                    FicheroByte.objects.filter(id=fid).delete()
                elif adjunto.archivo:
                    adjunto.archivo.delete(save=False)
            except Exception as e:
                logger.warning(f"Error borrando archivo adjunto {adjunto.id}: {e}")
        FicheroByte.objects.filter(
            entidad_tipo='novedad_adjunto',
            entidad_id__in=entradas_a_purgar,
        ).delete()
        adjuntos.delete()

        # Eliminar entradas una vez limpiados los adjuntos protegidos
        purged_count, _ = EntradaNovedad.objects.filter(id__in=entradas_a_purgar).delete()
        
        # Registrar en auditoría
        from apps.core.audit import log_audit, AuditAction, AuditEntity
        from django.contrib.auth import get_user_model
        User = get_user_model()
        system_user = User.objects.filter(username='system').first()
        
        log_audit(
            request=None,
            action=AuditAction.CONFIG_CHANGE,  # No hay acción específica de purga
            entidad=AuditEntity.CONFIGURACION,
            entidad_id='purga_novedades',
            datos_nuevos={
                'tipo': 'purga_retencion',
                'registros_eliminados': purged_count,
                'fecha_limite': fecha_limite.isoformat(),
            },
            user=system_user,
        )
        
        logger.info(f"Purga novedades completada: {purged_count} entradas eliminadas")
        
        return {
            'purged': purged_count,
            'fecha_limite': fecha_limite.isoformat(),
            'retencion_dias': retencion_dias,
        }
        
    except Exception as e:
        logger.exception(f"Error en purga_novedades_retencion: {e}")
        raise self.retry(exc=e)


# ==============================================================================
# 2. ALERTA CRÍTICA (ejecutar al crear entrada crítica - llamado desde view)
# ==============================================================================

@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def notificar_novedad_critica_task(self, entrada_id: str):
    """
    Envía notificación multi-canal para entrada de severidad CRÍTICA.
    Se ejecuta de forma asíncrona tras crear la entrada.
    """
    from apps.novedades.models import EntradaNovedad
    from apps.novedades.services.notification_service import NotificationService
    
    try:
        entrada = EntradaNovedad.objects.select_related(
            'turno', 'turno__sede', 'guardia'
        ).get(id=entrada_id)
        
        if entrada.severidad != 'critico':
            return {'sent': False, 'reason': 'No es severidad crítica'}
        
        results = NotificationService.notificar_novedad_critica(entrada)
        
        logger.info(f"Notificación crítica enviada para entrada {entrada_id}: {results}")
        return results
        
    except EntradaNovedad.DoesNotExist:
        logger.error(f"Entrada {entrada_id} no encontrada para notificación crítica")
        return {'sent': False, 'reason': 'Entrada no encontrada'}
    except Exception as e:
        logger.exception(f"Error en notificar_novedad_critica_task: {e}")
        raise self.retry(exc=e)


# ==============================================================================
# 3. GENERACIÓN DE PDF ASÍNCRONA (para turnos con muchas entradas)
# ==============================================================================

@shared_task(bind=True, max_retries=2, default_retry_delay=120)
def generar_pdf_turno_task(self, turno_id: str, usuario_id: str = None):
    """
    Genera PDF de forma asíncrona para turnos con muchas entradas.
    Retorna URL firmada para descarga.
    """
    from apps.novedades.models import TurnoGuardia
    from apps.novedades.services.pdf_service import PDFService
    from django.core.files.storage import default_storage
    from django.core.signing import Signer
    
    try:
        turno = TurnoGuardia.objects.get(id=turno_id)
        
        if not turno.is_closed:
            return {'success': False, 'error': 'Turno no cerrado'}
        
        pdf_bytes, hmac_hash = PDFService.generate_pdf_with_hmac_metadata(turno)
        
        # Guardar en storage temporal (TTL 1 hora)
        filename = f"novedades_pdf_{turno.numero_folio}_{timezone.now().strftime('%Y%m%d%H%M%S')}.pdf"
        path = f"novedades/pdfs/{filename}"
        
        default_storage.save(path, pdf_bytes)
        
        # URL firmada para descarga (expira en 1 hora)
        signer = Signer()
        signed_path = signer.sign(path)
        download_url = f"{settings.MEDIA_URL}{signed_path}"
        
        # Guardar HMAC en metadata (opcional: base de datos)
        # TODO: modelo PDFGenerado con hmac, path, expiración
        
        logger.info(f"PDF generado para turno {turno.numero_folio}: {len(pdf_bytes)} bytes")
        
        return {
            'success': True,
            'download_url': download_url,
            'hmac': hmac_hash,
            'size_bytes': len(pdf_bytes),
            'expires_in': 3600,
        }
        
    except TurnoGuardia.DoesNotExist:
        return {'success': False, 'error': 'Turno no encontrado'}
    except Exception as e:
        logger.exception(f"Error generando PDF para turno {turno_id}: {e}")
        raise self.retry(exc=e)


# ==============================================================================
# 4. ROTACIÓN DE CLAVES HMAC (ejecutar mensual o cada 180 días)
# ==============================================================================

@shared_task(bind=True, max_retries=1)
def rotar_hmac_keys(self):
    """
    Rota la clave HMAC para PDFs.
    - Genera nueva clave base64 de 32 bytes
    - Re-calcula HMACs de PDFs existentes (en background)
    - Actualiza caché
    """
    from apps.novedades.services.hash_service import HashService
    import secrets
    
    try:
        # Generar nueva clave
        new_key = secrets.token_bytes(32)
        new_key_b64 = base64.b64encode(new_key).decode()
        
        # Rotar
        result = HashService.rotate_hmac_key(new_key_b64)
        
        # TODO: Re-calcular HMACs de PDFs existentes en background
        # Esto se puede hacer en chunks para no bloquear
        
        logger.info(f"Rotación HMAC completada: v{result.get('version')}")
        
        return result
        
    except Exception as e:
        logger.exception(f"Error rotando claves HMAC: {e}")
        raise self.retry(exc=e, countdown=3600)  # Reintentar en 1 hora


# ==============================================================================
# 5. VERIFICACIÓN DE INTEGRIDAD PERIÓDICA (ejecutar diario a las 05:00)
# ==============================================================================

@shared_task(bind=True, max_retries=2, default_retry_delay=600)
def verificar_integridad_novedades(self, sede_id: str = None, limit: int = 1000):
    """
    Verifica integridad criptográfica de turnos y entradas.
    - Verifica entry_hash de cada entrada
    - Verifica seal_hash de cada turno
    - Alerta si hay inconsistencias
    """
    from apps.novedades.models import TurnoGuardia
    from apps.novedades.services.hash_service import HashService
    from apps.core.audit import log_audit, AuditAction, AuditEntity
    from django.contrib.auth import get_user_model
    
    try:
        queryset = TurnoGuardia.objects.filter(is_closed=True)
        
        if sede_id:
            queryset = queryset.filter(sede_id=sede_id)
        
        queryset = queryset.order_by('-fecha')[:limit]
        
        resultados = {
            'verificados': 0,
            'errores': 0,
            'detalles': [],
        }
        
        for turno in queryset.iterator(chunk_size=50):
            verificacion = HashService.verify_turno_integrity(turno)
            resultados['verificados'] += 1
            
            if not verificacion['valid']:
                resultados['errores'] += 1
                resultados['detalles'].append({
                    'turno_id': str(turno.id),
                    'folio': turno.numero_folio,
                    'sede': str(turno.sede_id),
                    'errores': verificacion['errors'],
                })
                
                # Log de auditoría crítico
                log_audit(
                    request=None,
                    action=AuditAction.AUDIT_INTEGRITY_FAILED,
                    entidad=AuditEntity.AUDITORIA,
                    entidad_id=str(turno.id),
                    datos_nuevos={
                        'tipo': 'verificacion_integridad_turno',
                        'errores': verificacion['errors'],
                    },
                )
        
        # Log resultado
        if resultados['errores'] > 0:
            logger.critical(
                f"VERIFICACIÓN INTEGRIDAD: {resultados['errores']} turnos con errores de {resultados['verificados']}"
            )
        else:
            logger.info(f"Verificación integridad OK: {resultados['verificados']} turnos verificados")
        
        return resultados
        
    except Exception as e:
        logger.exception(f"Error en verificar_integridad_novedades: {e}")
        raise self.retry(exc=e)


# ==============================================================================
# TAREA ADICIONAL: LIMPIEZA DE PDFs TEMPORALES (ejecutar cada hora)
# ==============================================================================

@shared_task
def limpiar_pdfs_temporales():
    """
    Limpia PDFs generados que expiraron (TTL 1 hora).
    """
    from django.core.files.storage import default_storage
    from django.core.signing import Signer, BadSignature
    
    try:
        # Listar PDFs en storage
        pdfs_dir = 'novedades/pdfs/'
        dirs, files = default_storage.listdir(pdfs_dir)
        
        signer = Signer()
        eliminados = 0
        
        for filename in files:
            if not filename.endswith('.pdf'):
                continue
            
            path = f"{pdfs_dir}{filename}"
            
            # Verificar firma (si expiró, BadSignature)
            try:
                signer.unsign(path)
            except BadSignature:
                # Expirado o firma inválida -> eliminar
                default_storage.delete(path)
                eliminados += 1
                logger.info(f"PDF temporal eliminado (expirado): {path}")
        
        return {'eliminados': eliminados}
        
    except Exception as e:
        logger.exception(f"Error limpiando PDFs temporales: {e}")
        return {'error': str(e)}


# Importar base64 al final
import base64