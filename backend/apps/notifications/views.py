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
