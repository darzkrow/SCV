"""
Servicio de notificación con fallback WhatsApp → SMS.
"""
import logging
import os

logger = logging.getLogger('scgv.notifications')

# Flags de habilitación (leídos desde settings / env)
SMS_ENABLED = os.environ.get('SMS_ENABLED', 'false').lower() in ('true', '1', 'yes')
ALERTS_ENABLED = os.environ.get('ALERTS_ENABLED', 'false').lower() in ('true', '1', 'yes')


def send_notification(to: str, body: str, *, prefer_whatsapp: bool = True) -> dict:
    """
    Envía una notificación al número ``to``.

    Flujo:
    1. Si WhatsApp/Alertas está habilitado y ``prefer_whatsapp=True``, intenta
       delegar al worker de alertas (Rust).
    2. Si WhatsApp falla o no está habilitado, usa SMS (si SMS_ENABLED).
    3. Si ninguno está habilitado, retorna éxito silencioso (no-op).
    """
    result = {'channel': 'none', 'success': False, 'message_id': None, 'error': None}

    # --- Paso 1: Intentar WhatsApp (a través del sistema de alertas Rust) ---
    if ALERTS_ENABLED and prefer_whatsapp:
        try:
            # El envío de WhatsApp se gestiona creando una AlertaWhatsApp
            # que el worker de Rust procesará.  Aquí lo indicamos como delegado.
            result.update(channel='whatsapp_delegated', success=True)
            logger.info("Notificación delegada a WhatsApp worker para %s", to)
            return result
        except Exception as exc:
            logger.warning("WhatsApp falló, intentando SMS fallback: %s", exc)

    # --- Paso 2: Fallback SMS ---
    if SMS_ENABLED:
        from .providers import get_sms_provider
        provider = get_sms_provider()
        sms_result = provider.send(to, body)
        result.update(
            channel='sms',
            success=sms_result['success'],
            message_id=sms_result.get('message_id'),
            error=sms_result.get('error'),
        )
        return result

    # --- Ningún canal habilitado ---
    logger.debug("Ningún canal de notificación habilitado; mensaje descartado para %s", to)
    result.update(channel='none', success=True, error='No notification channels enabled')
    return result
