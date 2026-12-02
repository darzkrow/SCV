from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    EstacionamientoViewSet,
    EstacionamientosActivosView,
    CroquisSedeView,
    PuestosSedeListView,
    SubEstacionamientosListCreateView,
    SubEstacionamientoDetailView,
)

# Router para ViewSets
router = DefaultRouter()
router.register(r'', EstacionamientoViewSet, basename='parking-estacionamiento')

urlpatterns = [
    # Rutas específicas por sede - DEBEN IR ANTES DEL ROUTER
    path('activos/', EstacionamientosActivosView.as_view(), name='parking-activos'),
    path('croquis/', CroquisSedeView.as_view(), name='parking-croquis'),
    path('subestacionamientos/', SubEstacionamientosListCreateView.as_view(), name='parking-subestacionamientos-list'),
    path('subestacionamientos/<int:pk>/', SubEstacionamientoDetailView.as_view(), name='parking-subestacionamientos-detail'),
    path('puestos/', PuestosSedeListView.as_view(), name='parking-puestos'),
    
    # Rutas del router (estacionamiento CRUD)
    path('', include(router.urls)),
]