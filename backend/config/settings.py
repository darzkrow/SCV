"""
Django settings for SCGV (Sistema de Control y Gestión de Visitantes) - Hidroven.
Versión: 2.0
"""

import os
from pathlib import Path
from datetime import timedelta
from typing import Any, cast
import dotenv

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Cargar variables de entorno desde .env si existe (raíz del proyecto o backend/)
dotenv.load_dotenv(BASE_DIR.parent / '.env')
dotenv.load_dotenv(BASE_DIR / '.env')

# SEGURIDAD CRÍTICA
# DEBUG mode – define first to avoid reference errors
DEBUG = os.environ.get('DEBUG', 'False').lower() in ('true', '1', 'yes')

# Secret key handling – uses DEBUG safely
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY')
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = 'insecure-default-key-for-dev-only-change-in-prod-!'
    else:
        raise RuntimeError("DJANGO_SECRET_KEY es obligatorio en producción. Genera con: python -c \"import secrets; print(secrets.token_urlsafe(50))\"")
elif len(SECRET_KEY) < 50 and not DEBUG:
    raise RuntimeError("DJANGO_SECRET_KEY debe tener al menos 50 caracteres en producción.")

ALLOWED_HOSTS = [host.strip() for host in os.environ.get('ALLOWED_HOSTS', '').split(',') if host.strip()]
if not ALLOWED_HOSTS and not DEBUG:
    raise RuntimeError("ALLOWED_HOSTS es obligatorio en producción. Configura los dominios permitidos.")
elif not ALLOWED_HOSTS:
    ALLOWED_HOSTS = ['localhost', '127.0.0.1']

# Permitir host interno Docker para healthcheck (/api/health/) y scrape Prometheus (/metrics)
for _internal_host in ('backend', 'localhost', '127.0.0.1'):
    if _internal_host not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(_internal_host)

# Security Headers (Django-level, complementa nginx)
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'
X_FRAME_OPTIONS = 'DENY'

# HSTS (nginx ya lo maneja, pero mantener para defensa en profundidad)
if not DEBUG:
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_SSL_REDIRECT = True
    SECURE_REDIRECT_EXEMPT = [r'^metrics/?$', r'^api/health/?$']
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    CSRF_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Strict'
    CSRF_COOKIE_SAMESITE = 'Strict'

# Content Security Policy (Django-level para API responses)
CSP_DEFAULT_SRC = ("'self'",)
CSP_SCRIPT_SRC = ("'self'",)
CSP_STYLE_SRC = ("'self'",)
CSP_IMG_SRC = ("'self'", "data:", "blob:")
CSP_CONNECT_SRC = ("'self'",)
CSP_FONT_SRC = ("'self'",)
CSP_FRAME_ANCESTORS = ("'none'",)
CSP_BASE_URI = ("'self'",)
CSP_FORM_ACTION = ("'self'",)
CSP_OBJECT_SRC = ("'none'",)
CSP_INCLUDE_NONCE_IN = ('script-src',)

# Application definition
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
    'apps.notifications.apps.NotificationsConfig',
]

MIDDLEWARE = [
    # Prometheus middleware MUST be first
    'django_prometheus.middleware.PrometheusBeforeMiddleware',
    
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'middleware.audit_middleware.AuditMiddleware',
    # Request ID middleware for correlation
    'apps.core.middleware.RequestIdMiddleware',
    # Middleware de Sede Activa y Aislamiento RLS
    'apps.core.middleware.SedeEnforcementMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    # Security Headers Middleware (CSP, Permissions-Policy, etc.)
    'apps.core.middleware.SecurityHeadersMiddleware',
    
    # Prometheus middleware MUST be last
    'django_prometheus.middleware.PrometheusAfterMiddleware',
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
            'CONN_MAX_AGE': int(os.environ.get('DB_CONN_MAX_AGE', '0' if DEBUG else '30')),
            'CONN_HEALTH_CHECKS': True,
            'OPTIONS': {
                'connect_timeout': 10,
                'options': '-c statement_timeout=30000 -c idle_in_transaction_session_timeout=60000',  # 30s statement, 60s idle
            },
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }

