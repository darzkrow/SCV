-- ==============================================================================
-- SCGV: Inicialización de Base de Datos PostgreSQL 16
-- Extensiones de seguridad, esquema, RLS y hardening
-- ==============================================================================

-- 1. Extensiones necesarias
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "pg_stat_statements";  -- Para monitoreo de queries

-- 2. Asegurar zona horaria estándar de Venezuela / Caracas
ALTER DATABASE scgv_db SET timezone TO 'America/Caracas';

-- 3. Configuración de seguridad a nivel de base de datos
ALTER DATABASE scgv_db SET log_statement = 'ddl';  -- Log DDL statements
ALTER DATABASE scgv_db SET log_min_duration_statement = 1000;  -- Log queries > 1s
ALTER DATABASE scgv_db SET idle_in_transaction_session_timeout = '60s';  -- Timeout transacciones idle
ALTER DATABASE scgv_db SET statement_timeout = '30s';  -- Timeout statements

-- 4. Crear usuario de aplicación con permisos mínimos (RLS enforcement)
-- Este usuario será usado por Django para conectarse
DO $$
BEGIN
    -- Crear rol de aplicación sin privilegios de superusuario ni BYPASSRLS
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'scgv_app_user') THEN
        CREATE ROLE scgv_app_user LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD 'CHANGE_ME_IN_PRODUCTION';
    ELSE
        ALTER ROLE scgv_app_user WITH NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
    END IF;
    
    -- Permisos operacionales mínimos en tablas públicas (RLS filtra por app.current_sede_id)
    GRANT USAGE ON SCHEMA public TO scgv_app_user;
    GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO scgv_app_user;
    GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO scgv_app_user;
    ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO scgv_app_user;
    ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO scgv_app_user;

    -- REVOCAR explícitamente mutaciones destructivas en tabla de auditoría (append-only)
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'auditoria') THEN
        REVOKE UPDATE, DELETE, TRUNCATE ON TABLE auditoria FROM scgv_app_user;
    END IF;
    
    RAISE NOTICE 'Usuario scgv_app_user configurado con permisos mínimos.';
EXCEPTION WHEN OTHERS THEN
    RAISE NOTICE 'Nota: scgv_app_user se configurará en migración de auditoría.';
END $$;

-- 4b. Crear usuario dedicado de solo lectura para postgres_exporter (pg_monitor)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'scgv_metrics_user') THEN
        CREATE ROLE scgv_metrics_user LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD 'CHANGE_ME_IN_PRODUCTION';
    ELSE
        ALTER ROLE scgv_metrics_user WITH NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
    END IF;
    GRANT pg_monitor TO scgv_metrics_user;
    RAISE NOTICE 'Usuario scgv_metrics_user configurado con rol pg_monitor.';
END $$;

-- 5. Configurar parámetros de conexión para el usuario de aplicación
ALTER ROLE scgv_app_user SET statement_timeout = '30s';
ALTER ROLE scgv_app_user SET idle_in_transaction_session_timeout = '60s';
ALTER ROLE scgv_app_user SET lock_timeout = '10s';

-- 6. Mensaje de confirmación
DO $$
BEGIN
    RAISE NOTICE 'Base de datos SCGV inicializada con hardening de seguridad.';
    RAISE NOTICE 'IMPORTANTE: Cambiar password de scgv_app_user en producción.';
END $$;
