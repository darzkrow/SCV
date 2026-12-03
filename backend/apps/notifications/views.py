"""
API views para notificaciones (SMS / WhatsApp).
"""
import os
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, serializers
from rest_framework.permissions import IsAuthenticated
from apps.core.permissions import HasSedePermission


class SendNotificationSerializer(serializers.Serializer):
    to = serializers.CharField(
        help_text="Número destino en formato E.164, ej: +584121234567"
    )
    body = serializers.CharField(
        help_text="Cuerpo del mensaje"
    )
    prefer_whatsapp = serializers.BooleanField(
        default=True,
        help_text="Si es True intenta WhatsApp primero, con fallback a SMS"
    )


class NotificationStatusSerializer(serializers.Serializer):
    sms_enabled = serializers.BooleanField()
    alerts_enabled = serializers.BooleanField()
    sms_provider = serializers.CharField()


class SendNotificationView(APIView):
    """
    POST /api/sedes/{sede_id}/notificaciones/enviar/

    Envía una notificación SMS o WhatsApp al número indicado.
    Requiere autenticación JWT + permiso notificaciones.enviar (recepcion, admin_sede, super_admin).
    """
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'post': ['notificaciones.enviar']}

    def post(self, request, sede_id=None):
        ser = SendNotificationSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        from .service import send_notification
        result = send_notification(
            to=ser.validated_data['to'],
            body=ser.validated_data['body'],
            prefer_whatsapp=ser.validated_data['prefer_whatsapp'],
        )

        http_status = status.HTTP_200_OK if result['success'] else status.HTTP_502_BAD_GATEWAY
        return Response(result, status=http_status)


class NotificationConfigView(APIView):
    """
    GET /api/sedes/{sede_id}/notificaciones/config/

    Retorna la configuración actual de notificaciones (sin secretos).
    Requiere autenticación JWT + permiso notificaciones.ver.
    """
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'get': ['notificaciones.ver']}

    def get(self, request, sede_id=None):
        sms_enabled = os.environ.get('SMS_ENABLED', 'false').lower() in ('true', '1', 'yes')
        alerts_enabled = os.environ.get('ALERTS_ENABLED', 'false').lower() in ('true', '1', 'yes')
        sms_provider = os.environ.get('SMS_PROVIDER', 'STUB') if sms_enabled else 'DISABLED'

        return Response({
            'sms_enabled': sms_enabled,
            'alerts_enabled': alerts_enabled,
            'sms_provider': sms_provider,
        })


class PushVapidKeyView(APIView):
    """GET /api/sedes/{sede_id}/notificaciones/push/vapid-key/ -> Retorna llave pública VAPID."""
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'get': ['visitantes.ver', 'notificaciones.ver']}

    def get(self, request, sede_id=None):
        from .webpush import get_vapid_public_key
        return Response({"data": {"public_key": get_vapid_public_key()}})


def _is_safe_push_endpoint(endpoint: str) -> bool:
    """Valida que el endpoint WebPush sea HTTPS público y no apunte a red interna (anti-SSRF)."""
    import ipaddress
    import socket
    from urllib.parse import urlparse

    try:
        parsed = urlparse(endpoint)
    except Exception:
        return False

    if parsed.scheme.lower() != 'https' or not parsed.hostname:
        return False

    host = parsed.hostname.lower().strip('.')
    blocked_hosts = {
        'localhost', 'backend', 'redis', 'postgres', 'nginx', 'frontend',
        'metadata.google.internal', 'metadata',
    }
    if host in blocked_hosts or host.endswith(('.localhost', '.internal', '.localdomain')):
        return False

    def _is_blocked_ip(ip_str: str) -> bool:
        ip_obj = ipaddress.ip_address(ip_str)
        return (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_reserved
            or ip_obj.is_multicast
            or ip_obj.is_unspecified
        )

    try:
        if _is_blocked_ip(host):
            return False
        return True
    except ValueError:
        pass

    try:
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        for info in infos:
            addr = info[4][0]
            if _is_blocked_ip(addr):
                return False
    except socket.gaierror:
        pass

    return True


class PushSubscribeView(APIView):
    """POST /api/sedes/{sede_id}/notificaciones/push/subscribe/ -> Registra suscripción Push."""
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'post': ['visitantes.ver', 'notificaciones.ver']}

    def post(self, request, sede_id=None):
        from .models import PushSuscripcion
        endpoint = (request.data.get('endpoint') or '').strip()
        keys = request.data.get('keys') or {}
        p256dh = (keys.get('p256dh') or request.data.get('p256dh') or '').strip()
        auth = (keys.get('auth') or request.data.get('auth') or '').strip()
        if not endpoint or not p256dh or not auth:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "endpoint, p256dh y auth son obligatorios."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not _is_safe_push_endpoint(endpoint):
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "endpoint de push inválido o no permitido (debe ser HTTPS público)."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        sub, _ = PushSuscripcion.objects.update_or_create(
            endpoint=endpoint,
            defaults={
                'usuario': request.user,
                'sede_id': sede_id,
                'sede_unidad_id': request.data.get('sede_unidad_id') or None,
                'p256dh': p256dh,
                'auth': auth,
                'es_garita': bool(request.data.get('es_garita', False)),
                'activa': True,
            },
        )
        return Response({"data": {"id": str(sub.id), "activa": sub.activa}}, status=status.HTTP_201_CREATED)