# Connection pooling adicional via PgBouncer (si se usa)
# DATABASE_POOL_SIZE = int(os.environ.get('DATABASE_POOL_SIZE', 20))
# DATABASE_MAX_OVERFLOW = int(os.environ.get('DATABASE_MAX_OVERFLOW', 10))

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

# FOTOS_STORAGE_PATH: directorio para fotos CIFRADAS (fuera de MEDIA_ROOT en producción para seguridad)
# Detectar rutas estilo Linux (/app/...) en Windows y usar fallback seguro
_fotos_storage_env = os.environ.get('FOTOS_STORAGE_PATH', '').strip()
if _fotos_storage_env:
    # Detectar ruta absoluta estilo Unix (empieza con /) en Windows
    if os.name == 'nt' and _fotos_storage_env.startswith('/'):
        # Ruta Linux en Windows - usar fallback
        FOTOS_STORAGE_PATH = MEDIA_ROOT / 'fotos'
    elif not os.path.isabs(_fotos_storage_env):
        # Ruta relativa - resolver respecto a BASE_DIR
        FOTOS_STORAGE_PATH = (BASE_DIR / _fotos_storage_env).resolve()
    else:
        # Ruta absoluta nativa del OS
        _test_path = Path(_fotos_storage_env)
        try:
            _test_path.mkdir(parents=True, exist_ok=True)
            FOTOS_STORAGE_PATH = _test_path
        except (OSError, ValueError):
            FOTOS_STORAGE_PATH = MEDIA_ROOT / 'fotos'
else:
    FOTOS_STORAGE_PATH = MEDIA_ROOT / 'fotos'

FOTOS_ENCRYPTION_KEY = os.environ.get('FOTOS_ENCRYPTION_KEY')
if not FOTOS_ENCRYPTION_KEY:
    if DEBUG:
        FOTOS_ENCRYPTION_KEY = '0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef'
    else:
        raise RuntimeError("FOTOS_ENCRYPTION_KEY es obligatorio en producción. Genera con: python -c \"import secrets; print(secrets.token_hex(32))\"")
