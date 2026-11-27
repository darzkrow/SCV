# Generated migration for unique partial index on active visits
# Creates a unique index to prevent duplicate active carnet assignments per visitor
# PostgreSQL-specific: partial indexes with WHERE clause

from django.db import migrations
from django.db import connection


def create_partial_index(apps, schema_editor):
    """Crea índice único parcial para carnet activo (solo PostgreSQL)."""
    if connection.vendor != 'postgresql':
        return
    
    sql = """
    -- Índice único parcial para evitar que un carnet esté asignado 
    -- a más de una visita simultáneamente EN_INSTALACIONES
    CREATE UNIQUE INDEX uq_visita_activa_carnet 
    ON visita (carnet_id) 
    WHERE estado = 'EN_INSTALACIONES' AND carnet_id IS NOT NULL;
    """
    schema_editor.execute(sql)


def drop_partial_index(apps, schema_editor):
    """Elimina el índice único parcial (solo PostgreSQL)."""
    if connection.vendor != 'postgresql':
        return
    
    sql = """
    DROP INDEX IF EXISTS uq_visita_activa_carnet;
    """
    schema_editor.execute(sql)


class Migration(migrations.Migration):

    dependencies = [
        ('visitors', '0001_initial'),
        ('badges', '0002_initial'),  # Ensure Carnet model exists
    ]

    operations = [
        migrations.RunPython(
            code=create_partial_index,
            reverse_code=drop_partial_index,
        ),
    ]