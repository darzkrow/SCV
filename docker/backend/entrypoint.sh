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
from urllib.parse import urlparse
migrate_dsn = os.environ.get('MIGRATE_DATABASE_URL', '')
app_dsn = os.environ.get('DATABASE_URL', '')
parsed_app = urlparse(app_dsn)
app_user = parsed_app.username or os.environ.get('POSTGRES_APP_USER', 'scgv_app_user')
app_pass = parsed_app.password or os.environ.get('POSTGRES_APP_PASSWORD', '')
if migrate_dsn and app_user and app_user != urlparse(migrate_dsn).username:
    conn = psycopg2.connect(migrate_dsn)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(\"SELECT 1 FROM pg_roles WHERE rolname = %s\", (app_user,))
        if not cur.fetchone():
            cur.execute(f'CREATE ROLE \"{app_user}\" LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS')
        if app_pass:
            cur.execute(f'ALTER ROLE \"{app_user}\" WITH PASSWORD %s NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS', (app_pass,))
        cur.execute(f'GRANT USAGE ON SCHEMA public TO \"{app_user}\"')
        cur.execute(f'GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO \"{app_user}\"')
        cur.execute(f'GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO \"{app_user}\"')
        cur.execute(f'REVOKE UPDATE, DELETE, TRUNCATE ON TABLE auditoria FROM \"{app_user}\"')
    conn.close()
    print('RLS app role synced!')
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