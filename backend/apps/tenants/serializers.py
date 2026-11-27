from typing import Any
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from .models import Organizacion, Sede, Departamento, Usuario, UsuarioSede

class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """
    Serializer de Login JWT enriquecido:
    Retorna el par de tokens (access, refresh) junto con la lista de sedes
    autorizadas para el usuario y su rol específico en cada una.
    """
    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        data: dict[str, Any] = super().validate(attrs)
        user = self.user
        if user is None:
            return data

        sedes_data = []
        for us in user.sedes_asignadas.select_related('sede').filter(sede__activa=True):
            sedes_data.append({
                "id": str(us.sede.id),
                "codigo": us.sede.codigo,
                "nombre": us.sede.nombre,
                "rol": us.rol
            })

        data['user'] = {
            "id": str(user.id),
            "username": user.username,
            "email": user.email,
            "nombre_completo": user.nombre_completo,
            "rol_global": user.rol_global,
            "sedes": sedes_data
        }
        return data

class SedeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sede
        fields = ['id', 'codigo', 'nombre', 'direccion', 'ciudad', 'estado', 'timezone', 'activa']

class DepartamentoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Departamento
        fields = ['id', 'codigo', 'nombre', 'activo']
