"""URL configuration for the SCGV backend.

The project uses Django‑REST‑Framework with a DefaultRouter to expose API endpoints.
"""
from django.contrib import admin
from django.urls import path, include
from rest_framework.routers import DefaultRouter

# Import viewsets
from apps.parking.views import ZonaEstacionamientoViewSet, PuestoEstacionamientoViewSet, ReservaPuestoViewSet
from apps.audit.views import AuditoriaViewSet, IncidenteViewSet

router = DefaultRouter()
# Parking API
router.register(r'parking/zonas', ZonaEstacionamientoViewSet, basename='zona')
router.register(r'parking/puestos', PuestoEstacionamientoViewSet, basename='puesto')
router.register(r'parking/reservas', ReservaPuestoViewSet, basename='reserva')
# Audit API
router.register(r'audit/logs', AuditoriaViewSet, basename='auditoria')
router.register(r'audit/incidentes', IncidenteViewSet, basename='incidente')

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include(router.urls)),
]
