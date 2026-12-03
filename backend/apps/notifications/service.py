"""
Servicio de notificación por canales activos (SMS / no-op).
"""
import logging
import os

logger = logging.getLogger('scgv.notifications')

# Flags de habilitación (leídos desde settings / env)
SMS_ENABLED = os.environ.get('SMS_ENABLED', 'false').lower() in ('true', '1', 'yes')


def send_notification(to: str, body: str) -> dict:
    """
    Envía una notificación al número ``to``.

    Flujo:
    1. Si SMS_ENABLED está activo, envía mediante el proveedor SMS configurado.
    2. Si no hay canal habilitado, retorna éxito silencioso (no-op).
    """
    result = {'channel': 'none', 'success': False, 'message_id': None, 'error': None}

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
