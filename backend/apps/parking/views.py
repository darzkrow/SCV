from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db import transaction
from .models import ZonaEstacionamiento, PuestoEstacionamiento, ReservaPuesto
from .serializers import ZonaEstacionamientoSerializer, PuestoEstacionamientoSerializer, ReservaPuestoSerializer


class ZonaEstacionamientoViewSet(viewsets.ModelViewSet):
    queryset = ZonaEstacionamiento.objects.all()
    serializer_class = ZonaEstacionamientoSerializer


class PuestoEstacionamientoViewSet(viewsets.ModelViewSet):
    queryset = PuestoEstacionamiento.objects.select_related('zona').all()
    serializer_class = PuestoEstacionamientoSerializer


class ReservaPuestoViewSet(viewsets.ModelViewSet):
    queryset = ReservaPuesto.objects.select_related('puesto', 'visita').all()
    serializer_class = ReservaPuestoSerializer

    @action(detail=True, methods=['post'], url_path='assign')
    def assign(self, request, pk=None):
        """Atomic assignment of a parking spot to a visit.
        Expected payload: {"visita_id": <int>, "hora_inicio": "ISO", "hora_fin": "ISO" (optional)}
        """
        reserva = self.get_object()
        visita_id = request.data.get('visita_id')
        hora_inicio = request.data.get('hora_inicio')
        hora_fin = request.data.get('hora_fin')
        if not visita_id or not hora_inicio:
            return Response({"detail": "visita_id and hora_inicio required"}, status=status.HTTP_400_BAD_REQUEST)
        from django.apps import apps
        Visita = apps.get_model('visitors', 'Visita')
        try:
            visita = Visita.objects.get(pk=visita_id)
        except Visita.DoesNotExist:
            return Response({"detail": "Visita not found"}, status=status.HTTP_404_NOT_FOUND)
        with transaction.atomic():
            # lock the puesto row
            puesto = PuestoEstacionamiento.objects.select_for_update(nowait=True).get(pk=reserva.puesto_id)
            if puesto.estado_actual != 'DISPONIBLE':
                return Response({"detail": "Puesto no está disponible"}, status=status.HTTP_409_CONFLICT)
            # Update states
            puesto.estado_actual = 'OCUPADO'
            puesto.save()
            reserva.visita = visita
            reserva.hora_inicio = hora_inicio
            reserva.hora_fin = hora_fin
            reserva.estado = 'OCUPADO'
            reserva.save()
        return Response(self.get_serializer(reserva).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='release')
    def release(self, request, pk=None):
        """Release a reservation (set to LIBERADO) and free the spot."""
        reserva = self.get_object()
        with transaction.atomic():
            puesto = PuestoEstacionamiento.objects.select_for_update(nowait=True).get(pk=reserva.puesto_id)
            puesto.estado_actual = 'DISPONIBLE'
            puesto.save()
            reserva.estado = 'LIBERADO'
            reserva.hora_fin = request.data.get('hora_fin')
            reserva.save()
        return Response(self.get_serializer(reserva).data, status=status.HTTP_200_OK)
