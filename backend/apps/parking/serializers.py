from rest_framework import serializers
from .models import ZonaEstacionamiento, PuestoEstacionamiento, ReservaPuesto


class ZonaEstacionamientoSerializer(serializers.ModelSerializer):
    class Meta:
        model = ZonaEstacionamiento
        fields = ['id', 'sede', 'nombre', 'descripcion']
        read_only_fields = ['id']


class PuestoEstacionamientoSerializer(serializers.ModelSerializer):
    class Meta:
        model = PuestoEstacionamiento
        fields = ['id', 'zona', 'numero', 'nivel', 'estado_actual']
        read_only_fields = ['id']


class ReservaPuestoSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReservaPuesto
        fields = ['id', 'visita', 'puesto', 'fecha_reserva', 'hora_inicio', 'hora_fin', 'estado']
        read_only_fields = ['id', 'fecha_reserva']
