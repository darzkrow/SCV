from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    EstacionamientoViewSet,
    EstacionamientosActivosView,
    CroquisSedeView,
    PuestosSedeListView,
)

# Router para ViewSets
router = DefaultRouter()
router.register(r'', EstacionamientoViewSet, basename='parking-estacionamiento')

urlpatterns = [
    # Rutas específicas por sede - DEBEN IR ANTES DEL ROUTER
    path('activos/', EstacionamientosActivosView.as_view(), name='parking-activos'),
    path('croquis/', CroquisSedeView.as_view(), name='parking-croquis'),
    path('puestos/', PuestosSedeListView.as_view(), name='parking-puestos'),
    
    # Rutas del router (estacionamiento CRUD)
    path('', include(router.urls)),
]