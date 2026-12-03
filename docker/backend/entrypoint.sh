#!/bin/bash
# Entrypoint script for SCGV Backend
# Handles migrations, static files, and superuser creation

set -euo pipefail

echo "=== SCGV Backend Entrypoint ==="

# Wait for database to be ready (using MIGRATE_DATABASE_URL if present)
echo "Waiting for database..."
python -c "
import os, sys, time, psycopg2
dsn = os.environ.get('MIGRATE_DATABASE_URL') or os.environ.get('DATABASE_URL', '')
for i in range(30):
    try:
        conn = psycopg2.connect(dsn)
        conn.close()
        print('Database ready!')
        sys.exit(0)
    except Exception as e:
        print(f'Waiting for database... ({i+1}/30)')
        time.sleep(1)
sys.exit(1)
"

# Run migrations as owner/migration role
echo "Running migrations..."
DATABASE_URL="${MIGRATE_DATABASE_URL:-$DATABASE_URL}" python manage.py migrate --noinput

# Sync scgv_app_user password & RLS table grants after migrations
if [ -n "${MIGRATE_DATABASE_URL:-}" ]; then
    echo "Syncing scgv_app_user grants and password..."
    python -c "
import os, psycopg2
from psycopg2 import sql
from urllib.parse import urlparse
migrate_dsn = os.environ.get('MIGRATE_DATABASE_URL', '')
app_dsn = os.environ.get('DATABASE_URL', '')
parsed_app = urlparse(app_dsn)
app_user = parsed_app.username or os.environ.get('POSTGRES_APP_USER', 'scgv_app_user')
app_pass = parsed_app.password or os.environ.get('POSTGRES_APP_PASSWORD', '')
if migrate_dsn and app_user and app_user != urlparse(migrate_dsn).username:
    conn = psycopg2.connect(migrate_dsn)
    conn.autocommit = True
    ident = sql.Identifier(app_user)
    with conn.cursor() as cur:
        cur.execute('SELECT 1 FROM pg_roles WHERE rolname = %s', (app_user,))
        if not cur.fetchone():
            cur.execute(sql.SQL('CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS').format(ident))
        if app_pass:
            cur.execute(sql.SQL('ALTER ROLE {} WITH PASSWORD %s NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS').format(ident), (app_pass,))
        cur.execute(sql.SQL('GRANT USAGE ON SCHEMA public TO {}').format(ident))
        cur.execute(sql.SQL('GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}').format(ident))
        cur.execute(sql.SQL('GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {}').format(ident))
        cur.execute(sql.SQL('REVOKE UPDATE, DELETE, TRUNCATE ON TABLE auditoria FROM {}').format(ident))

        metrics_user = os.environ.get('POSTGRES_METRICS_USER', 'scgv_metrics_user')
        metrics_pass = os.environ.get('POSTGRES_METRICS_PASSWORD', '')
        if metrics_user and metrics_user != urlparse(migrate_dsn).username:
            m_ident = sql.Identifier(metrics_user)
            cur.execute('SELECT 1 FROM pg_roles WHERE rolname = %s', (metrics_user,))
            if not cur.fetchone():
                cur.execute(sql.SQL('CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS').format(m_ident))
            if metrics_pass:
                cur.execute(sql.SQL('ALTER ROLE {} WITH PASSWORD %s NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS').format(m_ident), (metrics_pass,))
            cur.execute(sql.SQL('GRANT pg_monitor TO {}').format(m_ident))
    conn.close()
    print('RLS app role and metrics role synced!')
"
fi

# Collect static files
echo "Collecting static files..."
python manage.py collectstatic --noinput

# Create superuser if needed (only in development or if explicitly requested)
if [ "${CREATE_SUPERUSER:-false}" = "true" ]; then
    echo "Creating superuser..."
    python manage.py shell -c "
from django.contrib.auth import get_user_model
User = get_user_model()
if not User.objects.filter(username='superadmin').exists():
    User.objects.create_superuser(
        username='superadmin',
        email='superadmin@hidroven.gob.ve',
        password='SuperAdmin123!',
        nombre_completo='Super Administrador',
        rol_global='super_admin',
        is_active=True,
    )
    print('Superuser created')
else:
    print('Superuser already exists')
"
fi

# Start the application
echo "Starting application..."
exec "$@"