class PushUnsubscribeView(APIView):
    """POST /api/sedes/{sede_id}/notificaciones/push/unsubscribe/ -> Desactiva suscripción Push."""
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'post': ['visitantes.ver', 'notificaciones.ver']}

    def post(self, request, sede_id=None):
        from .models import PushSuscripcion
        endpoint = (request.data.get('endpoint') or '').strip()
        if not endpoint:
            return Response({"error": {"code": "VALIDATION_ERROR", "message": "endpoint requerido."}}, status=400)
        updated = PushSuscripcion.objects.filter(endpoint=endpoint, usuario=request.user).update(activa=False)
        return Response({"data": {"desactivadas": updated}})


class NotificacionVisitaListView(APIView):
    """GET /api/sedes/{sede_id}/notificaciones/llegadas/ -> Lista notificaciones recientes de llegada en sede."""
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'get': ['visitantes.ver', 'notificaciones.ver']}

    def get(self, request, sede_id=None):
        from .models import NotificacionVisita
        qs = (
            NotificacionVisita.objects.filter(sede_id=sede_id)
            .select_related('visita', 'visita__visitante', 'sede_unidad', 'departamento', 'acuse_por')
            .order_by('-creado_en')[:30]
        )
        items = []
        pending_count = 0
        for n in qs:
            if n.estado_acuse == 'PENDIENTE':
                pending_count += 1
            items.append({
                'id': str(n.id),
                'visita_id': str(n.visita_id),
                'codigo_visita': n.visita.codigo_visita if n.visita else '',
                'visitante_nombre': n.visita.visitante.nombre_completo if n.visita and n.visita.visitante else '',
                'anfitrion_nombre': n.visita.anfitrion_nombre if n.visita else '',
                'destino_nombre': (
                    (n.sede_unidad.nombre_local if n.sede_unidad else '')
                    or (n.departamento.nombre if n.departamento else '')
                ),
                'titulo': n.titulo,
                'mensaje': n.mensaje,
                'estado_acuse': n.estado_acuse,
                'nota_acuse': n.nota_acuse,
                'acuse_por_nombre': (n.acuse_por.nombre_completo or n.acuse_por.username) if n.acuse_por else '',
                'acuse_en': n.acuse_en.isoformat() if n.acuse_en else None,
                'leida': n.leida,
                'creado_en': n.creado_en.isoformat(),
            })
        return Response({
            'data': {
                'items': items,
                'pending_count': pending_count,
            }
        })


class NotificacionVisitaAcuseView(APIView):
    """POST /api/sedes/{sede_id}/notificaciones/llegadas/{notif_id}/acuse/ -> Registra acuse hacia Recepción."""
    permission_classes = [IsAuthenticated, HasSedePermission]
    permission_map = {'post': ['visitantes.ver', 'notificaciones.ver', 'notificaciones.enviar']}

    def post(self, request, sede_id=None, notif_id=None):
        from django.utils import timezone
        from .models import NotificacionVisita
        from .webpush import send_webpush_to_sede

        notif = NotificacionVisita.objects.filter(id=notif_id, sede_id=sede_id).select_related('visita', 'visita__visitante').first()
        if not notif:
            return Response({"error": {"code": "NOT_FOUND", "message": "Notificación no encontrada."}}, status=404)

        estado_acuse = (request.data.get('estado_acuse') or 'EN_CAMINO').upper()
        if estado_acuse not in ('EN_CAMINO', 'ESPERA', 'ATENDIDO'):
            return Response({"error": {"code": "VALIDATION_ERROR", "message": "estado_acuse inválido."}}, status=400)

        nota = (request.data.get('nota_acuse') or '').strip()[:255]
        notif.estado_acuse = estado_acuse
        notif.nota_acuse = nota
        notif.acuse_por = request.user
        notif.acuse_en = timezone.now()
        notif.leida = True
        notif.save(update_fields=['estado_acuse', 'nota_acuse', 'acuse_por', 'acuse_en', 'leida', 'actualizado_en'])

        quien = request.user.nombre_completo or request.user.username
        visitante_nom = notif.visita.visitante.nombre_completo if notif.visita and notif.visita.visitante else 'Visitante'
        send_webpush_to_sede(
            str(sede_id),
            f"acuse:{notif.id}:{estado_acuse}",
            {
                'type': 'ACUSE_RECEPCION',
                'title': f"Acuse de {quien}: {notif.get_estado_acuse_display()}",
                'body': f"{visitante_nom}" + (f" — {nota}" if nota else ''),
                'visita_id': str(notif.visita_id),
            },
            only_garita=False,
        )

        return Response({
            'data': {
                'id': str(notif.id),
                'estado_acuse': notif.estado_acuse,
                'nota_acuse': notif.nota_acuse,
                'acuse_por_nombre': quien,
                'acuse_en': notif.acuse_en.isoformat(),
            }
        })
