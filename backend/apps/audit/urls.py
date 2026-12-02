from django.urls import path
from .views import AuditoriaViewSet, IncidenteViewSet

# AuditoriaViewSet endpoints
auditoria_list = AuditoriaViewSet.as_view({'get': 'list'})
auditoria_retrieve = AuditoriaViewSet.as_view({'get': 'retrieve'})
auditoria_export = AuditoriaViewSet.as_view({'get': 'export'})
auditoria_integridad = AuditoriaViewSet.as_view({'get': 'integridad'})

# IncidenteViewSet endpoints
incidente_list = IncidenteViewSet.as_view({'get': 'list', 'post': 'create'})
incidente_detail = IncidenteViewSet.as_view({'get': 'retrieve', 'patch': 'partial_update'})

urlpatterns = [
    # Auditoria endpoints
    path('', auditoria_list, name='auditoria-list'),
    path('export/', auditoria_export, name='auditoria-export'),
    path('integridad/', auditoria_integridad, name='auditoria-integridad'),
    path('<uuid:pk>/', auditoria_retrieve, name='auditoria-detail'),
    
    # Incidente endpoints
    path('incidentes/', incidente_list, name='incidente-list'),
    path('incidentes/<uuid:pk>/', incidente_detail, name='incidente-detail'),
]