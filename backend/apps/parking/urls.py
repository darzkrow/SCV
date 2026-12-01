from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    EstacionamientoViewSet,
    EstacionamientosActivosView,
)

# Router para ViewSets
router = DefaultRouter()
router.register(r'', EstacionamientoViewSet, basename='parking-estacionamiento')

urlpatterns = [
    # Vehículos activos en estacionamiento (dashboard) - DEBE IR ANTES DEL ROUTER
    path('activos/', EstacionamientosActivosView.as_view(), name='parking-activos'),
    
    # Rutas del router (estacionamiento CRUD)
    path('', include(router.urls)),
]