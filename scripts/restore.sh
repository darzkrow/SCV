#!/bin/bash
# ==============================================================================
# SCGV - Script de Restauración de Backup
# ==============================================================================
# RTO ≤ 2 horas
#
# Uso: ./restore.sh <backup_file> [--target-db <db_name>] [--verify-only]
# ==============================================================================

set -euo pipefail

# Configuración
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
ENCRYPTION_KEY_FILE="${ENCRYPTION_KEY_FILE:-/etc/scgv/backup_encryption_key}"
PG_DUMP_PARALLEL_JOBS="${PG_DUMP_PARALLEL_JOBS:-4}"
TEMP_DIR="${TEMP_DIR:-/tmp/scgv_restore}"

# Colores
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log() {
    echo -e "${BLUE}[$(date '+%Y-%m-%d %H:%M:%S')]${NC} $*"
}

log_success() {
    echo -e "${GREEN}[$(date '+%Y-%m-%d %H:%M:%S')] ✓${NC} $*"
}

log_warning() {
    echo -e "${YELLOW}[$(date '+%Y-%m-%d %H:%M:%S')] ⚠${NC} $*"
}

log_error() {
    echo -e "${RED}[$(date '+%Y-%m-%d %H:%M:%S')] ✗${NC} $*"
}

# Verificar dependencias
check_dependencies() {
    local deps=("pg_restore" "psql" "gpg" "sha256sum" "tar" "gzip")
    for dep in "${deps[@]}"; do
        if ! command -v "$dep" &> /dev/null; then
            log_error "Dependencia faltante: $dep"
            exit 1
        fi
    done
}

# Cargar variables de entorno
load_env() {
    if [[ -f "$PROJECT_ROOT/.env" ]]; then
        set -a
        source "$PROJECT_ROOT/.env"
        set +a
    fi
    
    : "${POSTGRES_USER:?POSTGRES_USER no configurado}"
    : "${POSTGRES_DB:?POSTGRES_DB no configurado}"
    : "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD no configurado}"
    : "${POSTGRES_HOST:-postgres}"
    : "${POSTGRES_PORT:-5432}"
}

# Verificar checksum
verify_checksum() {
    local backup_file="$1"
    local checksum_file="${backup_file}.sha256"
    
    if [[ ! -f "$checksum_file" ]]; then
        log_warning "Archivo de checksum no encontrado: $checksum_file"
        return 0
    fi
    
    log "Verificando checksum SHA256..."
    if sha256sum -c "$checksum_file" --quiet; then
        log_success "Checksum verificado correctamente"
        return 0
    else
        log_error "VERIFICACIÓN FALLIDA: Checksum no coincide"
        return 1
    fi
}

# Descifrar y extraer backup
extract_backup() {
    local backup_file="$1"
    local extract_dir="$2"
    
    log "Extrayendo backup..."
    
    mkdir -p "$extract_dir"
    
    if [[ "$backup_file" == *.gpg ]]; then
        if [[ ! -f "$ENCRYPTION_KEY_FILE" ]]; then
            log_error "Backup cifrado pero no se encontró clave de descifrado: $ENCRYPTION_KEY_FILE"
            return 1
        fi
        
        local encryption_key
        encryption_key=$(cat "$ENCRYPTION_KEY_FILE")
        
        log "Descifrando backup..."
        if ! echo "$encryption_key" | gpg --decrypt --batch --yes --passphrase-fd 0 "$backup_file" | tar -xzf - -C "$extract_dir"; then
            log_error "Error al descifrar/extraer backup"
            return 1
        fi
    else
        if ! tar -xzf "$backup_file" -C "$extract_dir"; then
            log_error "Error al extraer backup"
            return 1
        fi
    fi
    
    # Encontrar directorio extraído
    local backup_dir
    backup_dir=$(find "$extract_dir" -maxdepth 1 -name "scgv_*" -type d | head -1)
    
    if [[ -z "$backup_dir" ]]; then
        log_error "No se encontró directorio de backup extraído"
        return 1
    fi
    
    echo "$backup_dir"
}

# Verificar manifest
verify_manifest() {
    local backup_dir="$1"
    local manifest_file="${backup_dir}.manifest"
    
    if [[ ! -f "$manifest_file" ]]; then
        log_warning "Manifest no encontrado, continuando sin verificación de manifest"
        return 0
    fi
    
    log "Verificando manifest..."
    
    # Verificar checksums de archivos internos
    local manifest_checksums
    manifest_checksums=$(jq -r '.files[] | "\(.sha256)  \(.name)"' "$manifest_file" 2>/dev/null)
    
    if [[ -n "$manifest_checksums" ]]; then
        cd "$backup_dir"
        echo "$manifest_checksums" | sha256sum -c --quiet
        if [[ $? -eq 0 ]]; then
            log_success "Manifest verificado: todos los checksums coinciden"
        else
            log_error "VERIFICACIÓN FALLIDA: Checksums en manifest no coinciden"
            return 1
        fi
        cd - >/dev/null
    fi
    
    return 0
}

