from django.urls import path
from .views import (
    PreRegistroView,
    CheckInView,
    CheckOutView,
    FotoVisitanteView,
    VisitasActivasListView,
    BuscarVisitaView,
)

urlpatterns = [
    # Pre-registro de visitas
    path('visitas/pre-registro/', PreRegistroView.as_view(), name='visitas-pre-registro'),
    
    # Check-in / Check-out
    path('visitas/<uuid:id>/check-in/', CheckInView.as_view(), name='visitas-check-in'),
    path('visitas/<uuid:id>/check-out/', CheckOutView.as_view(), name='visitas-check-out'),
    
    # Foto de visitante (RBAC + descifrado)
    path('visitantes/<uuid:id>/foto/', FotoVisitanteView.as_view(), name='visitante-foto'),
    
    # Vistas existentes
    path('visitas/activas/', VisitasActivasListView.as_view(), name='visitas-activas'),
    path('visitas/buscar/', BuscarVisitaView.as_view(), name='visitas-buscar'),
]