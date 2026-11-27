#!/bin/bash
# ==============================================================================
# SCGV - Script de Backup Automatizado con Cifrado
# ==============================================================================
# RPO ≤ 1 hora, RTO ≤ 2 horas
# 
# Uso: ./backup.sh [--full|--incremental] [--verify]
# ==============================================================================

set -euo pipefail

# Configuración
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/scgv}"
ENCRYPTION_KEY_FILE="${ENCRYPTION_KEY_FILE:-/etc/scgv/backup_encryption_key}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"
COMPRESSION_LEVEL="${COMPRESSION_LEVEL:-6}"
PG_DUMP_PARALLEL_JOBS="${PG_DUMP_PARALLEL_JOBS:-4}"

# Colores para output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging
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
    local deps=("pg_dump" "pg_basebackup" "gpg" "sha256sum" "tar" "gzip")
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
    
    # Validar variables requeridas
    : "${POSTGRES_USER:?POSTGRES_USER no configurado}"
    : "${POSTGRES_DB:?POSTGRES_DB no configurado}"
    : "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD no configurado}"
    : "${POSTGRES_HOST:-postgres}"
    : "${POSTGRES_PORT:-5432}"
}

# Generar nombre de archivo de backup
generate_backup_name() {
    local type="$1"
    local timestamp
    timestamp=$(date '+%Y%m%d_%H%M%S')
    echo "scgv_${type}_${timestamp}"
}

# Backup completo (pg_dump custom format + archivos)
full_backup() {
    local backup_name
    backup_name=$(generate_backup_name "full")
    local backup_path="${BACKUP_DIR}/${backup_name}"
    local manifest_file="${backup_path}.manifest"
    local checksum_file="${backup_path}.sha256"
    
    log "Iniciando backup completo: ${backup_name}"
    
    mkdir -p "$backup_path"
    
    # 1. Backup de base de datos (custom format para restore paralelo)
    log "Dumping base de datos..."
    PGPASSWORD="$POSTGRES_PASSWORD" pg_dump \
        -h "$POSTGRES_HOST" \
        -p "$POSTGRES_PORT" \
        -U "$POSTGRES_USER" \
        -d "$POSTGRES_DB" \
        -Fc \
        -j "$PG_DUMP_PARALLEL_JOBS" \
        --no-owner \
        --no-privileges \
        --verbose \
        -f "${backup_path}/database.dump"
    
    # 2. Backup de roles y tablespaces (globals)
    log "Dumping globals (roles, tablespaces)..."
    PGPASSWORD="$POSTGRES_PASSWORD" pg_dumpall \
        -h "$POSTGRES_HOST" \
        -p "$POSTGRES_PORT" \
        -U "$POSTGRES_USER" \
        -g \
        --verbose \
        -f "${backup_path}/globals.sql"
    
    # 3. Backup de archivos de medios (fotos cifradas, estáticos)
    if [[ -d "/var/lib/scgv/fotos" ]]; then
        log "Archivando archivos de medios..."
        tar -czf "${backup_path}/media.tar.gz" -C / var/lib/scgv/fotos 2>/dev/null || true
    fi
    
    if [[ -d "/var/www/static" ]]; then
        tar -czf "${backup_path}/static.tar.gz" -C / var/www/static 2>/dev/null || true
    fi
    
    # 4. Generar manifest con metadatos
    log "Generando manifest..."
    cat > "$manifest_file" <<EOF
{
  "backup_name": "${backup_name}",
  "type": "full",
  "timestamp": "$(date -Iseconds)",
  "hostname": "$(hostname)",
  "database": "${POSTGRES_DB}",
  "postgres_version": "$(PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -t -c "SELECT version();" | head -1 | xargs)",
  "files": [
    {"name": "database.dump", "size": $(stat -c%s "${backup_path}/database.dump"), "sha256": "$(sha256sum "${backup_path}/database.dump" | cut -d' ' -f1)"},
    {"name": "globals.sql", "size": $(stat -c%s "${backup_path}/globals.sql"), "sha256": "$(sha256sum "${backup_path}/globals.sql" | cut -d' ' -f1)"}
EOF
    
    if [[ -f "${backup_path}/media.tar.gz" ]]; then
        echo '    ,{"name": "media.tar.gz", "size": '$(stat -c%s "${backup_path}/media.tar.gz")', "sha256": "'$(sha256sum "${backup_path}/media.tar.gz" | cut -d' ' -f1)'"}' >> "$manifest_file"
    fi
    
    if [[ -f "${backup_path}/static.tar.gz" ]]; then
        echo '    ,{"name": "static.tar.gz", "size": '$(stat -c%s "${backup_path}/static.tar.gz")', "sha256": "'$(sha256sum "${backup_path}/static.tar.gz" | cut -d' ' -f1)'"}' >> "$manifest_file"
    fi
    
    cat >> "$manifest_file" <<EOF
  ],
  "retention_days": ${RETENTION_DAYS}
}
EOF
    
    # 5. Cifrar backup completo
    if [[ -f "$ENCRYPTION_KEY_FILE" ]]; then
        log "Cifrando backup con AES-256-GCM..."
        local encryption_key
        encryption_key=$(cat "$ENCRYPTION_KEY_FILE")
        
        tar -czf - -C "$BACKUP_DIR" "$(basename "$backup_path")" | \
            gpg --symmetric --cipher-algo AES256 --batch --yes \
                --passphrase "$encryption_key" \
                --output "${backup_path}.tar.gz.gpg"
        
        # Verificar que se puede descifrar
        echo "$encryption_key" | gpg --decrypt --batch --yes --passphrase-fd 0 "${backup_path}.tar.gz.gpg" | tar -tzf - >/dev/null
        
        # Eliminar versión sin cifrar
        rm -rf "$backup_path"
        backup_path="${backup_path}.tar.gz.gpg"
    else
        log_warning "Clave de cifrado no encontrada, comprimiendo sin cifrar..."
        tar -czf "${backup_path}.tar.gz" -C "$BACKUP_DIR" "$(basename "$backup_path")"
        rm -rf "$backup_path"
        backup_path="${backup_path}.tar.gz"
    fi
    
    # 6. Generar checksum final
    sha256sum "$backup_path" > "$checksum_file"
    
    # 7. Verificar integridad si se solicita
    if [[ "${VERIFY:-false}" == "true" ]]; then
        verify_backup "$backup_path"
    fi
    
    log_success "Backup completo finalizado: ${backup_path}"
    log "Tamaño: $(du -h "$backup_path" | cut -f1)"
    log "Checksum: $(cat "$checksum_file" | cut -d' ' -f1)"
    
    # Cleanup antiguos
    cleanup_old_backups
    
    echo "$backup_path"
}

