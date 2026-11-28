"""
NotificationService - Notificaciones multi-canal para eventos críticos del Libro de Novedades.
Canales: WhatsApp (via Rust Worker), Email, In-app (notificaciones internas).
"""
import logging
from django.conf import settings
from django.utils import timezone
from django.core.mail import send_mail
from apps.alerts.models import AlertaWhatsApp
from apps.visitors.models import Visita
from apps.tenants.models import Usuario

logger = logging.getLogger('scgv.novedades.notifications')


class NotificationService:
    """
    Servicio centralizado para notificaciones del Libro de Novedades.
    """
    
    # Plantillas de mensajes
    TEMPLATES = {
        'novedad_critica': {
            'whatsapp': {
                'template': 'hsm_novedad_critica',
                'params': ['guardia_nombre', 'sede_nombre', 'tipo_novedad', 'descripcion', 'hora'],
            },
            'email': {
                'subject': '🔴 ALERTA CRÍTICA - Libro de Novedades: {sede_nombre}',
                'body': '''
Novedad CRÍTICA registrada en el Libro Digital de Novedades.

Sede: {sede_nombre}
Turno: {turno_folio}
Guardia: {guardia_nombre}
Hora: {hora}
Tipo: {tipo_novedad}
Severidad: CRÍTICA

Descripción:
{descripcion}

Acciones tomadas:
{acciones_tomadas}

---
Sistema SCGV - Libro de Novedades
Validar en: {validate_url}
                ''',
            },
            'in_app': {
                'title': 'Novedad Crítica: {tipo_novedad}',
                'message': '{guardia_nombre} reportó evento CRÍTICO en {sede_nombre}',
                'priority': 'high',
            }
        },
        'turno_cerrado': {
            'whatsapp': {
                'template': 'hsm_turno_cerrado',
                'params': ['supervisor_nombre', 'sede_nombre', 'turno_folio', 'total_entradas'],
            },
            'email': {
                'subject': '✅ Turno Cerrado - Libro de Novedades: {sede_nombre}',
                'body': '''
Turno de guardia cerrado y firmado oficialmente.

Sede: {sede_nombre}
Folio: {turno_folio}
Turno: {turno_tipo}
Fecha: {fecha}
Guardia: {guardia_nombre}
Supervisor: {supervisor_nombre}
Total entradas: {total_entradas}
Hash de integridad: {seal_hash}

---
Sistema SCGV - Libro de Novedades
Validar en: {validate_url}
                ''',
            },
            'in_app': {
                'title': 'Turno Cerrado: {turno_folio}',
                'message': 'Supervisor {supervisor_nombre} cerró turno con {total_entradas} entradas',
                'priority': 'normal',
            }
        },
        'fe_erratas': {
            'whatsapp': {
                'template': 'hsm_fe_erratas',
                'params': ['guardia_nombre', 'sede_nombre', 'entrada_original', 'turno_folio'],
            },
            'email': {
                'subject': '📝 Fe de Erratas - Libro de Novedades: {sede_nombre}',
                'body': '''
Se ha registrado una Fe de Erratas en el Libro Digital de Novedades.

Sede: {sede_nombre}
Turno: {turno_folio}
Entrada original: #{entrada_original}
Guardia que corrige: {guardia_nombre}
Motivo: {motivo}

Nueva descripción:
{descripcion_nueva}

---
Sistema SCGV - Libro de Novedades
                ''',
            },
            'in_app': {
                'title': 'Fe de Erratas en entrada #{entrada_original}',
                'message': '{guardia_nombre} corrigió entrada en {sede_nombre}',
                'priority': 'normal',
            }
        }
    }
    
    @classmethod
    def _get_destinatarios_criticos(cls, sede_id: str) -> list:
        """
        Obtiene usuarios que deben recibir alertas críticas de una sede.
        Roles: admin_sede, super_admin
        """
        from apps.tenants.models import UsuarioSede
        
        usuarios = Usuario.objects.filter(
            sedes_asignadas__sede_id=sede_id,
            sedes_asignadas__rol__in=['admin_sede', 'super_admin'],
            is_active=True
        ).distinct()
        
        return list(usuarios)
    
    @classmethod
    def _enviar_whatsapp(cls, alerta_data: dict) -> bool:
        """
        Encola alerta WhatsApp en Redis para que el Rust Worker la procese.
        """
        try:
            from apps.core.services import redis_zadd
            import json
            
            payload = json.dumps(alerta_data)
            key = f"alertas:novedades:{alerta_data['sede_id']}"
            score = timezone.now().timestamp()
            
            redis_zadd(key, {payload: score})
            
            logger.info(f"Alerta WhatsApp encolada para sede {alerta_data['sede_id']}: {alerta_data['tipo']}")
            return True
        except Exception as e:
            logger.error(f"Error encolando WhatsApp: {e}")
            return False
    
    @classmethod
    def _enviar_email(cls, destinatarios: list, subject: str, body: str) -> bool:
        """
        Envía email a lista de destinatarios.
        """
        try:
            emails = [u.email for u in destinatarios if u.email]
            if not emails:
                logger.warning("No hay emails válidos para destinatarios")
                return False
            
            send_mail(
                subject=subject,
                message=body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=emails,
                fail_silently=False,
            )
            logger.info(f"Email enviado a {len(emails)} destinatarios: {subject}")
            return True
        except Exception as e:
            logger.error(f"Error enviando email: {e}")
            return False
    
    @classmethod
    def _crear_notificacion_in_app(cls, usuarios: list, titulo: str, mensaje: str, 
                                   prioridad: str = 'normal', datos_extra: dict = None):
        """
        Crea notificaciones in-app (pendiente: modelo de notificaciones).
        Por ahora solo log.
        """
        # TODO: Implementar modelo NotificationInApp
        for usuario in usuarios:
            logger.info(f"In-app notification para {usuario.username}: {titulo} - {mensaje}")
    
    @classmethod
    def notificar_novedad_critica(cls, entrada) -> dict:
        """
        Notifica evento CRÍTICO multi-canal.
        """
        if entrada.severidad != 'critico':
            return {'sent': False, 'reason': 'No es severidad crítica'}
        
        turno = entrada.turno
        sede = turno.sede
        guardia = entrada.guardia
        
        destinatarios = cls._get_destinatarios_criticos(str(sede.id))
        
        if not destinatarios:
            logger.warning(f"No hay destinatarios para alertas críticas en sede {sede.codigo}")
            return {'sent': False, 'reason': 'No destinatarios'}
        
        # Datos para templates
        guardia_nombre = guardia.nombre_completo or guardia.username
        template_data = {
            'guardia_nombre': guardia_nombre,
            'sede_nombre': sede.nombre,
            'sede_codigo': sede.codigo,
            'turno_folio': entrada.turno.numero_folio,
            'turno_tipo': entrada.turno.get_turno_display(),
            'tipo_novedad': entrada.get_tipo_display(),
            'descripcion': entrada.descripcion,
            'acciones_tomadas': entrada.acciones_tomadas or 'Ninguna',
            'hora': entrada.created_at.strftime('%H:%M'),
            'fecha': entrada.created_at.strftime('%d/%m/%Y'),
            'validate_url': f"{getattr(settings, 'NOVEDADES_QR_VALIDATE_BASE_URL', '')}{entrada.turno.numero_folio}/",
        }
        
        results = {'whatsapp': False, 'email': False, 'in_app': False}
        
        # WhatsApp (via Rust Worker)
        whatsapp_data = {
            'tipo': 'novedad_critica',
            'sede_id': str(sede.id),
            'template': 'hsm_novedad_critica',
            'params': {
                'guardia_nombre': template_data['guardia_nombre'],
                'sede_nombre': template_data['sede_nombre'],
                'tipo_novedad': template_data['tipo_novedad'],
                'descripcion': template_data['descripcion'][:100],
                'hora': template_data['hora'],
            },
            'prioridad': 'alta',
        }
        results['whatsapp'] = cls._enviar_whatsapp(whatsapp_data)
        
        # Email
        tpl = cls.TEMPLATES['novedad_critica']['email']
        subject = tpl['subject'].format(**template_data)
        body = tpl['body'].format(**template_data)
        results['email'] = cls._enviar_email(destinatarios, subject, body)
        
        # In-app
        in_app_tpl = cls.TEMPLATES['novedad_critica']['in_app']
        cls._crear_notificacion_in_app(
            destinatarios,
            in_app_tpl['title'].format(**template_data),
            in_app_tpl['message'].format(**template_data),
            in_app_tpl['priority']
        )
        results['in_app'] = True
        
        logger.info(f"Alerta crítica notificada: entrada {entrada.numero_entrada} "
                   f"turno {entrada.turno.numero_folio} -> {results}")
        
        return results
    
    @classmethod
    def notificar_turno_cerrado(cls, turno, supervisor) -> dict:
        """
        Notifica cierre de turno oficial.
        """
        sede = turno.sede
        guardia = turno.guardia_relevo
        
        destinatarios = cls._get_destinatarios_criticos(str(sede.id))
        total_entradas = turno.entradas.count()
        
        guardia_nombre = guardia.nombre_completo or guardia.username
        supervisor_nombre = supervisor.nombre_completo or supervisor.username
        template_data = {
            'sede_nombre': sede.nombre,
            'sede_codigo': sede.codigo,
            'turno_folio': turno.numero_folio,
            'turno_tipo': turno.get_turno_display(),
            'fecha': turno.fecha.strftime('%d/%m/%Y'),
            'guardia_nombre': guardia_nombre,
            'supervisor_nombre': supervisor_nombre,
            'total_entradas': total_entradas,
            'seal_hash': turno.seal_hash[:16] + '...',
            'validate_url': f"{getattr(settings, 'NOVEDADES_QR_VALIDATE_BASE_URL', '')}{turno.numero_folio}/",
        }
        
        results = {'whatsapp': False, 'email': False, 'in_app': False}
        
        # WhatsApp
        whatsapp_data = {
            'tipo': 'turno_cerrado',
            'sede_id': str(sede.id),
            'template': 'hsm_turno_cerrado',
            'params': {
                'supervisor_nombre': template_data['supervisor_nombre'],
                'sede_nombre': template_data['sede_nombre'],
                'turno_folio': template_data['turno_folio'],
                'total_entradas': str(template_data['total_entradas']),
            },
        }
        results['whatsapp'] = cls._enviar_whatsapp(whatsapp_data)
        
        # Email
        tpl = cls.TEMPLATES['turno_cerrado']['email']
        subject = tpl['subject'].format(**template_data)
        body = tpl['body'].format(**template_data)
        results['email'] = cls._enviar_email(destinatarios, subject, body)
        
        # In-app
        in_app_tpl = cls.TEMPLATES['turno_cerrado']['in_app']
        cls._crear_notificacion_in_app(
            destinatarios,
            in_app_tpl['title'].format(**template_data),
            in_app_tpl['message'].format(**template_data),
            in_app_tpl['priority']
        )
        results['in_app'] = True
        
        logger.info(f"Notificación turno cerrado: {turno.numero_folio} -> {results}")
        return results
    
    @classmethod
    def notificar_fe_erratas(cls, fe_erratas, guardia) -> dict:
        """
        Notifica Fe de Erratas registrada.
        """
        entrada_original = fe_erratas.corrige_a
        turno = fe_erratas.turno
        sede = turno.sede
        
        destinatarios = cls._get_destinatarios_criticos(str(sede.id))
        
        guardia_nombre = guardia.nombre_completo or guardia.username
        template_data = {
            'sede_nombre': sede.nombre,
            'turno_folio': turno.numero_folio,
            'entrada_original': entrada_original.numero_entrada,
            'guardia_nombre': guardia_nombre,
            'motivo': fe_erratas.acciones_tomadas or 'No especificado',
            'descripcion_nueva': fe_erratas.descripcion,
        }
        
        results = {'whatsapp': False, 'email': False, 'in_app': False}
        
        # WhatsApp
        whatsapp_data = {
            'tipo': 'fe_erratas',
            'sede_id': str(sede.id),
            'template': 'hsm_fe_erratas',
            'params': {
                'guardia_nombre': template_data['guardia_nombre'],
                'sede_nombre': template_data['sede_nombre'],
                'entrada_original': str(template_data['entrada_original']),
                'turno_folio': template_data['turno_folio'],
            },
        }
        results['whatsapp'] = cls._enviar_whatsapp(whatsapp_data)
        
        # Email
        tpl = cls.TEMPLATES['fe_erratas']['email']
        subject = tpl['subject'].format(**template_data)
        body = tpl['body'].format(**template_data)
        results['email'] = cls._enviar_email(destinatarios, subject, body)
        
        # In-app
        in_app_tpl = cls.TEMPLATES['fe_erratas']['in_app']
        cls._crear_notificacion_in_app(
            destinatarios,
            in_app_tpl['title'].format(**template_data),
            in_app_tpl['message'].format(**template_data),
            in_app_tpl['priority']
        )
        results['in_app'] = True
        
        return results