#!/bin/sh
set -e

# ==============================================================================
# Entrypoint seguro para Backend Django
# Espera de dependencias y ejecución de migraciones
# ==============================================================================

echo "==> [SCGV Backend] Iniciando contenedor..."

# Espera opcional hasta que Postgres esté listo si se usa url de conexión
echo "==> [SCGV Backend] Verificando conectividad con PostgreSQL..."
python << END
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
    sys.exit(1)
END

if [ "$1" = "gunicorn" ]; then
    echo "==> [SCGV Backend] Aplicando migraciones de base de datos..."
    python manage.py migrate --noinput

    echo "==> [SCGV Backend] Recolectando archivos estáticos..."
    python manage.py collectstatic --noinput --clear
fi

echo "==> [SCGV Backend] Ejecutando comando: $@"
exec "$@"
