from rest_framework import serializers
from .models import Auditoria, Incidente

class AuditoriaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Auditoria
        fields = '__all__'
        read_only_fields = ['id', 'timestamp']

class IncidenteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Incidente
        fields = '__all__'
        read_only_fields = ['id']
