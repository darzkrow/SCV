from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    BrandingPublicView,
    TemaOrganizacionViewSet,
    TemaSedeViewSet,
)

# Router para ViewSets
router = DefaultRouter()
router.register(r'organizacion', TemaOrganizacionViewSet, basename='branding-organizacion')
router.register(r'sede/(?P<sede_id>[^/.]+)', TemaSedeViewSet, basename='branding-sede')

urlpatterns = [
    # API Pública (sin autenticación)
    path('active/', BrandingPublicView.as_view(), name='branding-active'),
    
    # API Admin (con autenticación)
    path('', include(router.urls)),
]