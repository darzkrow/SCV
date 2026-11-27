"""
Django settings for SCGV (Sistema de Control y Gestión de Visitantes) - Hidroven.
Versión: 2.0
"""

import os
from pathlib import Path
from datetime import timedelta
import dotenv

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Cargar variables de entorno desde .env si existe
dotenv.load_dotenv(BASE_DIR.parent / '.env')

# SEGURIDAD CRÍTICA
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'insecure-default-key-for-dev-only-change-in-prod-!')
DEBUG = os.environ.get('DEBUG', 'False').lower() in ('true', '1', 'yes')

ALLOWED_HOSTS = [host.strip() for host in os.environ.get('ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',') if host.strip()]

# Application definition
INSTALLED_APPS = [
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
    'drf_spectacular',
    
    # Módulos del Dominio SCGV
    'apps.core.apps.CoreConfig',
    'apps.tenants.apps.TenantsConfig',
    'apps.visitors.apps.VisitorsConfig',
    'apps.badges.apps.BadgesConfig',
    'apps.parking.apps.ParkingConfig',
    'apps.alerts.apps.AlertsConfig',
    'apps.audit.apps.AuditConfig',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    # Middleware de Sede Activa y Aislamiento RLS
    'apps.core.middleware.SedeEnforcementMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

# Base de Datos (PostgreSQL 16 con soporte RLS / fallback SQLite para testing local)
DATABASE_URL = os.environ.get('DATABASE_URL')
if DATABASE_URL:
    import urllib.parse
    url = urllib.parse.urlparse(DATABASE_URL)
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': url.path[1:],
            'USER': url.username,
            'PASSWORD': url.password,
            'HOST': url.hostname,
            'PORT': url.port or 5432,
            'OPTIONS': {
                'connect_timeout': 10,
            }
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }

# Modelo de Usuario Personalizado
AUTH_USER_MODEL = 'tenants.Usuario'

# Password Hashers Seguros: Argon2id prioritario
PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.Argon2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher',
    'django.contrib.auth.hashers.BCryptSHA256PasswordHasher',
]

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 10}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# ==============================================================================
# INTERNACIONALIZACIÓN Y FORMATO DE FECHA/HORA (12 HORAS - VENEZUELA)
# ==============================================================================
LANGUAGE_CODE = 'es-ve'
TIME_ZONE = 'America/Caracas'
USE_I18N = True
USE_TZ = True

# Formato estricto de hora en 12 horas con AM / PM
USE_L10N = False
TIME_FORMAT = 'h:i A'                      # Ej: 02:30 PM
DATETIME_FORMAT = 'd/m/Y h:i A'            # Ej: 27/11/2026 02:30 PM
SHORT_DATETIME_FORMAT = 'd/m/Y h:i A'
DATE_FORMAT = 'd/m/Y'                      # Ej: 27/11/2026

TIME_INPUT_FORMATS = [
    '%I:%M %p',
    '%I:%M:%S %p',
    '%H:%M',
    '%H:%M:%S',
]

DATETIME_INPUT_FORMATS = [
    '%d/%m/%Y %I:%M %p',
    '%d/%m/%Y %I:%M:%S %p',
    '%d/%m/%Y %H:%M:%S',
    '%Y-%m-%d %H:%M:%S',
    '%Y-%m-%d %H:%M',
]

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'
FOTOS_STORAGE_PATH = Path(os.environ.get('FOTOS_STORAGE_PATH', MEDIA_ROOT / 'fotos'))
FOTOS_ENCRYPTION_KEY = os.environ.get('FOTOS_ENCRYPTION_KEY', '0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef')

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ==============================================================================
# CONFIGURACIÓN DE DJANGO REST FRAMEWORK Y SIMPLE_JWT
# ==============================================================================
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    'DEFAULT_PAGINATION_CLASS': 'apps.core.pagination.StandardResultsSetPagination',
    'PAGE_SIZE': 20,
    # Formato de respuesta JSON en 12 horas (hh:mm AM/PM)
    'DATETIME_FORMAT': '%d/%m/%Y %I:%M %p',
    'TIME_FORMAT': '%I:%M %p',
    'DATE_FORMAT': '%d/%m/%Y',
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'EXCEPTION_HANDLER': 'apps.core.exceptions.custom_exception_handler',
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=int(os.environ.get('JWT_ACCESS_LIFETIME_MINUTES', 15))),
    'REFRESH_TOKEN_LIFETIME': timedelta(hours=int(os.environ.get('JWT_REFRESH_LIFETIME_HOURS', 8))),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,
    'ALGORITHM': 'HS256',
    'SIGNING_KEY': SECRET_KEY,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
}

# CORS Headers
CORS_ALLOWED_ORIGINS = [
    origin.strip() for origin in os.environ.get('CORS_ALLOWED_ORIGINS', 'http://localhost:5173,http://127.0.0.1:5173').split(',') if origin.strip()
]
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_HEADERS = [
    'accept',
    'accept-encoding',
    'authorization',
    'content-type',
    'dnt',
    'origin',
    'user-agent',
    'x-csrftoken',
    'x-requested-with',
    'x-sede-id',        # Cabecera crítica para contexto de sede
    'x-request-id',
]

# Documentación OpenAPI / Swagger
SPECTACULAR_SETTINGS = {
    'TITLE': 'SCGV API - Sistema de Control y Gestión de Visitantes',
    'DESCRIPTION': 'API Central Multi-Entidad con Aislamiento RLS y Registro de Acceso Físico',
    'VERSION': '2.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
}
