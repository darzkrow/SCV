"""
Servicio Web Push (VAPID) con deduplicación en Redis.
Usa VAPID_PUBLIC_KEY / VAPID_PRIVATE_KEY o deriva un par ECDSA P-256 en desarrollo.
"""
import base64
import hashlib
import json
import logging
import os

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from django.conf import settings
from django.core.cache import cache

from apps.notifications.models import PushSuscripcion

logger = logging.getLogger('scgv.webpush')


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode('ascii')


def get_vapid_public_key() -> str:
    env_pub = os.environ.get('VAPID_PUBLIC_KEY', '').strip()
    if env_pub:
        return env_pub
    # Derivar clave P-256 determinística de desarrollo desde SECRET_KEY
    digest = hashlib.sha256(f"vapid:{settings.SECRET_KEY}".encode('utf-8')).digest()
    private_int = int.from_bytes(digest, 'big') % (2**256 - 1) or 1
    priv = ec.derive_private_key(private_int, ec.SECP256R1())
    pub_bytes = priv.public_key().public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )
    return _b64url(pub_bytes)


def is_safe_push_endpoint(endpoint: str) -> bool:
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
        return not _is_blocked_ip(host)
    except ValueError:
        pass

    try:
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        for info in infos:
            if _is_blocked_ip(info[4][0]):
                return False
        return bool(infos)
    except socket.gaierror:
        return False


def _dispatch_to_subscriptions(subs, event_id: str, payload: dict) -> dict:
    dedup_key = f"push:sent:{event_id}"
    if cache.get(dedup_key):
        return {"sent": 0, "deduplicated": True}

    sent = 0
    failed = 0
    for sub in subs:
        if not is_safe_push_endpoint(sub.endpoint):
            logger.warning("Endpoint WebPush bloqueado por política anti-SSRF: %s", sub.id)
            failed += 1
            continue
        try:
            try:
                from pywebpush import webpush  # type: ignore
                vapid_priv = os.environ.get('VAPID_PRIVATE_KEY', '').strip()
                if vapid_priv:
                    webpush(
                        subscription_info={
                            "endpoint": sub.endpoint,
                            "keys": {"p256dh": sub.p256dh, "auth": sub.auth},
                        },
                        data=json.dumps(payload),
                        vapid_private_key=vapid_priv,
                        vapid_claims={
                            "sub": os.environ.get("VAPID_SUBJECT")
                            or os.environ.get("VAPID_CLAIMS_SUB")
                            or "mailto:soporte@scgv.local"
                        },
                    )
                sent += 1
            except ImportError:
                logger.info("WebPush stub dispatch (%s) -> %s", payload.get("type"), sub.endpoint[:40])
                sent += 1
        except Exception as exc:
            logger.warning("Fallo enviando WebPush a %s: %s", sub.id, exc)
            failed += 1

    cache.set(dedup_key, 1, timeout=3600)
    return {"sent": sent, "failed": failed, "deduplicated": False}


def send_webpush_to_sede(sede_id: str, event_id: str, payload: dict, only_garita: bool = False) -> dict:
    qs = PushSuscripcion.objects.filter(sede_id=sede_id, activa=True)
    if only_garita:
        qs = qs.filter(es_garita=True)
    return _dispatch_to_subscriptions(list(qs), event_id, payload)


def send_webpush_to_unidad(sede_unidad_id: str, event_id: str, payload: dict) -> dict:
    qs = PushSuscripcion.objects.filter(sede_unidad_id=sede_unidad_id, activa=True)
    return _dispatch_to_subscriptions(list(qs), event_id, payload)


def notificar_llegada_en_sede(visita) -> None:
    """
    Crea (de forma idempotente) la notificación in-app de llegada en sede
    y dispara Web Push automático hacia la unidad/sede destino.
    """
    from apps.notifications.models import NotificacionVisita

    try:
        visitante_nombre = visita.visitante.nombre_completo if visita.visitante else 'Visitante'
        destino = (
            (visita.sede_unidad.nombre_local if visita.sede_unidad else '')
            or (visita.departamento.nombre if visita.departamento else '')
            or 'Sede'
        )
        anfitrion = (visita.anfitrion_nombre or '').strip() or 'Área destino'
        motivo = visita.get_motivo_categoria_display() if hasattr(visita, 'get_motivo_categoria_display') else visita.motivo_categoria
        titulo = f"Visitante en Recepción: {visitante_nombre}"
        mensaje = f"Para: {anfitrion} ({destino}) · Motivo: {motivo} · Código: {visita.codigo_visita}"

        notif, created = NotificacionVisita.objects.get_or_create(
            sede_id=visita.sede_id,
            visita_id=visita.id,
            defaults={
                'sede_unidad_id': visita.sede_unidad_id,
                'departamento_id': visita.departamento_id,
                'titulo': titulo[:160],
                'mensaje': mensaje,
            },
        )
        if not created:
            return

        payload = {
            'type': 'VISITA_EN_SEDE',
            'title': notif.titulo,
            'body': notif.mensaje,
            'visita_id': str(visita.id),
            'notificacion_id': str(notif.id),
        }
        if visita.sede_unidad_id:
            send_webpush_to_unidad(str(visita.sede_unidad_id), f"llegada-unidad:{visita.id}", payload)
        send_webpush_to_sede(str(visita.sede_id), f"llegada-sede:{visita.id}", payload, only_garita=False)
    except Exception as exc:
        logger.warning("No se pudo despachar notificación de llegada para visita %s: %s", visita.id, exc)
