from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    TurnoGuardiaViewSet,
    EntradaNovedadViewSet,
    CronogramaGuardiaViewSet,
    QRValidateView,
    ValidarQRPublicoView,
)

# Router para ViewSets
router = DefaultRouter()
router.register(r'turnos', TurnoGuardiaViewSet, basename='novedades-turnos')
router.register(r'entradas', EntradaNovedadViewSet, basename='novedades-entradas')
router.register(r'cronograma', CronogramaGuardiaViewSet, basename='novedades-cronograma')

urlpatterns = [
    # Endpoint público para validación QR (sin autenticación)
    path('validate/<str:folio>/', ValidarQRPublicoView.as_view(), name='novedades-qr-validate-public'),
    
    # Endpoint con sede_id para validación QR (autenticado)
    path('<uuid:sede_id>/validate/<str:folio>/', QRValidateView.as_view(), name='novedades-qr-validate'),
    
    # Rutas del router
    path('', include(router.urls)),
]