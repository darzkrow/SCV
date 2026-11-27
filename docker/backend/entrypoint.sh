#!/bin/sh
set -e

# ==============================================================================
# Entrypoint seguro para Backend Django
# Validación de secretos, espera de dependencias y migraciones
# ==============================================================================

echo "==> [SCGV Backend] Iniciando contenedor..."
echo "==> [SCGV Backend] Validando configuración de secretos..."

# Validación de secretos críticos en startup
python << 'PYEOF'
import os
import sys

# Solo validar en producción (DEBUG=False)
debug = os.environ.get('DEBUG', 'False').lower() in ('true', '1', 'yes')

if not debug:
    required_secrets = [
        ('DJANGO_SECRET_KEY', 'Clave secreta de Django'),
        ('DATABASE_URL', 'URL de conexión a PostgreSQL'),
        ('JWT_PRIVATE_KEY_HEX', 'Clave privada JWT Ed25519'),
        ('JWT_PUBLIC_KEY_HEX', 'Clave pública JWT Ed25519'),
        ('CORS_ALLOWED_ORIGINS', 'Orígenes CORS permitidos'),
        ('REDIS_URL', 'URL de conexión a Redis'),
        ('FOTOS_STORAGE_PATH', 'Ruta de almacenamiento de fotos cifradas'),
        ('FOTOS_ENCRYPTION_KEY', 'Clave de cifrado AES-256-GCM para fotos'),
    ]
    
    missing = []
    weak = []
    
    for env_var, description in required_secrets:
        value = os.environ.get(env_var, '').strip()
        if not value:
            missing.append(f"  - {env_var} ({description})")
        elif env_var == 'DJANGO_SECRET_KEY' and len(value) < 50:
            weak.append(f"  - {env_var}: longitud {len(value)} chars (mínimo 50)")
        elif env_var == 'FOTOS_ENCRYPTION_KEY' and len(value) != 64:
            weak.append(f"  - {env_var}: debe ser 64 chars hex (32 bytes), tiene {len(value)}")
        elif env_var in ('JWT_PRIVATE_KEY_HEX', 'JWT_PUBLIC_KEY_HEX') and len(value) != 64:
            weak.append(f"  - {env_var}: debe ser 64 chars hex (32 bytes Ed25519), tiene {len(value)}")
    
    if missing:
        print("❌ [SCGV Backend] ERRORES CRÍTICOS - Secretos faltantes:")
        for m in missing:
            print(m)
        print("\nConsulte .env.example para la lista completa de variables requeridas.")
        sys.exit(1)
    
    if weak:
        print("⚠️  [SCGV Backend] ADVERTENCIAS - Secretos débiles:")
        for w in weak:
            print(w)
        # En producción estricta, descomentar la siguiente línea:
        # sys.exit(1)
    
    print("✅ [SCGV Backend] Validación de secretos exitosa.")
else:
    print("⚠️  [SCGV Backend] Modo DEBUG - Validación de secretos omitida.")

PYEOF

# Espera opcional hasta que Postgres esté listo si se usa url de conexión
echo "==> [SCGV Backend] Verificando conectividad con PostgreSQL..."
python << 'PYEOF'
import sys
import time
import os
import psycopg2

db_url = os.environ.get("DATABASE_URL")
if db_url:
    retries = 30
    while retries > 0:
        try:
            conn = psycopg2.connect(db_url)
            conn.close()
            print("==> [SCGV Backend] Base de datos conectada exitosamente.")
            sys.exit(0)
        except Exception as e:
            retries -= 1
            print(f"==> [SCGV Backend] Esperando a PostgreSQL ({retries} reintentos restantes)...")
            time.sleep(1)
    print("❌ [SCGV Backend] No se pudo conectar a PostgreSQL después de 30 intentos.")
    sys.exit(1)
else:
    print("⚠️  [SCGV Backend] DATABASE_URL no configurada, saltando verificación.")
PYEOF

# Verificar conectividad Redis
echo "==> [SCGV Backend] Verificando conectividad con Redis..."
python << 'PYEOF'
import sys
import time
import os
import redis

redis_url = os.environ.get("REDIS_URL")
if redis_url:
    retries = 15
    while retries > 0:
        try:
            r = redis.from_url(redis_url, socket_connect_timeout=3, socket_timeout=3)
            r.ping()
            print("==> [SCGV Backend] Redis conectado exitosamente.")
            sys.exit(0)
        except Exception as e:
            retries -= 1
            print(f"==> [SCGV Backend] Esperando a Redis ({retries} reintentos restantes)...")
            time.sleep(1)
    print("❌ [SCGV Backend] No se pudo conectar a Redis después de 15 intentos.")
    sys.exit(1)
else:
    print("⚠️  [SCGV Backend] REDIS_URL no configurada, saltando verificación.")
PYEOF

if [ "$1" = "gunicorn" ]; then
    echo "==> [SCGV Backend] Aplicando migraciones de base de datos..."
    python manage.py migrate --noinput

    echo "==> [SCGV Backend] Recolectando archivos estáticos..."
    python manage.py collectstatic --noinput --clear
    
    # Verificar integridad de auditoría al arrancar (opcional, puede ser lento en tablas grandes)
    # python manage.py verify_audit_integrity
fi

echo "==> [SCGV Backend] Ejecutando comando: $@"
exec "$@"
