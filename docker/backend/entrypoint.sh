#!/bin/bash
# Entrypoint script for SCGV Backend
# Handles migrations, static files, and superuser creation

set -euo pipefail

echo "=== SCGV Backend Entrypoint ==="

# Wait for database to be ready
echo "Waiting for database..."
python -c "
import os, sys, time, psycopg2
for i in range(30):
    try:
        conn = psycopg2.connect(os.environ.get('DATABASE_URL', ''))
        conn.close()
        print('Database ready!')
        sys.exit(0)
    except Exception as e:
        print(f'Waiting for database... ({i+1}/30)')
        time.sleep(1)
sys.exit(1)
"

# Run migrations
echo "Running migrations..."
python manage.py migrate --noinput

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