# 📬 NotificationService - Alertas Críticas para Libro de Novedades
## backend/apps/novedades/services/notification_service.py

import logging
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger('novedades.notifications')


class NotificationService:
    """
    Servicio unificado para notificaciones de eventos críticos del Libro de Novedades.
    Integra con Rust Worker (WhatsApp) y tiene fallback email.
    """
    
    @classmethod
    def enviar_alerta_critica(cls, sede, payload: dict) -> dict:
        """
        Envía alerta por novedad crítica al admin_sede de la sede.
        
        Args:
            sede: Instancia de Sede
            payload: Dict con datos de la novedad crítica
            
        Returns:
            Dict con resultado del envío
        """
        resultados = {
            'whatsapp': False,
            'email': False,
            'in_app': False,
            'errores': []
        }
        
        # Obtener admin_sede de la sede
        admin_sede = cls._get_admin_sede(sede)
        if not admin_sede:
            logger.warning(f"No hay admin_sede para sede {sede.codigo}")
            return {'status': 'no_recipient', 'error': 'No admin_sede found'}
        
        # 1. WhatsApp via Rust Worker (preferido)
        try:
            whatsapp_result = cls._enviar_whatsapp_critica(admin_sede, payload)
            resultados['whatsapp'] = whatsapp_result.get('success', False)
            if not whatsapp_result.get('success'):
                resultados['errores'].append(f"WhatsApp: {whatsapp_result.get('error')}")
        except Exception as e:
            logger.error(f"Error enviando WhatsApp crítica: {e}")
            resultados['errores'].append(f"WhatsApp exception: {str(e)}")
        
        # 2. Email fallback (si WhatsApp falla)
        if not resultados['whatsapp']:
            try:
                email_result = cls._enviar_email_critica(admin_sede, payload)
                resultados['email'] = email_result.get('success', False)
                if not email_result.get('success'):
                    resultados['errores'].append(f"Email: {email_result.get('error')}")
            except Exception as e:
                logger.error(f"Error enviando email crítica: {e}")
                resultados['errores'].append(f"Email exception: {str(e)}")
        
        # 3. Notificación in-app (siempre)
        try:
            in_app_result = cls._crear_notificacion_in_app(admin_sede, payload)
            resultados['in_app'] = in_app_result
        except Exception as e:
            logger.error(f"Error creando notificación in-app: {e}")
            resultados['errores'].append(f"In-app exception: {str(e)}")
        
        return resultados
    
    @classmethod
    def _get_admin_sede(cls, sede):
        """Obtiene primer admin_sede activo de la sede"""
        from apps.tenants.models import UsuarioSede, Usuario
        
        return Usuario.objects.filter(
            sedes_asignadas__sede=sede,
            sedes_asignadas__rol='admin_sede',
            is_active=True
        ).first()
    
    @classmethod
    def _enviar_whatsapp_critica(cls, admin_sede, payload: dict) -> dict:
        """
        Envía WhatsApp via Rust Worker API interna.
        Requiere que el admin_sede tenga teléfono y consentimiento.
        """
        if not admin_sede.telefono_e164 or not admin_sede.consentimiento_datos:
            return {'success': False, 'error': 'Admin sin teléfono o consentimiento'}
        
        # Formatear mensaje para plantilla WhatsApp
        mensaje = cls._formatear_mensaje_critica(payload)
        
        # Llamar a endpoint interno de Rust Worker
        # POST /api/internal/alertas/novedad-critica/
        import requests
        from django.conf import settings
        
        rust_url = getattr(settings, 'RUST_WORKER_INTERNAL_URL', 'http://rust-alertas:8080')
        internal_token = getattr(settings, 'INTERNAL_SERVICE_TOKEN', '')
        
        try:
            response = requests.post(
                f"{rust_url}/api/internal/alertas/novedad-critica/",
                json={
                    'phone_id': payload.get('phone_id', 'default'),
                    'to': admin_sede.telefono_e164,
                    'template_name': 'novedad_critica',
                    'language_code': 'es_VE',
                    'components': [
                        {'type': 'body', 'parameters': [
                            {'type': 'text', 'text': payload.get('folio', 'N/A')},
                            {'type': 'text', 'text': payload.get('sede', 'N/A')},
                            {'type': 'text', 'text': payload.get('tipo', 'N/A')},
                            {'type': 'text', 'text': payload.get('descripcion', 'N/A')[:100]},
                            {'type': 'text', 'text': payload.get('guardia', 'N/A')},
                            {'type': 'text', 'text': payload.get('fecha_hora', 'N/A')},
                        ]}
                    ]
                },
                headers={
                    'Authorization': f'Bearer {internal_token}',
                    'Content-Type': 'application/json'
                },
                timeout=10
            )
            
            if response.status_code == 200:
                return {'success': True, 'message_id': response.json().get('message_id')}
            else:
                return {'success': False, 'error': f'Rust worker {response.status_code}: {response.text}'}
                
        except requests.RequestException as e:
            return {'success': False, 'error': f'Connection error: {str(e)}'}
    
    @classmethod
    def _formatear_mensaje_critica(cls, payload: dict) -> str:
        """Formatea mensaje para plantilla WhatsApp"""
        return (
            f"🚨 *ALERTA CRÍTICA - LIBRO DE NOVEDADES*\n\n"
            f"📋 Folio: {payload.get('folio', 'N/A')}\n"
            f"🏢 Sede: {payload.get('sede', 'N/A')}\n"
            f"👮 Guardia: {payload.get('guardia', 'N/A')}\n"
            f"📍 Ubicación: {payload.get('ubicacion', 'N/A')}\n"
            f"📝 Tipo: {payload.get('tipo', 'N/A')}\n"
            f"⚠️ Descripción: {payload.get('descripcion', 'N/A')[:200]}\n"
            f"🕐 Hora: {payload.get('fecha_hora', 'N/A')}\n\n"
            f"🔍 Revisar inmediatamente en el panel de novedades."
        )
    
    @classmethod
    def _enviar_email_critica(cls, admin_sede, payload: dict) -> dict:
        """Fallback email para alertas críticas"""
        from django.core.mail import send_mail
        from django.template.loader import render_to_string
        
        if not admin_sede.email:
            return {'success': False, 'error': 'Admin sin email'}
        
        subject = f"🚨 ALERTA CRÍTICA - Libro de Novedades - {payload.get('folio')}"
        
        message = render_to_string('novedades/emails/alerta_critica.html', {
            'payload': payload,
            'admin': admin_sede,
        })
        
        try:
            send_mail(
                subject=subject,
                message='',  # HTML only
                html_message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[admin_sede.email],
                fail_silently=False
            )
            return {'success': True}
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    @classmethod
    def _crear_notificacion_in_app(cls, admin_sede, payload: dict) -> bool:
        """Crea notificación en el sistema (para panel de notificaciones)"""
        from apps.audit.models import Auditoria
        
        try:
            Auditoria.objects.create(
                sede=payload.get('sede_obj'),  # Necesario pasar objeto sede
                usuario=admin_sede,
                accion='novedad.notificacion_in_app',
                entidad='NotificacionCritica',
                entidad_id=payload.get('entrada_id'),
                datos_nuevos={
                    'tipo': 'novedad_critica',
                    'folio': payload.get('folio'),
                    'mensaje': cls._formatear_mensaje_critica(payload),
                    'leido': False
                },
                ip_origen='127.0.0.1'
            )
            return True
        except Exception as e:
            logger.error(f"Error creando notificación in-app: {e}")
            return False


