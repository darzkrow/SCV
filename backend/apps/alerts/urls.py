from django.urls import path
from django.http import JsonResponse
from .views import (
    AlertaVerifyView,
    SedesActivasView,
    SedeConfigView,
    InternalHealthView,
)

urlpatterns = [
    path('', lambda request: JsonResponse({"data": []}), name='alertas-list'),
    path('internal/alertas/<str:alerta_id>/verify/', AlertaVerifyView.as_view(), name='alerta-verify'),
    path('internal/sedes/activas/', SedesActivasView.as_view(), name='sedes-activas'),
    path('internal/sedes/<uuid:sede_id>/config/', SedeConfigView.as_view(), name='sede-config'),
    path('internal/health/', InternalHealthView.as_view(), name='internal-health'),
]