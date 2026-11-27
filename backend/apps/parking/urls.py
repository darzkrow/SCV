from django.urls import path
from rest_framework.views import APIView
from rest_framework.response import Response

class EstacionamientosActivosView(APIView):
    def get(self, request, sede_id):
        return Response({"data": []})

urlpatterns = [
    path('activos/', EstacionamientosActivosView.as_view(), name='estacionamientos-activos'),
]
