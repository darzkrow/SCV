from django.http import JsonResponse
from django.shortcuts import render


def _wants_json(request) -> bool:
    accept = request.headers.get('Accept', '')
    return request.path.startswith('/api/') or 'application/json' in accept


def custom_400(request, exception=None):
    if _wants_json(request):
        return JsonResponse(
            {"error": {"code": "BAD_REQUEST", "message": "Solicitud inválida.", "details": []}},
            status=400,
        )
    return render(request, '400.html', status=400)


def custom_403(request, exception=None):
    if _wants_json(request):
        return JsonResponse(
            {"error": {"code": "FORBIDDEN", "message": "Acceso denegado.", "details": []}},
            status=403,
        )
    return render(request, '403.html', status=403)


def custom_404(request, exception=None):
    if _wants_json(request):
        return JsonResponse(
            {"error": {"code": "NOT_FOUND", "message": "Recurso no encontrado.", "details": []}},
            status=404,
        )
    return render(request, '404.html', status=404)


def custom_500(request):
    if _wants_json(request):
        return JsonResponse(
            {"error": {"code": "INTERNAL_ERROR", "message": "Error interno del servidor.", "details": []}},
            status=500,
        )
    return render(request, '500.html', status=500)
