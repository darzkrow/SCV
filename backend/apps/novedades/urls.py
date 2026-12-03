from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    TurnoGuardiaViewSet,
    EntradaNovedadViewSet,
    CronogramaGuardiaViewSet,
    AdjuntoNovedadDownloadView,
    QRValidateView,
    ValidarQRPublicoView,
)

# Router para ViewSets
router = DefaultRouter()
router.register(r'turnos', TurnoGuardiaViewSet, basename='novedades-turnos')
router.register(r'entradas', EntradaNovedadViewSet, basename='novedades-entradas')
router.register(r'cronograma', CronogramaGuardiaViewSet, basename='novedades-cronograma')

urlpatterns = [
    # Validación QR por sede (autenticada o con token Ed25519)
    path('validate/<str:folio>/', QRValidateView.as_view(), name='novedades-qr-validate'),
    path('adjuntos/<uuid:adjunto_id>/', AdjuntoNovedadDownloadView.as_view(), name='novedades-adjunto-download'),

    # Rutas del router
    path('', include(router.urls)),
]