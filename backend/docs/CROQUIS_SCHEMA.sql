-- ==============================================================================
-- Esquema SQL Dual: Compatible con PostgreSQL (JSONB + UUID) y SQLite (Offline)
-- Módulo: Croquis Interactivo de Estacionamiento y Trazabilidad de Ocupación
-- ==============================================================================

-- 1. Plano Vectorial Persistible en JSON puro (sin archivos SVG estáticos)
CREATE TABLE IF NOT EXISTS croquis_estacionamiento (
    id              VARCHAR(36) PRIMARY KEY,
    sede_id         VARCHAR(36) NOT NULL,
    nombre          VARCHAR(120) NOT NULL DEFAULT 'Planta Principal',
    version         VARCHAR(10) NOT NULL DEFAULT '1.0',
    canvas_width    INTEGER NOT NULL DEFAULT 1200,
    canvas_height   INTEGER NOT NULL DEFAULT 760,
    -- En PostgreSQL usar JSONB; en SQLite TEXT con JSON válido
    croquis_json    TEXT NOT NULL,
    activo          BOOLEAN NOT NULL DEFAULT TRUE,
    actualizado_por VARCHAR(36),
    creado_en       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_croquis_sede ON croquis_estacionamiento(sede_id, activo);

-- 2. Catálogo Relacional de Puestos (sincronizado desde croquis_json para integridad y queries rápidas)
CREATE TABLE IF NOT EXISTS croquis_puesto (
    id              VARCHAR(64) PRIMARY KEY,
    croquis_id      VARCHAR(36) NOT NULL REFERENCES croquis_estacionamiento(id) ON DELETE CASCADE,
    sede_id         VARCHAR(36) NOT NULL,
    code            VARCHAR(20) NOT NULL,
    category        VARCHAR(20) NOT NULL DEFAULT 'regular', -- regular | vip | discapacitados | moto | carga
    zona            VARCHAR(40),
    centroid_x      REAL NOT NULL,
    centroid_y      REAL NOT NULL,
    width           REAL NOT NULL,
    height          REAL NOT NULL,
    angle           REAL NOT NULL DEFAULT 0,
    estado_actual   VARCHAR(20) NOT NULL DEFAULT 'LIBRE',   -- LIBRE | OCUPADO | RESERVADO | MANTENIMIENTO
    UNIQUE (sede_id, code)
);

CREATE INDEX IF NOT EXISTS idx_croquis_puesto_estado ON croquis_puesto(sede_id, estado_actual);

-- 3. Historial y Trazabilidad en Tiempo Real ("Qué y Cuándo")
CREATE TABLE IF NOT EXISTS ocupacion_puesto_historial (
    id              VARCHAR(36) PRIMARY KEY,
    sede_id         VARCHAR(36) NOT NULL,
    puesto_id       VARCHAR(64) NOT NULL REFERENCES croquis_puesto(id) ON DELETE RESTRICT,
    puesto_code     VARCHAR(20) NOT NULL,
    visita_id       VARCHAR(36),
    placa           VARCHAR(20) NOT NULL,
    modelo          VARCHAR(80),
    color           VARCHAR(30),
    visitante       VARCHAR(150),
    hora_ingreso    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    hora_salida     TIMESTAMP,
    estado          VARCHAR(20) NOT NULL DEFAULT 'OCUPADO', -- OCUPADO | LIBERADO
    observaciones   TEXT
);

CREATE INDEX IF NOT EXISTS idx_ocupacion_activo ON ocupacion_puesto_historial(sede_id, estado, placa);
CREATE INDEX IF NOT EXISTS idx_ocupacion_puesto_code ON ocupacion_puesto_historial(sede_id, puesto_code, hora_ingreso);