# Restaurar base de datos
restore_database() {
    local backup_dir="$1"
    local target_db="$2"
    local drop_first="${3:-true}"
    
    local dump_file="${backup_dir}/database.dump"
    local globals_file="${backup_dir}/globals.sql"
    
    if [[ ! -f "$dump_file" ]]; then
        log_error "No se encontró database.dump en el backup"
        return 1
    fi
    
    log "Restaurando base de datos: ${target_db}"
    
    # Eliminar y crear BD si se solicita
    if [[ "$drop_first" == "true" ]]; then
        log "Eliminando base de datos existente..."
        PGPASSWORD="$POSTGRES_PASSWORD" psql \
            -h "$POSTGRES_HOST" \
            -p "$POSTGRES_PORT" \
            -U "$POSTGRES_USER" \
            -d postgres \
            -c "DROP DATABASE IF EXISTS ${target_db};"
        
        log "Creando base de datos nueva..."
        PGPASSWORD="$POSTGRES_PASSWORD" psql \
            -h "$POSTGRES_HOST" \
            -p "$POSTGRES_PORT" \
            -U "$POSTGRES_USER" \
            -d postgres \
            -c "CREATE DATABASE ${target_db};"
    fi
    
    # Restaurar globals primero (roles, tablespaces)
    if [[ -f "$globals_file" ]]; then
        log "Restaurando globals (roles, tablespaces)..."
        PGPASSWORD="$POSTGRES_PASSWORD" psql \
            -h "$POSTGRES_HOST" \
            -p "$POSTGRES_PORT" \
            -U "$POSTGRES_USER" \
            -d postgres \
            -f "$globals_file" \
            --quiet || log_warning "Algunos globals no se pudieron restaurar (puede ser normal)"
    fi
    
    # Restaurar dump de base de datos
    log "Restaurando dump de base de datos (esto puede tomar varios minutos)..."
    PGPASSWORD="$POSTGRES_PASSWORD" pg_restore \
        -h "$POSTGRES_HOST" \
        -p "$POSTGRES_PORT" \
        -U "$POSTGRES_USER" \
        -d "$target_db" \
        -j "$PG_DUMP_PARALLEL_JOBS" \
        --no-owner \
        --no-privileges \
        --verbose \
        "$dump_file"
    
    if [[ $? -eq 0 ]]; then
        log_success "Base de datos restaurada exitosamente"
    else
        log_error "Error durante la restauración de la base de datos"
        return 1
    fi
    
    # Verificar restauración
    verify_restore "$target_db"
}

# Verificar restauración
verify_restore() {
    local target_db="$1"
    
    log "Verificando restauración..."
    
    # Contar tablas
    local table_count
    table_count=$(PGPASSWORD="$POSTGRES_PASSWORD" psql \
        -h "$POSTGRES_HOST" \
        -p "$POSTGRES_PORT" \
        -U "$POSTGRES_USER" \
        -d "$target_db" \
        -t -c "SELECT count(*) FROM information_schema.tables WHERE table_schema='public';" | xargs)
    
    log "Tablas en esquema public: $table_count"
    
    # Verificar tablas críticas
    local critical_tables=("auditoria" "visitors_visita" "visitors_visitante" "tenants_usuario" "badges_carnet")
    for table in "${critical_tables[@]}"; do
        local exists
        exists=$(PGPASSWORD="$POSTGRES_PASSWORD" psql \
            -h "$POSTGRES_HOST" \
            -p "$POSTGRES_PORT" \
            -U "$POSTGRES_USER" \
            -d "$target_db" \
            -t -c "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name='${table}');" | xargs)
        
        if [[ "$exists" == "t" ]]; then
            local row_count
            row_count=$(PGPASSWORD="$POSTGRES_PASSWORD" psql \
                -h "$POSTGRES_HOST" \
                -p "$POSTGRES_PORT" \
                -U "$POSTGRES_USER" \
                -d "$target_db" \
                -t -c "SELECT count(*) FROM ${table};" | xargs)
            log "  ✓ ${table}: ${row_count} filas"
        else
            log_warning "  ⚠ ${table}: NO EXISTE"
        fi
    done
    
    # Verificar integridad de auditoría (hash chain)
    log "Verificando integridad de auditoría..."
    local integrity_check
    integrity_check=$(PGPASSWORD="$POSTGRES_PASSWORD" psql \
        -h "$POSTGRES_HOST" \
        -p "$POSTGRES_PORT" \
        -U "$POSTGRES_USER" \
        -d "$target_db" \
        -t -c "
        WITH ordered AS (
            SELECT id, integrity_hash,
                   lag(integrity_hash) OVER (ORDER BY timestamp) as prev_hash
            FROM auditoria
            ORDER BY timestamp
        )
        SELECT count(*) FROM ordered WHERE prev_hash IS NOT NULL AND integrity_hash != prev_hash;
        " | xargs)
    
    if [[ "$integrity_check" == "0" ]]; then
        log_success "Integridad de auditoría (hash chain): VÁLIDA"
    else
        log_error "INTEGRIDAD DE AUDITORÍA COMPROMETIDA: $integrity_check inconsistencias"
        return 1
    fi
    
    return 0
}

# Restaurar archivos de medios
restore_media() {
    local backup_dir="$1"
    
    if [[ -f "${backup_dir}/media.tar.gz" ]]; then
        log "Restaurando archivos de medios..."
        tar -xzf "${backup_dir}/media.tar.gz" -C /
        log_success "Archivos de medios restaurados"
    fi
    
    if [[ -f "${backup_dir}/static.tar.gz" ]]; then
        log "Restaurando archivos estáticos..."
        tar -xzf "${backup_dir}/static.tar.gz" -C /
        log_success "Archivos estáticos restaurados"
    fi
}

# Función principal
main() {
    local backup_file=""
    local target_db=""
    local verify_only=false
    local skip_media=false
    
    # Parsear argumentos
    while [[ $# -gt 0 ]]; do
        case $1 in
            --target-db)
                target_db="$2"
                shift 2
                ;;
            --verify-only)
                verify_only=true
                shift
                ;;
            --skip-media)
                skip_media=true
                shift
                ;;
            -h|--help)
                cat <<EOF
