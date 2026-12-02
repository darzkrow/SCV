from django.urls import path
from .views import (
    PreRegistroView,
    CheckInView,
    CheckOutView,
    FotoVisitanteView,
    VisitasActivasListView,
    VisitaListView,
    VisitaVisitanteListView,
    VisitanteListView,
    BuscarVisitaView,
    EmpresaListCreateView,
    AutoridadVIPListCreateView,
    AutoridadVIPDetailView,
    AutoridadVIPIngresoDirectoView,
    AutoridadVIPSalidaDirectaView,
    VehiculoCatalogoView,
)
from .views_garita import (
    SeedNacionalLookupView,
    GaritaBundleView,
    OutboxSyncView,
    SalidaGrupalView,
    KpisResumenView,
    AlertaEstadiaView,
    ReportesMetricasView,
)

urlpatterns = [
    # Catálogo normalizado de empresas procedentes
    path('empresas/', EmpresaListCreateView.as_view(), name='visitas-empresas'),

    # Catálogo estructurado de vehículos (Tipo -> Marca -> Modelo)
    path('vehiculos/catalogo/', VehiculoCatalogoView.as_view(), name='vehiculos-catalogo'),

    # Pre-registro de visitas
    path('visitas/pre-registro/', PreRegistroView.as_view(), name='visitas-pre-registro'),
    
    # Lista paginada de visitas
    path('visitas/', VisitaListView.as_view(), name='visitas-list'),
    
    # Check-in / Check-out
    path('visitas/<uuid:id>/check-in/', CheckInView.as_view(), name='visitas-check-in'),
    path('visitas/<uuid:id>/check-out/', CheckOutView.as_view(), name='visitas-check-out'),
    
    # Foto de visitante (RBAC + descifrado)
    path('visitantes/<uuid:id>/foto/', FotoVisitanteView.as_view(), name='visitante-foto'),
    
    # Directorio de visitantes (lista paginada)
    path('visitantes/', VisitanteListView.as_view(), name='visitante-list'),
    
    # Historial de visitas de un visitante
    path('visitantes/<uuid:visitante_id>/visitas/', VisitaVisitanteListView.as_view(), name='visitante-visitas'),
    
    # Vistas existentes
    path('visitas/activas/', VisitasActivasListView.as_view(), name='visitas-activas'),
    path('visitas/buscar/', BuscarVisitaView.as_view(), name='visitas-buscar'),

    # Acceso Directo Autoridades / VIP (Ministro, Presidente, etc.)
    path('vip/', AutoridadVIPListCreateView.as_view(), name='vip-list-create'),
    path('vip/<uuid:id>/', AutoridadVIPDetailView.as_view(), name='vip-detail'),
    path('vip/<uuid:id>/ingreso-directo/', AutoridadVIPIngresoDirectoView.as_view(), name='vip-ingreso-directo'),
    path('vip/<uuid:id>/salida-directa/', AutoridadVIPSalidaDirectaView.as_view(), name='vip-salida-directa'),

    # Garita Offline-First (10s Entrada / 3-5s Salida), Seed Nacional, Outbox Sync y KPIs
    path('seed-nacional/<str:cedula>/', SeedNacionalLookupView.as_view(), name='seed-nacional-lookup'),
    path('garita/bundle/', GaritaBundleView.as_view(), name='garita-bundle'),
    path('sync/outbox/', OutboxSyncView.as_view(), name='garita-outbox-sync'),
    path('visitas/salida-grupal/', SalidaGrupalView.as_view(), name='visitas-salida-grupal'),
    path('kpis/resumen/', KpisResumenView.as_view(), name='kpis-resumen'),
    path('alerta-estadia/', AlertaEstadiaView.as_view(), name='alerta-estadia'),
    path('reportes/metricas/', ReportesMetricasView.as_view(), name='reportes-metricas'),
]