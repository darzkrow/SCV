from rest_framework import serializers
from .models import Visitante, Visita

class VisitanteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Visitante
        fields = [
            'id', 'tipo_documento', 'dni', 'nombre_completo',
            'telefono_e164', 'consentimiento_datos', 'creado_en'
        ]

class VisitaSerializer(serializers.ModelSerializer):
    visitante = VisitanteSerializer(read_only=True)
    departamento_nombre = serializers.CharField(source='departamento.nombre', read_only=True)
    carnet_numero = serializers.CharField(source='carnet.numero', read_only=True)

    class Meta:
        model = Visita
        fields = [
            'id', 'codigo_visita', 'visitante', 'departamento', 'departamento_nombre',
            'anfitrion_nombre', 'fecha_cita', 'hora_cita_estimada', 'hora_entrada',
            'hora_salida', 'estado', 'tipo_ingreso', 'numero_acompanantes',
            'carnet', 'carnet_numero', 'observaciones_recepcion', 'creado_en'
        ]