Uso: $0 <backup_file> [OPCIONES]

Argumentos:
  backup_file          Archivo de backup a restaurar (.tar.gz o .tar.gz.gpg)

Opciones:
  --target-db <name>   Base de datos destino (default: POSTGRES_DB del .env)
  --verify-only        Solo verificar integridad, no restaurar
  --skip-media         No restaurar archivos de medios/estáticos
  -h, --help           Mostrar esta ayuda

Ejemplos:
  $0 /var/backups/scgv/scgv_full_20261127_020000.tar.gz.gpg
  $0 backup.tar.gz --target-db scgv_restore_test --verify-only
  $0 backup.tar.gz --skip-media

EOF
                exit 0
                ;;
            *)
                if [[ -z "$backup_file" ]]; then
                    backup_file="$1"
                else
                    log_error "Argumento desconocido: $1"
                    exit 1
                fi
                shift
                ;;
        esac
    done
    
    if [[ -z "$backup_file" ]]; then
        log_error "Se requiere archivo de backup"
        exit 1
    fi
    
    if [[ ! -f "$backup_file" ]]; then
        log_error "Archivo de backup no encontrado: $backup_file"
        exit 1
    fi
    
    # Default target_db
    if [[ -z "$target_db" ]]; then
        target_db="${POSTGRES_DB:-scgv_db}"
    fi
    
    check_dependencies
    load_env
    
    log "=== INICIANDO RESTAURACIÓN SCGV ==="
    log "Backup: $backup_file"
    log "Base de datos destino: $target_db"
    log "Solo verificación: $verify_only"
    
    # Verificar checksum
    if ! verify_checksum "$backup_file"; then
        exit 1
    fi
    
    # Extraer backup
    local extract_dir="${TEMP_DIR}_$(date +%s)"
    local backup_dir
    backup_dir=$(extract_backup "$backup_file" "$extract_dir")
    
    if [[ $? -ne 0 ]]; then
        rm -rf "$extract_dir"
        exit 1
    fi
    
    # Verificar manifest
    if ! verify_manifest "$backup_dir"; then
        rm -rf "$extract_dir"
        exit 1
    fi
    
    if [[ "$verify_only" == "true" ]]; then
        log_success "Verificación completada exitosamente (no se restauró)"
        rm -rf "$extract_dir"
        exit 0
    fi
    
    # Confirmar antes de restaurar en producción
    if [[ "$target_db" == "${POSTGRES_DB}" ]]; then
        log_warning "¡ADVERTENCIA! Vas a restaurar sobre la base de datos de PRODUCCIÓN: ${target_db}"
        read -p "¿Estás seguro? Escribe 'CONFIRMAR' para continuar: " confirm
        if [[ "$confirm" != "CONFIRMAR" ]]; then
            log "Restauración cancelada por el usuario"
            rm -rf "$extract_dir"
            exit 0
        fi
    fi
    
    # Restaurar base de datos
    if ! restore_database "$backup_dir" "$target_db"; then
        rm -rf "$extract_dir"
        exit 1
    fi
    
    # Restaurar medios
    if [[ "$skip_media" != "true" ]]; then
        restore_media "$backup_dir"
    fi
    
    # Limpiar
    rm -rf "$extract_dir"
    
    log_success "=== RESTAURACIÓN COMPLETADA EXITOSAMENTE ==="
    log "Base de datos: $target_db"
    log "Tiempo total: $SECONDS segundos"
}

# Ejecutar si se llama directamente
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi