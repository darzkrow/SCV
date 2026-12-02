"""
Serializers para el módulo de Alertas WhatsApp.
"""
from rest_framework import serializers
from .models import AlertaWhatsApp


class AlertaWhatsAppSerializer(serializers.ModelSerializer):
    """Serializer para AlertaWhatsApp."""
    visita_codigo = serializers.CharField(source='visita.codigo_visita', read_only=True)
    visitante_nombre = serializers.CharField(source='visita.visitante.nombre_completo', read_only=True)
    visitante_telefono = serializers.CharField(source='visita.visitante.telefono_e164', read_only=True)
    carnet_numero = serializers.CharField(source='carnet.numero', read_only=True)
    sede_codigo = serializers.CharField(source='sede.codigo', read_only=True)
    tiempo_restante_minutos = serializers.SerializerMethodField()
    
    class Meta:
        model = AlertaWhatsApp
        fields = [
            'id', 'visita', 'visita_codigo', 'visitante_nombre', 'visitante_telefono',
            'carnet', 'carnet_numero', 'telefono_destino', 'plantilla_nombre',
            'payload_json', 'estado', 'intentos', 'max_intentos', 'meta_message_id',
            'ultimo_error', 'programada_para', 'enviada_en', 'resuelta_en',
            'sede', 'sede_codigo', 'tiempo_restante_minutos',
            'creado_en', 'actualizado_en',
        ]
        read_only_fields = fields
    
    def get_tiempo_restante_minutos(self, obj):
        if obj.programada_para and obj.estado in ['PROGRAMADA', 'ENVIADA', 'FALLIDA']:
            delta = obj.programada_para - timezone.now()
            return max(0, int(delta.total_seconds() // 60))
        return 0


# Importar timezone al final
from django.utils import timezone