# === Función de conveniencia para uso en signals/tasks ===

def enviar_alerta_novedad_critica(entrada_id: str):
    """
    Función de alto nivel para usar en Celery task o signal post_save.
    """
    from apps.novedades.models import EntradaNovedad
    from apps.novedades.services.notification_service import NotificationService
    
    try:
        entrada = EntradaNovedad.objects.select_related(
            'turno__sede', 'turno__sede__organizacion', 'guardia', 'ubicacion'
        ).get(id=entrada_id)
        
        if entrada.severidad != 'critico':
            return {'status': 'skipped', 'reason': 'not_critical'}
        
        sede = entrada.turno.sede
        
        payload = {
            'entrada_id': str(entrada.id),
            'folio': entrada.turno.numero_folio,
            'sede': sede.nombre,
            'sede_codigo': sede.codigo,
            'sede_obj': sede,
            'guardia': entrada.guardia.nombre_completo,
            'tipo': entrada.get_tipo_display(),
            'severidad': entrada.severidad,
            'descripcion': entrada.descripcion,
            'ubicacion': entrada.ubicacion.nombre if entrada.ubicacion else 'N/A',
            'fecha_hora': entrada.created_at.astimezone(timezone.get_current_timezone()).isoformat(),
            'acciones_tomadas': entrada.acciones_tomadas or '',
        }
        
        return NotificationService.enviar_alerta_critica(sede, payload)
        
    except EntradaNovedad.DoesNotExist:
        return {'status': 'error', 'reason': 'entrada_not_found'}
    except Exception as e:
        logger.error(f"Error en enviar_alerta_novedad_critica: {e}")
        return {'status': 'error', 'reason': str(e)}