elif len(FOTOS_ENCRYPTION_KEY) != 64 and not DEBUG:
    raise RuntimeError("FOTOS_ENCRYPTION_KEY debe ser 64 caracteres hex (32 bytes AES-256).")

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ==============================================================================
# CONFIGURACIÓN DE DJANGO REST FRAMEWORK Y SIMPLE_JWT (Ed25519 Asimétrico)
# ==============================================================================
REST_FRAMEWORK: dict[str, Any] = {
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

# Claves Ed25519 para JWT Asimétrico
# Generar con: python -c "from cryptography.hazmat.primitives.asymmetric import ed25519; k=ed25519.Ed25519PrivateKey.generate(); print('PRIVATE:', k.private_bytes_raw().hex()); print('PUBLIC:', k.public_key().public_bytes_raw().hex())"
JWT_PRIVATE_KEY_HEX = os.environ.get('JWT_PRIVATE_KEY_HEX', '')
JWT_PUBLIC_KEY_HEX = os.environ.get('JWT_PUBLIC_KEY_HEX', '')

def _load_ed25519_keys():
    """Carga las claves Ed25519 desde variables de entorno (hex)."""
    from cryptography.hazmat.primitives.asymmetric import ed25519
    from cryptography.hazmat.primitives import serialization
    
    if not JWT_PRIVATE_KEY_HEX or not JWT_PUBLIC_KEY_HEX:
        # Generar par de claves efímero solo para desarrollo
        if DEBUG:
            import hashlib
            seed = hashlib.sha256(SECRET_KEY.encode('utf-8')).digest()
            private_key = ed25519.Ed25519PrivateKey.from_private_bytes(seed)
            public_key = private_key.public_key()
            return private_key, public_key
        raise RuntimeError(
            "JWT_PRIVATE_KEY_HEX y JWT_PUBLIC_KEY_HEX son obligatorios en producción. "
            "Genera claves con: python -c \"from cryptography.hazmat.primitives.asymmetric import ed25519; "
            "k=ed25519.Ed25519PrivateKey.generate(); print('PRIVATE:', k.private_bytes_raw().hex()); "
            "print('PUBLIC:', k.public_key().public_bytes_raw().hex())\""
        )
    
    # Validar longitud (Ed25519 = 32 bytes = 64 hex chars)
    if len(JWT_PRIVATE_KEY_HEX) != 64 or len(JWT_PUBLIC_KEY_HEX) != 64:
        raise RuntimeError("JWT_PRIVATE_KEY_HEX y JWT_PUBLIC_KEY_HEX deben ser 64 caracteres hex (32 bytes Ed25519).")
    
    try:
        private_key = ed25519.Ed25519PrivateKey.from_private_bytes(bytes.fromhex(JWT_PRIVATE_KEY_HEX))
        public_key = ed25519.Ed25519PublicKey.from_public_bytes(bytes.fromhex(JWT_PUBLIC_KEY_HEX))
    except ValueError as e:
        raise RuntimeError(f"Claves Ed25519 inválidas: {e}")
    
    return private_key, public_key

_signing_key, _verifying_key = _load_ed25519_keys()

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=int(os.environ.get('JWT_ACCESS_LIFETIME_MINUTES', 15))),
    'REFRESH_TOKEN_LIFETIME': timedelta(hours=int(os.environ.get('JWT_REFRESH_LIFETIME_HOURS', 8))),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,
    'ALGORITHM': 'EdDSA',
    'SIGNING_KEY': _signing_key,
    'VERIFYING_KEY': _verifying_key,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
}

# CORS Headers
cors_origins = os.environ.get('CORS_ALLOWED_ORIGINS', '')
if cors_origins:
    CORS_ALLOWED_ORIGINS = [origin.strip() for origin in cors_origins.split(',') if origin.strip()]
    if DEBUG:
        for dev_origin in ('https://localhost', 'http://localhost', 'http://localhost:5173', 'http://127.0.0.1:5173'):
            if dev_origin not in CORS_ALLOWED_ORIGINS:
                CORS_ALLOWED_ORIGINS.append(dev_origin)
else:
    if DEBUG:
        CORS_ALLOWED_ORIGINS = [
            'http://localhost:5173', 
            'http://127.0.0.1:5173',
            'https://localhost',      # Nginx proxy HTTPS
            'http://localhost',       # Nginx proxy HTTP
        ]
    else:
        raise RuntimeError("CORS_ALLOWED_ORIGINS es obligatorio en producción.")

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
    'x-correlation-id', # Para tracing distribuido
]

# Disable template rendering in tests to avoid context copy issues
if os.environ.get('DJANGO_DISABLE_TEMPLATE_RENDERING') == '1':
    TEMPLATES[0]['BACKEND'] = 'django.template.backends.django.DjangoTemplates'
    # Override template loaders (cached loader wrapping filesystem and app directories)
    # The static type checker expects `list[str]` but Django accepts a tuple form.
    # Adding a type‑ignore comment silences the false positive.
    cast(dict[str, Any], TEMPLATES[0]['OPTIONS'])['loaders'] = [
        ('django.template.loaders.cached.Loader', [
            'django.template.loaders.filesystem.Loader',
            'django.template.loaders.app_directories.Loader',
        ]),
    ]

# Documentación OpenAPI / Swagger
SPECTACULAR_SETTINGS = {
    'TITLE': 'SCGV API - Sistema de Control y Gestión de Visitantes',
    'DESCRIPTION': 'API Central Multi-Entidad con Aislamiento RLS y Registro de Acceso Físico',
    'VERSION': '2.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
}

# ==============================================================================
# OBSERVABILITY: Logging, Metrics, Health Checks
# ==============================================================================

