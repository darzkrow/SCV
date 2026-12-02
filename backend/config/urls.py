from django.contrib import admin
from django.urls import path, include, re_path
from django.http import JsonResponse
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from config.health import comprehensive_health_check, simple_health_check
from apps.novedades.views import ValidarQRPublicoView

urlpatterns = [
    # Prometheus metrics endpoint (exempt from auth)
    re_path(r'^', include('django_prometheus.urls')),
    
    # Health checks
    # Simple health check for load balancers (just DB ping)
    path('api/health/', simple_health_check, name='health-check-simple'),
    # Comprehensive health check with all dependencies
    path('api/health/full/', comprehensive_health_check, name='health-check-full'),
    
    # Django Admin
    path('admin/', admin.site.urls),
    
    # OpenAPI Documentation
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    
    # Módulos de la API
    path('api/', include('apps.tenants.urls')),
    path('api/sedes/<uuid:sede_id>/', include('apps.visitors.urls')),
    path('api/sedes/<uuid:sede_id>/carnets/', include('apps.badges.urls')),
    path('api/sedes/<uuid:sede_id>/estacionamiento/', include('apps.parking.urls')),
    path('api/sedes/<uuid:sede_id>/auditoria/', include('apps.audit.urls')),
    path('api/sedes/<uuid:sede_id>/novedades/', include('apps.novedades.urls')),
    path('api/novedades/validate/<str:folio>/', ValidarQRPublicoView.as_view(), name='novedades-qr-validate-public-global'),
    path('api/sedes/<uuid:sede_id>/notificaciones/', include('apps.notifications.urls')),
    path('api/branding/', include('apps.branding.urls')),
]

handler400 = 'config.error_views.custom_400'
handler403 = 'config.error_views.custom_403'
handler404 = 'config.error_views.custom_404'
handler500 = 'config.error_views.custom_500'