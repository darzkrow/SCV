from django.urls import path, include
from rest_framework.routers import DefaultRouter
from django.http import JsonResponse
from .views import (
    AlertaVerifyView,
    SedesActivasView,
    SedeConfigView,
    InternalHealthView,
    AlertaWhatsAppViewSet,
)

# Router para ViewSets
router = DefaultRouter()
router.register(r'', AlertaWhatsAppViewSet, basename='alertas')

urlpatterns = [
    # Endpoints internos (Rust Worker) - sin autenticación
    path('internal/alertas/<str:alerta_id>/verify/', AlertaVerifyView.as_view(), name='alerta-verify'),
    path('internal/sedes/activas/', SedesActivasView.as_view(), name='sedes-activas'),
    path('internal/sedes/<uuid:sede_id>/config/', SedeConfigView.as_view(), name='sede-config'),
    path('internal/health/', InternalHealthView.as_view(), name='internal-health'),
    
    # Endpoints públicos (UI) - con autenticación
    path('', include(router.urls)),
]