# Redis URL for caching, alerts, and health checks
REDIS_URL = os.environ.get('REDIS_URL', 'redis://localhost:6379/0')

# API Cedula.com.ve (verificación de cédula) + caché local SQLite
CEDULA_API_URL = os.environ.get('CEDULA_API_URL', 'https://api.cedula.com.ve/api/v1')
CEDULA_API_APP_ID = os.environ.get('CEDULA_API_APP_ID', '')
CEDULA_API_TOKEN = os.environ.get('CEDULA_API_TOKEN', '')
CEDULA_API_HOURLY_LIMIT = int(os.environ.get('CEDULA_API_HOURLY_LIMIT', '70'))
CEDULA_API_TIMEOUT = int(os.environ.get('CEDULA_API_TIMEOUT', '8'))
CEDULA_CACHE_DB_PATH = os.environ.get(
    'CEDULA_CACHE_DB_PATH', str(BASE_DIR / 'data' / 'cedulas_cache.sqlite3')
)
os.makedirs(os.path.dirname(CEDULA_CACHE_DB_PATH), exist_ok=True)

# Claves criptográficas persistentes para Libro de Novedades (HMAC PDF y QR Ed25519)
NOVEDADES_HMAC_KEY = os.environ.get('NOVEDADES_HMAC_KEY', '')
NOVEDADES_QR_PRIVATE_KEY = os.environ.get('NOVEDADES_QR_PRIVATE_KEY', '')
NOVEDADES_QR_PUBLIC_KEY = os.environ.get('NOVEDADES_QR_PUBLIC_KEY', '')

# Cache configuration with Redis backend for distributed throttling
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': REDIS_URL,
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'CONNECTION_POOL_KWARGS': {
                'max_connections': 50,
                'retry_on_timeout': True,
            },
            'SOCKET_CONNECT_TIMEOUT': 5,
            'SOCKET_TIMEOUT': 5,
            'COMPRESSOR': 'django_redis.compressors.zlib.ZlibCompressor',
            'IGNORE_EXCEPTIONS': True,  # Fail-open for cache
        },
        'KEY_PREFIX': 'scgv',
        'TIMEOUT': 300,  # 5 min default
    },
    'throttle': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': REDIS_URL,
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'CONNECTION_POOL_KWARGS': {
                'max_connections': 20,
                'retry_on_timeout': True,
            },
            'SOCKET_CONNECT_TIMEOUT': 2,
            'SOCKET_TIMEOUT': 2,
            'IGNORE_EXCEPTIONS': True,
        },
        'KEY_PREFIX': 'scgv:throttle',
        'TIMEOUT': 60,
    },
}

# Session engine using Redis
SESSION_ENGINE = 'django.contrib.sessions.backends.cache'
SESSION_CACHE_ALIAS = 'default'

# DRF Throttling Configuration
REST_FRAMEWORK.update({
    'DEFAULT_THROTTLE_CLASSES': [
        'apps.core.throttles.AuthenticatedAPIThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'auth_api': '1000/minute',
        'anon_api': '60/minute',
        'login': '5/minute',
        'pre_registro': '20/minute',
        'checkin': '30/minute',
        'file_upload': '10/minute',
    },
})

# Prometheus: Disable metrics export during migrations
PROMETHEUS_EXPORT_MIGRATIONS = False

