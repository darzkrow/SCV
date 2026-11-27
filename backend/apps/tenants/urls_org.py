from django.urls import path
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from .models import Sede
from .serializers import SedeSerializer

class SedesListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.rol_global == 'super_admin':
            sedes = Sede.objects.filter(activa=True)
        else:
            sede_ids = request.user.sedes_asignadas.values_list('sede_id', flat=True)
            sedes = Sede.objects.filter(id__in=sede_ids, activa=True)
        serializer = SedeSerializer(sedes, many=True)
        return Response({"data": serializer.data})

urlpatterns = [
    path('sedes/', SedesListView.as_view(), name='org-sedes-list'),
]
