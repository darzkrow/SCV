from rest_framework import viewsets, filters
from django_filters.rest_framework import DjangoFilterBackend
from .models import Auditoria, Incidente
from .serializers import AuditoriaSerializer, IncidenteSerializer

class AuditoriaViewSet(viewsets.ReadOnlyModelViewSet):
    """Read‑only endpoint for audit logs. Supports filtering by sede, usuario, acción, fecha, etc."""
    queryset = Auditoria.objects.all().order_by('-timestamp')
    serializer_class = AuditoriaSerializer
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['sede', 'usuario', 'accion', 'entidad', 'timestamp']
    ordering_fields = ['timestamp', 'accion', 'sede']

class IncidenteViewSet(viewsets.ModelViewSet):
    """CRUD endpoint for security incidents tied to visitas."""
    queryset = Incidente.objects.all().order_by('-id')
    serializer_class = IncidenteSerializer
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['sede', 'visita', 'severidad', 'reportado_por']
    ordering_fields = ['id', 'severidad', 'reportado_por']