# Structured JSON Logging Configuration
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    
    'formatters': {
        'json': {
            '()': 'apps.core.logging.JSONFormatter',
        },
        'console': {
            '()': 'apps.core.logging.ConsoleFormatter',
        },
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
        'simple': {
            'format': '{levelname} {message}',
            'style': '{',
        },
    },
    
    'filters': {
        'request_id': {
            '()': 'apps.core.logging.RequestIdFilter',
        },
        'require_debug_true': {
            '()': 'django.utils.log.RequireDebugTrue',
        },
        'require_debug_false': {
            '()': 'django.utils.log.RequireDebugFalse',
        },
    },
    
    'handlers': {
        'console': {
            'level': 'DEBUG',
            'class': 'logging.StreamHandler',
            'formatter': 'console',
            'filters': ['request_id'],
            'stream': 'ext://sys.stdout',
        },
        'console_json': {
            'level': 'INFO',
            'class': 'logging.StreamHandler',
            'formatter': 'json',
            'filters': ['request_id'],
            'stream': 'ext://sys.stdout',
        },
    },
    
    'loggers': {
        # Django core loggers
        'django': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
        'django.request': {
            'handlers': ['console'],
            'level': 'WARNING',
            'propagate': False,
        },
        'django.db.backends': {
            'handlers': ['console'],
            'level': 'WARNING',
            'propagate': False,
        },
        
        # SCGV structured loggers
        'scgv': {
            'handlers': ['console'],
            'level': 'DEBUG' if DEBUG else 'INFO',
            'propagate': False,
        },
        'scgv.security': {
            'handlers': ['console'],
            'level': 'WARNING',
            'propagate': False,
        },
        'scgv.audit': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
        'scgv.performance': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
        'scgv.access': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
        'scgv.health': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
        'scgv.visitors': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
        'scgv.badges': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
        'scgv.alerts': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
        'apps.tenants': {
            'handlers': ['console'],
            'level': 'DEBUG',
            'propagate': False,
        },
        
        # Third-party loggers
        'rest_framework': {
            'handlers': ['console'],
            'level': 'WARNING',
            'propagate': False,
        },
        'django_prometheus': {
            'handlers': ['console'],
            'level': 'WARNING',
            'propagate': False,
        },
    },
    
    'root': {
        'handlers': ['console'],
        'level': 'INFO',
    },
}

# In production, force JSON logging for all handlers
if not DEBUG:
    for handler in LOGGING['handlers'].values():
        if handler.get('formatter') == 'console':
            handler['formatter'] = 'json'
    for logger_config in LOGGING['loggers'].values():
        for handler_name in logger_config.get('handlers', []):
            if handler_name in LOGGING['handlers']:
                LOGGING['handlers'][handler_name]['formatter'] = 'json'
    if 'handlers' in LOGGING['root']:
        for handler_name in LOGGING['root']['handlers']:
            if handler_name in LOGGING['handlers']:
                LOGGING['handlers'][handler_name]['formatter'] = 'json'

# ==============================================================================
# CELERY CONFIGURATION
# ==============================================================================

# Celery Broker & Result Backend
CELERY_BROKER_URL = os.environ.get('REDIS_URL', 'redis://localhost:6379/0')
CELERY_RESULT_BACKEND = 'django-db'
CELERY_RESULT_EXTENDED = True
CELERY_RESULT_EXPIRES = 3600  # 1 hora

# Serialization
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_ACCEPT_CONTENT = ['json']

# Timezone
CELERY_TIMEZONE = 'America/Caracas'
CELERY_ENABLE_UTC = True

# Task Execution
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_REJECT_ON_WORKER_LOST = True
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 300  # 5 minutos límite duro
CELERY_TASK_SOFT_TIME_LIMIT = 240  # 4 minutos límite suave

# Worker
CELERY_WORKER_PREFETCH_MULTIPLIER = 4
CELERY_WORKER_MAX_TASKS_PER_CHILD = 1000
CELERY_WORKER_DISABLE_RATE_LIMITS = False
CELERY_WORKER_SEND_TASK_EVENTS = True
CELERY_TASK_SEND_SENT_EVENT = True

# Beat Scheduler (django-celery-beat)
CELERY_BEAT_SCHEDULER = 'django_celery_beat.schedulers:DatabaseScheduler'

# Monitoring
CELERY_TASK_IGNORE_RESULT = False
CELERY_TASK_STORE_ERRORS_EVEN_IF_IGNORED = True

# Broker Connection
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_BROKER_CONNECTION_MAX_RETRIES = 10