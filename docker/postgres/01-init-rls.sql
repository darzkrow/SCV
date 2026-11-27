-- ==============================================================================
-- SCGV: Inicialización de Base de Datos PostgreSQL 16
-- Extensiones de seguridad, esquema y preparación para RLS
-- ==============================================================================

-- 1. Extensiones necesarias
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 2. Asegurar zona horaria estándar de Venezuela / Caracas
ALTER DATABASE scgv_db SET timezone TO 'America/Caracas';

-- 3. Mensaje de confirmación
DO $$
BEGIN
    RAISE NOTICE 'Base de datos SCGV inicializada con extensiones UUID y pgcrypto.';
END $$;
