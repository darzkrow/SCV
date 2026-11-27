from django.urls import path, include
from .views_branding import OrganizacionBrandingView, ConfiguracionEfectivaView

urlpatterns = [
    # Branding público (sin auth)
    path('org/branding/', OrganizacionBrandingView.as_view(), name='org-branding-public'),
    
    # Configuración efectiva por sede (requiere auth)
    path('sedes/<uuid:sede_id>/configuracion-efectiva/', ConfiguracionEfectivaView.as_view(), name='sede-config-efectiva'),
    
    # Incluir URLs existentes de organizacion y auth
    path('organizacion/', include('apps.tenants.urls_org')),
    path('auth/', include('apps.tenants.urls_auth')),
]