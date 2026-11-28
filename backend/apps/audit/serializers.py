"""
Serializers para el módulo de Auditoría.
"""
from rest_framework import serializers
from .models import Auditoria, Incidente
from apps.visitors.models import Visita
from apps.tenants.models import Usuario


class AuditoriaSerializer(serializers.ModelSerializer):
    """Serializer completo para registros de auditoría."""
    sede_codigo = serializers.CharField(source='sede.codigo', read_only=True)
    sede_nombre = serializers.CharField(source='sede.nombre', read_only=True)
    usuario_username = serializers.CharField(source='usuario.username', read_only=True)
    
    class Meta:
        model = Auditoria
        fields = [
            'id', 'sede', 'sede_codigo', 'sede_nombre',
            'usuario', 'usuario_username', 'username', 'rol',
            'accion', 'entidad', 'entidad_id',
            'ip_origen', 'user_agent',
            'datos_anteriores', 'datos_nuevos',
            'timestamp', 'correlation_id', 'request_id',
            'metadata', 'integrity_hash',
        ]
        read_only_fields = fields


class AuditoriaListSerializer(serializers.ModelSerializer):
    """Serializer optimizado para listados (menos campos)."""
    sede_codigo = serializers.CharField(source='sede.codigo', read_only=True)
    usuario_username = serializers.CharField(source='usuario.username', read_only=True)
    
    class Meta:
        model = Auditoria
        fields = [
            'id', 'sede_codigo', 'usuario_username', 'username', 'rol',
            'accion', 'entidad', 'entidad_id',
            'ip_origen', 'timestamp', 'correlation_id', 'request_id',
        ]


class IncidenteSerializer(serializers.ModelSerializer):
    """Serializer para Incidentes de Seguridad."""
    visita_codigo = serializers.CharField(source='visita.codigo_visita', read_only=True)
    visita_visitante = serializers.CharField(source='visita.visitante.nombre_completo', read_only=True)
    reportado_por_nombre = serializers.CharField(source='reportado_por.nombre_completo', read_only=True)
    sede_codigo = serializers.CharField(source='sede.codigo', read_only=True)
    
    class Meta:
        model = Incidente
        fields = [
            'id', 'sede', 'sede_codigo',
            'visita', 'visita_codigo', 'visita_visitante',
            'descripcion', 'severidad',
            'reportado_por', 'reportado_por_nombre',
            'creado_en', 'actualizado_en',
        ]
        read_only_fields = ['id', 'creado_en', 'actualizado_en']


class IncidenteCreateSerializer(serializers.ModelSerializer):
    """Serializer para crear incidentes (rol seguridad)."""
    class Meta:
        model = Incidente
        fields = ['visita', 'descripcion', 'severidad']
    
    def validate(self, attrs):
        request = self.context.get('request')
        if request and hasattr(request, 'sede_id'):
            visita = attrs['visita']
            if str(visita.sede_id) != str(request.sede_id):
                raise serializers.ValidationError({'visita': 'La visita no pertenece a esta sede.'})
            attrs['sede'] = visita.sede
            attrs['reportado_por'] = request.user if request.user.is_authenticated else None
        return attrs


class AuditoriaExportSerializer(serializers.Serializer):
    """Serializer para parámetros de exportación CSV."""
    fecha_inicio = serializers.DateTimeField(required=False)
    fecha_fin = serializers.DateTimeField(required=False)
    accion = serializers.CharField(required=False)
    entidad = serializers.CharField(required=False)
    usuario = serializers.CharField(required=False)
    sede_id = serializers.UUIDField(required=False)