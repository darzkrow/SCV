"""
Configuración de Django para tests.
Sobrescribe la configuración de caché para usar memoria local en lugar de Redis.
"""
from .settings import *

# Usar caché en memoria local para tests (más rápido, no requiere Redis)
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'test-cache',
    },
    'throttle': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'test-throttle',
    },
}

# Desactivar compresión en tests para velocidad
COMPRESS_ENABLED = False

# Desactivar migraciones en tests para velocidad
class DisableMigrations:
    def __contains__(self, item):
        return True
    
    def __getitem__(self, item):
        return None

MIGRATION_MODULES = DisableMigrations()

# Desactivar logging en tests para velocidad
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'WARNING',
    },
    'loggers': {
        'django': {'handlers': ['console'], 'level': 'WARNING'},
        'django.db.backends': {'level': 'WARNING'},
    },
}

# Password hashers más rápidos para tests
PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.MD5PasswordHasher',
]

# Desactivar throttling en tests
REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    'DEFAULT_THROTTLE_RATES': {
        'auth_api': '1000/minute',
        'anon_api': '1000/minute',
        'login': '100/minute',
        'pre_registro': '100/minute',
        'checkin': '100/minute',
        'file_upload': '100/minute',
    },
}

# Asegurar que todas las apps estén en INSTALLED_APPS para tests
INSTALLED_APPS = [
    'django_prometheus',
    
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    
    # Librerías de terceros
    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    'corsheaders',
    'django_filters',
    'django_celery_beat',
    'django_celery_results',
    
    # Módulos del Dominio SCGV
    'apps.core.apps.CoreConfig',
    'apps.tenants.apps.TenantsConfig',
    'apps.visitors.apps.VisitorsConfig',
    'apps.badges.apps.BadgesConfig',
    'apps.parking.apps.ParkingConfig',
    'apps.alerts.apps.AlertsConfig',
    'apps.audit.apps.AuditConfig',
    'apps.branding.apps.BrandingConfig',
    'apps.novedades.apps.NovedadesConfig',
    'apps.notifications',
]