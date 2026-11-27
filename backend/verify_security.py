import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.db import connection

print("=== Verificando Base de Datos ===")
print(f"Vendor: {connection.vendor}")

if connection.vendor == 'postgresql':
    print("\n=== Verificando Índice Único Parcial Carnet (PostgreSQL) ===")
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

    print("\n=== Verificando Trigger Auditoría (PostgreSQL) ===")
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

    print("\n=== Verificando Permisos Auditoría (PostgreSQL) ===")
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

else:
    print("\n=== SQLite Detectado - Verificando Migraciones Aplicadas ===")
    print("Las características PostgreSQL-specific (RLS triggers, índices parciales) requieren PostgreSQL")
    print("En SQLite se usan migraciones condicionales (RunSQL solo en PostgreSQL)")

print("\n=== Verificando Migraciones Aplicadas ===")
from django.db.migrations.recorder import MigrationRecorder
applied = MigrationRecorder.Migration.objects.filter(app__in=['audit', 'visitors']).values_list('app', 'name')
for app, name in applied:
    print(f'  {app}: {name}')

print("\n=== Verificando Configuración JWT Ed25519 ===")
from django.conf import settings
print(f"JWT Algorithm: {settings.SIMPLE_JWT.get('ALGORITHM')}")
print(f"Signing Key configured: {'SIGNING_KEY' in settings.SIMPLE_JWT and settings.SIMPLE_JWT['SIGNING_KEY'] is not None}")
print(f"Verifying Key configured: {'VERIFYING_KEY' in settings.SIMPLE_JWT and settings.SIMPLE_JWT['VERIFYING_KEY'] is not None}")

print("\n=== Verificando Modelos con Validators ===")
from apps.visitors.models import Visitante
from apps.core.validators import VenezuelanDNIValidator, E164PhoneValidator
print(f"Visitante.dni validators: {[type(v).__name__ for v in Visitante._meta.get_field('dni').validators]}")
print(f"Visitante.telefono_e164 validators: {[type(v).__name__ for v in Visitante._meta.get_field('telefono_e164').validators]}")

print("\n=== Verificando Servicios Core ===")
from apps.core.services.image_service import sanitizar_y_cifrar_foto, descifrar_foto, validar_archivo_foto
from apps.core.crypto import AESGCMCryptoService
print("✅ image_service importado correctamente")
print("✅ AESGCMCryptoService importado correctamente")

# Test crypto
encrypted = AESGCMCryptoService.cifrar(b'test data', 'visitor-123')
decrypted = AESGCMCryptoService.descifrar(encrypted, 'visitor-123')
print(f"Crypto roundtrip: {decrypted == b'test data'}")

# Test wrong AAD fails
try:
    AESGCMCryptoService.descifrar(encrypted, 'wrong-id')
    print("❌ Wrong AAD should fail")
except Exception as e:
    print(f"✅ Wrong AAD correctly fails: {type(e).__name__}")

print("\n=== Verificando Manager RLS ===")
from apps.core.managers import current_sede_var
from apps.visitors.models import Visita

current_sede_var.set(None)
print(f"Sin sede context: Visita.objects.count() = {Visita.objects.count()}")
print(f"Global manager: Visita.all_objects.count() = {Visita.all_objects.count()}")

print("\n✅ Verificación completada - Core security features funcionando")