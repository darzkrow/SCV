from django.urls import path, include
from .views_branding import OrganizacionBrandingView, ConfiguracionEfectivaView
from .views_users import UsuarioViewSet, UsuarioSedeViewSet, ConfiguracionSedeViewSet, DepartamentoViewSet, RolPermisoViewSet, UserThemeConfigView
from .urls_org import SedeUnidadesListCreateView, SedeUnidadDetailView

# Usuarios
usuario_list = UsuarioViewSet.as_view({'get': 'list', 'post': 'create'})
usuario_detail = UsuarioViewSet.as_view({'get': 'retrieve', 'patch': 'partial_update', 'delete': 'destroy'})
usuario_reset_password = UsuarioViewSet.as_view({'post': 'reset_password'})

# Usuario Sedes (Roles)
usuario_sedes_list = UsuarioSedeViewSet.as_view({'get': 'list', 'post': 'create'})
usuario_sedes_detail = UsuarioSedeViewSet.as_view({'patch': 'partial_update', 'delete': 'destroy'})

# Configuración Sede
config_sede_list = ConfiguracionSedeViewSet.as_view({'get': 'list', 'post': 'create'})
config_sede_detail = ConfiguracionSedeViewSet.as_view({'get': 'retrieve', 'patch': 'partial_update', 'delete': 'destroy'})

# Departamentos
departamento_list = DepartamentoViewSet.as_view({'get': 'list', 'post': 'create'})
departamento_detail = DepartamentoViewSet.as_view({'get': 'retrieve', 'patch': 'partial_update', 'delete': 'destroy'})

# Roles y Permisos parametrizables
rol_permiso_list = RolPermisoViewSet.as_view({'get': 'list', 'post': 'create'})
rol_permiso_detail = RolPermisoViewSet.as_view({'patch': 'partial_update'})

urlpatterns = [
    # Branding público (sin auth)
    path('org/branding/', OrganizacionBrandingView.as_view(), name='org-branding-public'),
    
    # Configuración efectiva por sede (requiere auth)
    path('sedes/<uuid:sede_id>/configuracion-efectiva/', ConfiguracionEfectivaView.as_view(), name='sede-config-efectiva'),
    
    # Usuarios
    path('usuarios/me/tema/', UserThemeConfigView.as_view(), name='usuario-me-tema'),
    path('usuarios/', usuario_list, name='usuario-list'),
    path('usuarios/<uuid:pk>/', usuario_detail, name='usuario-detail'),
    path('usuarios/<uuid:pk>/reset-password/', usuario_reset_password, name='usuario-reset-password'),
    
    # Usuario Sedes (Roles)
    path('usuarios/<uuid:usuario_id>/sedes/', usuario_sedes_list, name='usuario-sedes-list'),
    path('usuarios/<uuid:usuario_id>/sedes/<uuid:pk>/', usuario_sedes_detail, name='usuario-sedes-detail'),
    
    # Configuración Sede
    path('sedes/<uuid:sede_id>/config/', config_sede_list, name='config-sede-list'),
    path('sedes/<uuid:sede_id>/config/<uuid:pk>/', config_sede_detail, name='config-sede-detail'),
    
    # Departamentos
    path('sedes/<uuid:sede_id>/departamentos/', departamento_list, name='departamento-list'),
    path('sedes/<uuid:sede_id>/departamentos/<uuid:pk>/', departamento_detail, name='departamento-detail'),

    # Unidades Funcionales por Sede (Matriz Territorial)
    path('sedes/<uuid:sede_id>/unidades/', SedeUnidadesListCreateView.as_view(), name='sede-unidades-list'),
    path('sedes/<uuid:sede_id>/unidades/<uuid:pk>/', SedeUnidadDetailView.as_view(), name='sede-unidad-detail'),

    # Roles y Permisos parametrizables
    path('roles-permisos/', rol_permiso_list, name='rol-permiso-list'),
    path('roles-permisos/<uuid:pk>/', rol_permiso_detail, name='rol-permiso-detail'),
    
    # Incluir URLs existentes de organizacion y auth
    path('organizacion/', include('apps.tenants.urls_org')),
    path('auth/', include('apps.tenants.urls_auth')),
]