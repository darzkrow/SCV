# Generated migration for audit immutability triggers
# This migration:
# 1. REVOKEs UPDATE, DELETE, TRUNCATE on auditoria table from app user (PostgreSQL only)
# 2. Creates a trigger function that raises exception on modification attempts (PostgreSQL only)
# 3. Creates a BEFORE UPDATE OR DELETE trigger on auditoria table (PostgreSQL only)
# 4. Creates a trigger to auto-compute integrity_hash on INSERT

from django.db import migrations
from django.db import connection


def apply_immutability(apps, schema_editor):
    """Aplica las restricciones de inmutabilidad a la tabla auditoria (solo PostgreSQL)."""
    # Solo ejecutar en PostgreSQL - SQLite no soporta REVOKE, CREATE FUNCTION, triggers
    if connection.vendor != 'postgresql':
        return
    
    sql = """
    -- 1. Revocar permisos de modificación al usuario de aplicación
    REVOKE UPDATE, DELETE, TRUNCATE ON auditoria FROM scgv_app_user;
    
    -- 2. Función de bloqueo que lanza excepción en intentos de modificación
    CREATE OR REPLACE FUNCTION bloquear_modificacion_auditoria()
    RETURNS trigger
    LANGUAGE plpgsql
    SECURITY DEFINER
    AS $$
    BEGIN
        RAISE EXCEPTION 'La tabla auditoria es inmutable: no se permiten operaciones UPDATE, DELETE ni TRUNCATE';
    END;
    $$;
    
    -- 3. Trigger BEFORE UPDATE OR DELETE que invoca la función de bloqueo
    DROP TRIGGER IF EXISTS trg_inmutabilidad_auditoria ON auditoria;
    CREATE TRIGGER trg_inmutabilidad_auditoria
    BEFORE UPDATE OR DELETE ON auditoria
    FOR EACH ROW
    EXECUTE FUNCTION bloquear_modificacion_auditoria();
    
    -- 4. Función para calcular hash de integridad automáticamente en INSERT
    CREATE OR REPLACE FUNCTION calcular_hash_integridad_auditoria()
    RETURNS trigger
    LANGUAGE plpgsql
    SECURITY DEFINER
    AS $$
    DECLARE
        prev_hash TEXT;
        hash_data JSONB;
        serialized TEXT;
        new_hash TEXT;
    BEGIN
        -- Obtener hash del registro anterior (más reciente para esta sede)
        SELECT integrity_hash INTO prev_hash
        FROM auditoria
        WHERE sede_id = NEW.sede_id
        ORDER BY timestamp DESC
        LIMIT 1;
        
        -- Si no hay previo, usar string vacío
        IF prev_hash IS NULL THEN
            prev_hash := '';
        END IF;
        
        -- Construir datos para hash (determinístico)
        hash_data := jsonb_build_object(
            'id', NEW.id,
            'timestamp', NEW.timestamp,
            'sede_id', NEW.sede_id,
            'username', COALESCE(NEW.username, ''),
            'accion', COALESCE(NEW.accion, ''),
            'entidad', COALESCE(NEW.entidad, ''),
            'entidad_id', COALESCE(NEW.entidad_id, ''),
            'ip_origen', COALESCE(NEW.ip_origen::text, ''),
            'datos_anteriores', COALESCE(NEW.datos_anteriores, '{}'::jsonb),
            'datos_nuevos', COALESCE(NEW.datos_nuevos, '{}'::jsonb),
            'previous_hash', prev_hash
        );
        
        -- Serializar determinísticamente (keys ordenados)
        serialized := hash_data::text;
        
        -- Calcular SHA256
        new_hash := encode(digest(serialized, 'sha256'), 'hex');
        
        -- Asignar al nuevo registro
        NEW.integrity_hash := new_hash;
        
        RETURN NEW;
    END;
    $$;
    
    -- 5. Trigger BEFORE INSERT para calcular hash automáticamente
    DROP TRIGGER IF EXISTS trg_integridad_auditoria ON auditoria;
    CREATE TRIGGER trg_integridad_auditoria
    BEFORE INSERT ON auditoria
    FOR EACH ROW
    EXECUTE FUNCTION calcular_hash_integridad_auditoria();
    
    -- 6. Índice para verificación eficiente de integridad
    CREATE INDEX IF NOT EXISTS idx_auditoria_sede_timestamp_hash 
    ON auditoria (sede_id, timestamp DESC, integrity_hash);
    """
    schema_editor.execute(sql)


def reverse_immutability(apps, schema_editor):
    """Revierte las restricciones de inmutabilidad (solo PostgreSQL)."""
    if connection.vendor != 'postgresql':
        return
    
    sql = """
    DROP TRIGGER IF EXISTS trg_inmutabilidad_auditoria ON auditoria;
    DROP TRIGGER IF EXISTS trg_integridad_auditoria ON auditoria;
    DROP FUNCTION IF EXISTS bloquear_modificacion_auditoria();
    DROP FUNCTION IF EXISTS calcular_hash_integridad_auditoria();
    GRANT UPDATE, DELETE, TRUNCATE ON auditoria TO scgv_app_user;
    DROP INDEX IF EXISTS idx_auditoria_sede_timestamp_hash;
    """
    schema_editor.execute(sql)


class Migration(migrations.Migration):

    dependencies = [
        ('audit', '0003_audit_integrity_fields'),
    ]

    operations = [
        migrations.RunPython(
            code=apply_immutability,
            reverse_code=reverse_immutability,
        ),
    ]