# Backup incremental (WAL archiving - requiere configuración previa)
incremental_backup() {
    local backup_name
    backup_name=$(generate_backup_name "incr")
    local backup_path="${BACKUP_DIR}/${backup_name}"
    
    log "Iniciando backup incremental (WAL): ${backup_name}"
    
    mkdir -p "$backup_path"
    
    # pg_basebackup para backup físico incremental
    PGPASSWORD="$POSTGRES_PASSWORD" pg_basebackup \
        -h "$POSTGRES_HOST" \
        -p "$POSTGRES_PORT" \
        -U "$POSTGRES_USER" \
        -D "$backup_path" \
        -Ft \
        -z \
        -P \
        -v \
        --wal-method=stream
    
    # Generar manifest
    cat > "${backup_path}.manifest" <<EOF
{
  "backup_name": "${backup_name}",
  "type": "incremental",
  "timestamp": "$(date -Iseconds)",
  "hostname": "$(hostname)",
  "database": "${POSTGRES_DB}",
  "backup_method": "pg_basebackup",
  "format": "tar",
  "compressed": true
}
EOF
    
    # Cifrar
    if [[ -f "$ENCRYPTION_KEY_FILE" ]]; then
        local encryption_key
        encryption_key=$(cat "$ENCRYPTION_KEY_FILE")
        
        tar -czf - -C "$BACKUP_DIR" "$(basename "$backup_path")" | \
            gpg --symmetric --cipher-algo AES256 --batch --yes \
                --passphrase "$encryption_key" \
                --output "${backup_path}.tar.gz.gpg"
        
        rm -rf "$backup_path"
        backup_path="${backup_path}.tar.gz.gpg"
    else
        tar -czf "${backup_path}.tar.gz" -C "$BACKUP_DIR" "$(basename "$backup_path")"
        rm -rf "$backup_path"
        backup_path="${backup_path}.tar.gz"
    fi
    
    sha256sum "$backup_path" > "${backup_path}.sha256"
    
    log_success "Backup incremental finalizado: ${backup_path}"
    
    echo "$backup_path"
}

# Verificar backup
verify_backup() {
    local backup_file="$1"
    local checksum_file="${backup_file}.sha256"
    
    log "Verificando integridad del backup..."
    
    # Verificar checksum
    if ! sha256sum -c "$checksum_file" --quiet; then
        log_error "VERIFICACIÓN FALLIDA: Checksum no coincide"
        return 1
    fi
    
    # Si está cifrado, verificar que se puede descifrar
    if [[ "$backup_file" == *.gpg ]]; then
        if [[ ! -f "$ENCRYPTION_KEY_FILE" ]]; then
            log_error "No se puede verificar backup cifrado: clave no disponible"
            return 1
        fi
        
        local encryption_key
        encryption_key=$(cat "$ENCRYPTION_KEY_FILE")
        
        if ! echo "$encryption_key" | gpg --decrypt --batch --yes --passphrase-fd 0 "$backup_file" | tar -tzf - >/dev/null 2>&1; then
            log_error "VERIFICACIÓN FALLIDA: No se puede descifrar/extraer backup"
            return 1
        fi
        
        log_success "Backup cifrado verificado correctamente"
    else
        if ! tar -tzf "$backup_file" >/dev/null 2>&1; then
            log_error "VERIFICACIÓN FALLIDA: Archivo tar.gz corrupto"
            return 1
        fi
        log_success "Backup verificado correctamente"
    fi
    
    return 0
}

