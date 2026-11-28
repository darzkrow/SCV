from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import AuditoriaViewSet, IncidenteViewSet

router = DefaultRouter()
router.register(r'', AuditoriaViewSet, basename='auditoria')
router.register(r'incidentes', IncidenteViewSet, basename='incidentes')

urlpatterns = [
    path('', include(router.urls)),
]