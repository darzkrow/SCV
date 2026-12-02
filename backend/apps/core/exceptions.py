import logging
from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status

logger = logging.getLogger('scgv.exceptions')

def custom_exception_handler(exc, context):
    """
    Manejador global de excepciones para estandarizar respuestas de error en la API:
    {
        "error": {
            "code": "ERROR_CODE",
            "message": "Mensaje legible en español",
            "details": []
        }
    }
    """
    response = exception_handler(exc, context)

    if response is not None:
        custom_data = {
            "error": {
                "code": exc.__class__.__name__.upper(),
                "message": "Ocurrió un error en la solicitud.",
                "details": []
            }
        }

        if isinstance(response.data, dict):
            if 'detail' in response.data:
                custom_data["error"]["message"] = str(response.data['detail'])
            else:
                custom_data["error"]["details"] = [
                    {"field": k, "issue": v if isinstance(v, list) else [str(v)]}
                    for k, v in response.data.items()
                ]
                custom_data["error"]["message"] = "Error de validación en los campos enviados."
        elif isinstance(response.data, list):
            custom_data["error"]["details"] = response.data

        response.data = custom_data
        return response

    logger.exception("Unhandled API exception: %s", exc)
    return Response(
        {
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "Error interno del servidor.",
                "details": [],
            }
        },
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
