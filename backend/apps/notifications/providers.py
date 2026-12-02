"""
Fábrica de proveedores SMS plug-able.
Cada proveedor implementa send(to, body) → dict con status/message_id.
"""
import os
import logging
from abc import ABC, abstractmethod

logger = logging.getLogger('scgv.notifications')


class SMSProvider(ABC):
    """Contrato base para cualquier proveedor SMS."""

    @abstractmethod
    def send(self, to: str, body: str) -> dict:
        """Envía un SMS.  Retorna {'success': bool, 'message_id': str|None, 'error': str|None}."""


# ---------------------------------------------------------------------------
# TWILIO
# ---------------------------------------------------------------------------
class TwilioProvider(SMSProvider):
    def __init__(self):
        try:
            from twilio.rest import Client  # type: ignore
        except ImportError:
            raise ImportError("Instala el SDK de Twilio: pip install twilio")
        self.client = Client(
            os.environ['TWILIO_ACCOUNT_SID'],
            os.environ['TWILIO_AUTH_TOKEN'],
        )
        self.from_number = os.environ['TWILIO_FROM_NUMBER']

    def send(self, to: str, body: str) -> dict:
        try:
            msg = self.client.messages.create(body=body, from_=self.from_number, to=to)
            logger.info("SMS enviado vía Twilio sid=%s", msg.sid)
            return {'success': True, 'message_id': msg.sid, 'error': None}
        except Exception as exc:
            logger.error("Error Twilio: %s", exc)
            return {'success': False, 'message_id': None, 'error': str(exc)}


# ---------------------------------------------------------------------------
# VONAGE (Nexmo)
# ---------------------------------------------------------------------------
class VonageProvider(SMSProvider):
    def __init__(self):
        try:
            import vonage  # type: ignore
        except ImportError:
            raise ImportError("Instala el SDK de Vonage: pip install vonage")
        self.client = vonage.Vonage(
            auth=vonage.Auth(
                api_key=os.environ['VONAGE_API_KEY'],
                api_secret=os.environ['VONAGE_API_SECRET'],
            )
        )
        self.from_number = os.environ.get('VONAGE_FROM_NUMBER', 'SCGV')

    def send(self, to: str, body: str) -> dict:
        try:
            resp = self.client.sms.send_message({
                'from': self.from_number,
                'to': to.lstrip('+'),
                'text': body,
            })
            if resp['messages'][0]['status'] == '0':
                mid = resp['messages'][0].get('message-id')
                logger.info("SMS enviado vía Vonage mid=%s", mid)
                return {'success': True, 'message_id': mid, 'error': None}
            err = resp['messages'][0].get('error-text', 'unknown')
            logger.error("Error Vonage: %s", err)
            return {'success': False, 'message_id': None, 'error': err}
        except Exception as exc:
            logger.error("Error Vonage: %s", exc)
            return {'success': False, 'message_id': None, 'error': str(exc)}


# ---------------------------------------------------------------------------
# MESSAGEBIRD (Bird)
# ---------------------------------------------------------------------------
class MessageBirdProvider(SMSProvider):
    def __init__(self):
        try:
            import messagebird  # type: ignore
        except ImportError:
            raise ImportError("Instala el SDK de MessageBird: pip install messagebird")
        self.client = messagebird.Client(os.environ['MESSAGEBIRD_ACCESS_KEY'])
        self.originator = os.environ.get('MESSAGEBIRD_FROM', 'SCGV')

    def send(self, to: str, body: str) -> dict:
        try:
            msg = self.client.message_create(
                self.originator, [to.lstrip('+')], body
            )
            logger.info("SMS enviado vía MessageBird id=%s", msg.id)
            return {'success': True, 'message_id': str(msg.id), 'error': None}
        except Exception as exc:
            logger.error("Error MessageBird: %s", exc)
            return {'success': False, 'message_id': None, 'error': str(exc)}


# ---------------------------------------------------------------------------
# STUB (Para desarrollo / pruebas – no envía nada)
# ---------------------------------------------------------------------------
class StubProvider(SMSProvider):
    """Proveedor de desarrollo que solo loguea."""

    def send(self, to: str, body: str) -> dict:
        logger.info("[STUB-SMS] to=%s body=%s", to, body[:80])
        return {'success': True, 'message_id': 'stub-' + to, 'error': None}


# ---------------------------------------------------------------------------
# FACTORY
# ---------------------------------------------------------------------------
_PROVIDERS: dict[str, type[SMSProvider]] = {
    'TWILIO': TwilioProvider,
    'VONAGE': VonageProvider,
    'MESSAGEBIRD': MessageBirdProvider,
    'STUB': StubProvider,
}


def get_sms_provider() -> SMSProvider:
    """Retorna la instancia del proveedor configurado."""
    provider_name = os.environ.get('SMS_PROVIDER', 'STUB').upper()
    cls = _PROVIDERS.get(provider_name)
    if cls is None:
        raise ValueError(
            f"SMS_PROVIDER='{provider_name}' no soportado. "
            f"Opciones: {', '.join(_PROVIDERS.keys())}"
        )
    return cls()
