from rest_framework import serializers
from .models import Carnet


class CarnetSerializer(serializers.ModelSerializer):
    """Serializer para CRUD de carnets."""
    class Meta:
        model = Carnet
        fields = ['id', 'numero', 'estado', 'activo', 'creado_en', 'actualizado_en']
        read_only_fields = ['id', 'creado_en', 'actualizado_en']


class CarnetLoteSerializer(serializers.Serializer):
    """Serializer para creación en lote de carnets."""
    inicio = serializers.IntegerField(min_value=1, max_value=999999)
    cantidad = serializers.IntegerField(min_value=1, max_value=500)
    prefijo = serializers.CharField(max_length=10, required=False, default='')