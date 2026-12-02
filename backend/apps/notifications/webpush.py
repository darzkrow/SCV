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


def _dispatch_to_subscriptions(subs, event_id: str, payload: dict) -> dict:
    dedup_key = f"push:sent:{event_id}"
    if cache.get(dedup_key):
        return {"sent": 0, "deduplicated": True}

    sent = 0
    failed = 0
    for sub in subs:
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
                        vapid_claims={"sub": os.environ.get("VAPID_CLAIMS_SUB", "mailto:soporte@scgv.local")},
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
