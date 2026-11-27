from django.urls import path
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import serializers
from .models import Carnet

class CarnetSerializer(serializers.ModelSerializer):
    class Meta:
        model = Carnet
        fields = ['id', 'numero', 'estado', 'activo']

class CarnetsDisponiblesView(APIView):
    def get(self, request, sede_id):
        carnets = Carnet.objects.filter(estado='DISPONIBLE', activo=True).order_by('numero')
        serializer = CarnetSerializer(carnets, many=True)
        return Response({"data": serializer.data})

urlpatterns = [
    path('disponibles/', CarnetsDisponiblesView.as_view(), name='carnets-disponibles'),
]
