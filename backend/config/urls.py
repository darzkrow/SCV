"""
Configuración de URLs principales para SCGV
"""
from django.contrib import admin
from django.urls import path, include
from django.http import JsonResponse
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

def health_check(request):
    return JsonResponse({
        "status": "healthy",
        "service": "scgv-backend",
        "version": "2.0.0",
        "timezone": "America/Caracas",
        "locale": "es-ve"
    })

urlpatterns = [
    # Health check para orquestadores y Docker
    path('api/health/', health_check, name='health-check'),
    
    # Django Admin
    path('admin/', admin.site.urls),
    
    # OpenAPI Documentation
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    
    # Módulos de la API
    path('api/auth/', include('apps.tenants.urls_auth')),
    path('api/organizacion/', include('apps.tenants.urls_org')),
    path('api/sedes/<uuid:sede_id>/', include('apps.visitors.urls')),
    path('api/sedes/<uuid:sede_id>/carnets/', include('apps.badges.urls')),
    path('api/sedes/<uuid:sede_id>/estacionamiento/', include('apps.parking.urls')),
    path('api/sedes/<uuid:sede_id>/alertas/', include('apps.alerts.urls')),
    path('api/sedes/<uuid:sede_id>/auditoria/', include('apps.audit.urls')),
]
