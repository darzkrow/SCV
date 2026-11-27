from django.urls import path
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from .models import Visita
from .serializers import VisitaSerializer

class VisitasActivasListView(APIView):
    """Retorna las visitas actualmente dentro de la sede activa."""
    def get(self, request, sede_id):
        visitas = Visita.objects.filter(estado='EN_INSTALACIONES').select_related('visitante', 'departamento', 'carnet')
        serializer = VisitaSerializer(visitas, many=True)
        return Response({"data": serializer.data})

class BuscarVisitaView(APIView):
    """Busca visita por DNI o código único de visita."""
    def get(self, request, sede_id):
        dni = request.query_params.get('dni')
        codigo = request.query_params.get('codigo')

        qs = Visita.objects.select_related('visitante', 'departamento', 'carnet')
        if codigo:
            visita = qs.filter(codigo_visita=codigo).first()
        elif dni:
            visita = qs.filter(visitante__dni=dni, estado__in=['PRE_REGISTRADO', 'EN_INSTALACIONES']).first()
        else:
            return Response({"error": {"code": "PARAM_REQUIRED", "message": "Debe enviar dni o codigo."}}, status=400)

        if not visita:
            return Response({"error": {"code": "NOT_FOUND", "message": "Visita no encontrada."}}, status=404)

        serializer = VisitaSerializer(visita)
        return Response({"data": serializer.data})

urlpatterns = [
    path('visitas/activas/', VisitasActivasListView.as_view(), name='visitas-activas'),
    path('visitas/buscar/', BuscarVisitaView.as_view(), name='visitas-buscar'),
]
