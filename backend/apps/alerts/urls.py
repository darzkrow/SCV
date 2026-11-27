from django.urls import path
from rest_framework.views import APIView
from rest_framework.response import Response

class AlertasListView(APIView):
    def get(self, request, sede_id):
        return Response({"data": []})

urlpatterns = [
    path('', AlertasListView.as_view(), name='alertas-list'),
]
