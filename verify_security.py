import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.db import connection

print("=== Verificando Índice Único Parcial Carnet ===")
with connection.cursor() as cursor:
    cursor.execute("""
        SELECT indexname, indexdef 
        FROM pg_indexes 
        WHERE indexname = 'uq_visita_activa_carnet'
    """)
    result = cursor.fetchone()
    if result:
        print('✅ Unique index uq_visita_activa_carnet EXISTE:')
        print(result[1])
    else:
        print('❌ Unique index NO ENCONTRADO')

print("\n=== Verificando Trigger Auditoría ===")
with connection.cursor() as cursor:
    cursor.execute("""
        SELECT tgname 
        FROM pg_trigger 
        WHERE tgname = 'trg_inmutabilidad_auditoria'
    """)
    result = cursor.fetchone()
    if result:
        print('✅ Audit trigger trg_inmutabilidad_auditoria EXISTE')
    else:
        print('❌ Audit trigger NO ENCONTRADO')

print("\n=== Verificando Permisos Auditoría ===")
with connection.cursor() as cursor:
    cursor.execute("""
        SELECT grantee, privilege_type 
        FROM information_schema.table_privileges 
        WHERE table_name = 'auditoria'
    """)
    results = cursor.fetchall()
    print('Permisos tabla auditoria:')
    for r in results:
        print(f'  {r[0]}: {r[1]}')

print("\n=== Verificando Migraciones Aplicadas ===")
from django.db.migrations.recorder import MigrationRecorder
applied = MigrationRecorder.Migration.objects.filter(app__in=['audit', 'visitors']).values_list('app', 'name')
for app, name in applied:
    print(f'  {app}: {name}')

print("\n✅ Verificación completada")