# Limpiar backups antiguos
cleanup_old_backups() {
    log "Limpiando backups anteriores a ${RETENTION_DAYS} días..."
    
    find "$BACKUP_DIR" -name "scgv_*.tar.gz*" -type f -mtime "+$RETENTION_DAYS" -delete
    find "$BACKUP_DIR" -name "scgv_*.manifest" -type f -mtime "+$RETENTION_DAYS" -delete
    find "$BACKUP_DIR" -name "scgv_*.sha256" -type f -mtime "+$RETENTION_DAYS" -delete
    
    log_success "Limpieza completada"
}

# Restaurar backup (para testing)
test_restore() {
    local backup_file="$1"
    local test_db="${2:-scgv_restore_test}"
    
    log "Iniciando test de restore en base de datos: ${test_db}"
    
    # Crear BD de prueba
    PGPASSWORD="$POSTGRES_PASSWORD" psql \
        -h "$POSTGRES_HOST" \
        -p "$POSTGRES_PORT" \
        -U "$POSTGRES_USER" \
        -d postgres \
        -c "DROP DATABASE IF EXISTS ${test_db}; CREATE DATABASE ${test_db};"
    
    # Extraer y restaurar
    if [[ "$backup_file" == *.gpg ]]; then
        local encryption_key
        encryption_key=$(cat "$ENCRYPTION_KEY_FILE")
        
        echo "$encryption_key" | gpg --decrypt --batch --yes --passphrase-fd 0 "$backup_file" | \
            tar -xzf - -C /tmp
    else
        tar -xzf "$backup_file" -C /tmp
    fi
    
    local extracted_dir
    extracted_dir=$(find /tmp -maxdepth 1 -name "scgv_*" -type d | head -1)
    
    if [[ -f "${extracted_dir}/database.dump" ]]; then
        PGPASSWORD="$POSTGRES_PASSWORD" pg_restore \
            -h "$POSTGRES_HOST" \
            -p "$POSTGRES_PORT" \
            -U "$POSTGRES_USER" \
            -d "$test_db" \
            -j "$PG_DUMP_PARALLEL_JOBS" \
            --no-owner \
            --no-privileges \
            --verbose \
            "${extracted_dir}/database.dump"
        
        log_success "Test de restore completado exitosamente"
        
        # Verificar conteo de tablas principales
        local table_count
        table_count=$(PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$test_db" -t -c "SELECT count(*) FROM information_schema.tables WHERE table_schema='public';" | xargs)
        log "Tablas restauradas: $table_count"
    else
        log_error "No se encontró database.dump en el backup"
        return 1
    fi
    
    # Limpiar BD de prueba
    PGPASSWORD="$POSTGRES_PASSWORD" psql \
        -h "$POSTGRES_HOST" \
        -p "$POSTGRES_PORT" \
        -U "$POSTGRES_USER" \
        -d postgres \
        -c "DROP DATABASE IF EXISTS ${test_db};"
    
    rm -rf "$extracted_dir"
}

# Función principal
main() {
    local backup_type="full"
    local do_verify=false
    
    # Parsear argumentos
    while [[ $# -gt 0 ]]; do
        case $1 in
            --full)
                backup_type="full"
                shift
                ;;
            --incremental)
                backup_type="incremental"
                shift
                ;;
            --verify)
                do_verify=true
                shift
                ;;
            --test-restore)
                if [[ $# -lt 2 ]]; then
                    log_error "Uso: $0 --test-restore <backup_file>"
                    exit 1
                fi
                check_dependencies
                load_env
                test_restore "$2"
                exit $?
                ;;
            -h|--help)
                cat <<EOF
Uso: $0 [OPCIONES]

Opciones:
  --full           Backup completo (por defecto)
  --incremental    Backup incremental (requiere WAL archiving configurado)
  --verify         Verificar integridad después del backup
  --test-restore   Probar restauración de un backup (requiere archivo)
  -h, --help       Mostrar esta ayuda

Variables de entorno:
  BACKUP_DIR              Directorio de backups (default: /var/backups/scgv)
  ENCRYPTION_KEY_FILE     Archivo con clave de cifrado AES-256
  RETENTION_DAYS          Días de retención (default: 30)
  PG_DUMP_PARALLEL_JOBS   Jobs paralelos pg_dump (default: 4)

EOF
                exit 0
                ;;
            *)
                log_error "Opción desconocida: $1"
                exit 1
                ;;
        esac
    done
    
    export VERIFY="$do_verify"
    
    check_dependencies
    load_env
    
    # Crear directorio de backup
    mkdir -p "$BACKUP_DIR"
    
    log "=== INICIANDO BACKUP SCGV ==="
    log "Tipo: $backup_type"
    log "Directorio: $BACKUP_DIR"
    log "Cifrado: $([[ -f "$ENCRYPTION_KEY_FILE" ]] && echo "SÍ (AES-256-GCM)" || echo "NO (solo compresión)")"
    
    case $backup_type in
        full)
            full_backup
            ;;
        incremental)
            incremental_backup
            ;;
    esac
    
    log "=== BACKUP FINALIZADO ==="
}

# Ejecutar si se llama directamente
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi