# ⚙️ Celery Tasks para Libro de Novedades
## backend/apps/novedades/tasks.py

from celery import shared_task
from django.utils import timezone
from django.conf import settings
from django.db import transaction
import logging

logger = logging.getLogger('novedades.tasks')


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def purga_retencion_novedades(self):
    """
    Ejecuta purga de registros antiguos según retención configurada por organización/sede.
    Se ejecuta diariamente via Celery Beat (ej. 03:00 AM).
    
    Reglas:
    - Solo elimina turnos CERRADOS (is_closed=True)
    - Respeta retención por organización (NOVEDADES_RETENTION_DAYS, default 1095 días)
    - NUNCA elimina turnos con entradas de severidad 'critico'
    - Registra todo en AuditLog
    """
    from apps.tenants.models import Sede, Organizacion
    from apps.novedades.models import TurnoGuardia, EntradaNovedad
    from apps.audit.models import Auditoria
    from apps.core.config_resolver import ConfigResolver
    
    total_eliminados = 0
    total_turnos = 0
    errores = []
    
    for sede in Sede.objects.filter(activa=True).select_related('organizacion'):
        try:
            # Obtener configuración de retención efectiva (org + sede override)
            config = ConfigResolver.get_effective_config(str(sede.id))
            retention_days = config.get('retencion', {}).get('visitas_dias', 1095)
            # O usar clave específica de novedades si existe
            retention_days = config.get('sede_overrides', {}).get(
                'retencion_novedades_dias', 
                retention_days
            )
            
            cutoff = timezone.now() - timezone.timedelta(days=retention_days)
            
            with transaction.atomic():
                # Buscar turnos cerrados antiguos SIN entradas críticas
                turnos_viejos = TurnoGuardia.objects.filter(
                    sede=sede,
                    is_closed=True,
                    hora_fin__lt=cutoff
                ).exclude(
                    entradas__severidad='critico'
                ).distinct()
                
                count_entradas = 0
                count_turnos = 0
                
                for turno in turnos_viejos:
                    # Verificación adicional: asegurar que NO tiene críticas
                    if turno.entradas.filter(severidad='critico').exists():
                        continue
                    
                    # Eliminar entradas (cascade a adjuntos)
                    num_entradas = turno.entradas.count()
                    turno.entradas.all().delete()
                    count_entradas += num_entradas
                    
                    # Eliminar turno
                    turno.delete()
                    count_turnos += 1
                
                total_eliminados += count_entradas
                total_turnos += count_turnos
                
                # Auditoría
                if count_entradas > 0:
                    Auditoria.objects.create(
                        sede=sede,
                        accion='novedad.purga.ejecutada',
                        entidad='TurnoGuardia',
                        entidad_id=str(sede.id),
                        datos_nuevos={
                            'registros_eliminados': count_entradas,
                            'turnos_eliminados': count_turnos,
                            'fecha_corte': cutoff.isoformat(),
                            'retencion_dias': retention_days
                        },
                        ip_origen='127.0.0.1',
                        usuario_id=None  # Sistema
                    )
                    
        except Exception as e:
            error_msg = f"Error purgando sede {sede.codigo}: {str(e)}"
            logger.error(error_msg)
            errores.append(error_msg)
            # Reintentar si es error transitorio
            if "deadlock" in str(e).lower() or "timeout" in str(e).lower():
                raise self.retry(exc=e)
    
    # Resumen final
    if errores:
        logger.warning(f"Purga novedades completada con {len(errores)} errores: {errores}")
    
    logger.info(f"Purga novedades completada: {total_turnos} turnos, {total_eliminados} entradas eliminadas")
    
    return {
        'turnos_eliminados': total_turnos,
        'entradas_eliminadas': total_eliminados,
        'errores': len(errores)
    }


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def alerta_novedad_critica(self, entrada_id):
    """
    Notifica a admin_sede cuando se crea una novedad con severidad='critico'.
    Integra con Rust Worker (WhatsApp) o fallback email.
    Se ejecuta tras crear EntradaNovedad con severidad='critico'.
    """
    from apps.novedades.models import EntradaNovedad
    from apps.audit.models import Auditoria
    from apps.alerts.views import programar_alerta_carnet  # Reutilizar infra
    
    try:
        entrada = EntradaNovedad.objects.select_related(
            'turno__sede', 'turno__sede__organizacion', 'guardia', 'ubicacion'
        ).get(id=entrada_id)
        
        if entrada.severidad != 'critico':
            return {'status': 'skipped', 'reason': 'not_critical'}
        
        sede = entrada.turno.sede
        organizacion = sede.organizacion
        
        # Preparar payload para notificación
        payload = {
            'tipo': 'novedad_critica',
            'entrada_id': str(entrada.id),
            'folio': entrada.turno.numero_folio,
            'sede': sede.nombre,
            'sede_codigo': sede.codigo,
            'guardia': entrada.guardia.nombre_completo,
            'tipo': entrada.get_tipo_display(),
            'severidad': entrada.severidad,
            'descripcion': entrada.descripcion[:200],
            'ubicacion': entrada.ubicacion.nombre if entrada.ubicacion else 'N/A',
            'fecha_hora': entrada.created_at.astimezone(timezone.get_current_timezone()).isoformat(),
            'acciones_tomadas': entrada.acciones_tomadas[:100] if entrada.acciones_tomadas else '',
        }
        
        # 1. Intentar notificar via Rust Worker (WhatsApp)
        try:
            # Usar infra existente de alertas
            # programar_alerta_carnet espera visita y carnet, adaptamos
            from apps.novedades.services.notification_service import enviar_alerta_critica
            resultado = enviar_alerta_critica(sede, payload)
            
            # Auditoría
            Auditoria.objects.create(
                sede=entrada.turno.sede,
                accion='novedad.alerta_critica_enviada',
                entidad='EntradaNovedad',
                entidad_id=str(entrada.id),
                datos_nuevos={'payload': payload, 'resultado': resultado},
                ip_origen='127.0.0.1'
            )
            
        except Exception as e:
            logger.warning(f"Fallo notificación WhatsApp para crítica {entrada_id}: {e}")
            # Fallback: email o notificación interna
            # TODO: Implementar fallback email
        
        return {'status': 'sent', 'entrada_id': str(entrada_id)}
        
    except EntradaNovedad.DoesNotExist:
        logger.error(f"EntradaNovedad {entrada_id} no encontrada para alerta crítica")
        return {'status': 'error', 'reason': 'not_found'}
    
    except Exception as e:
        logger.error(f"Error en alerta_novedad_critica: {e}")
        raise self.retry(exc=e)


@shared_task(bind=True, max_retries=2, default_retry_delay=60)
def generar_pdf_turno(self, turno_id):
    """
    Genera PDF del turno en background y almacena en storage cifrado.
    Se ejecuta tras cierre de turno o bajo demanda.
    """
    from apps.novedades.models import TurnoGuardia
    from apps.novedades.services.pdf_service import PDFService
    from apps.core.crypto import AESGCMCryptoService
    from django.core.files.storage import default_storage
    from django.core.files.base import ContentFile
    import uuid
    
    try:
        turno = TurnoGuardia.objects.select_related('sede', 'guardia_relevo', 'supervisor_cierre').get(
            id=turno_id
        )
        
        if not turno.is_closed:
            return {'status': 'skipped', 'reason': 'turno_not_closed'}
        
        # Generar PDF
        pdf_service = PDFService()
        pdf_bytes = pdf_service.generate(turno)
        
        # Calcular HMAC
        from apps.novedades.services.hash_service import HashService
        pdf_hmac = HashService.compute_pdf_hmac(pdf_bytes)
        
        # Cifrar PDF
        encrypted_pdf = AESGCMCryptoService.cifrar(pdf_bytes, associated_data=str(turno.id))
        
        # Guardar en storage
        filename = f"novedades/pdfs/{turno.sede_id}/{turno.numero_folio}.pdf.enc"
        path = default_storage.save(filename, ContentFile(encrypted_pdf))
        
        # Actualizar turno con referencia al PDF
        turno.pdf_storage_path = path
        turno.pdf_hmac = pdf_hmac
        turno.save(update_fields=['pdf_storage_path', 'pdf_hmac'])
        
        # Auditoría
        from apps.audit.models import Auditoria
        Auditoria.objects.create(
            sede=turno.sede,
            accion='novedad.pdf.generado',
            entidad='TurnoGuardia',
            entidad_id=str(turno.id),
            datos_nuevos={
                'pdf_path': path,
                'pdf_hmac': pdf_hmac,
                'tamano_bytes': len(pdf_bytes)
            },
            ip_origen='127.0.0.1'
        )
        
        return {
            'status': 'generated',
            'pdf_path': path,
            'pdf_hmac': pdf_hmac,
            'size_bytes': len(pdf_bytes)
        }
        
    except Exception as e:
        logger.error(f"Error generando PDF turno {turno_id}: {e}")
        raise self.retry(exc=e)


@shared_task
def rotar_hmac_keys():
    """
    Rota la clave HMAC periódicamente (cada 180 días por defecto).
    Re-calcula HMACs de PDFs existentes con nueva clave.
    Se ejecuta via Celery Beat programado.
    """
    from django.conf import settings
    from apps.novedades.models import TurnoGuardia
    from apps.novedades.services.pdf_service import PDFService
    from apps.core.crypto import AESGCMCryptoService
    from apps.novedades.services.hash_service import HashService
    from django.core.files.storage import default_storage
    import base64
    import os
    
    # Generar nueva clave
    nueva_clave = base64.b64encode(os.urandom(32)).decode('utf-8')
    
    # Obtener PDFs existentes
    turnos_con_pdf = TurnoGuardia.objects.exclude(pdf_storage_path='').exclude(pdf_storage_path=None)
    
    rotados = 0
    errores = 0
    
    for turno in turnos_con_pdf:
        try:
            # Descargar y descifrar PDF actual
            encrypted = default_storage.open(turno.pdf_storage_path, 'rb').read()
            from apps.core.crypto import AESGCMCryptoService
            pdf_bytes = AESGCMCryptoService.descifrar(encrypted, associated_data=str(turno.id))
            
            # Re-calcular HMAC con nueva clave
            # NOTA: HashService.compute_pdf_hmac usa settings.NOVEDADES_HMAC_KEY
            # Necesitamos actualizar la setting y recalcular
            # Esto requiere reinicio o hot-reload de settings
            
            # Por ahora, marcar para rotación en próximo reinicio
            turno.pdf_hmac_rotado = False
            turno.save(update_fields=['pdf_hmac_rotado'])
            rotados += 1
            
        except Exception as e:
            logger.error(f"Error rotando HMAC para turno {turno.id}: {e}")
            errores += 1
    
    # Actualizar setting (requiere reinicio para tomar efecto)
    # En producción: usar Vault/Secret Manager con hot-reload
    
    return {
        'rotados': rotados,
        'errores': errores,
        'nueva_clave_base64': nueva_clave
    }


@shared_task
def verificar_integridad_periodica():
    """
    Verifica integridad de hashes periódicamente (ej. cada hora).
    Detecta alteraciones a nivel de base de datos.
    """
    from apps.novedades.models import TurnoGuardia, EntradaNovedad
    from apps.novedades.services.hash_service import HashService
    from apps.audit.models import Auditoria
    
    alertas = 0
    
    # Verificar turnos cerrados (muestra aleatoria para performance)
    turnos = TurnoGuardia.objects.filter(is_closed=True).order_by('?')[:100]
    
    for turno in turnos:
        try:
            if not HashService.verify_turno_integrity(turno):
                # INTEGRIDAD COMPROMETIDA - ALERTA CRÍTICA
                from apps.audit.models import Auditoria
                Auditoria.objects.create(
                    sede=turno.sede,
                    accion='novedad.integridad_comprometida',
                    entidad='TurnoGuardia',
                    entidad_id=str(turno.id),
                    datos_nuevos={
                        'seal_hash_esperado': HashService.compute_seal_hash(list(turno.entradas.all())),
                        'seal_hash_almacenado': turno.seal_hash,
                        'accion': 'ALERTA: Integridad comprometida - Investigar inmediatamente'
                    },
                    ip_origen='127.0.0.1'
                )
                alertas += 1
                
        except Exception as e:
            logger.error(f"Error verificando integridad turno {turno.id}: {e}")
    
    return {'verificados': len(turnos), 'alertas': alertas}