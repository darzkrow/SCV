# Análisis Detallado del Backend SCGV (Sistema de Control y Gestión de Visitantes)

## 1. Visión General de la Arquitectura

### 1.1 Stack Tecnológico
- **Framework**: Django 5.0 + Django REST Framework
- **Base de Datos**: PostgreSQL 16 con Row-Level Security (RLS) / SQLite para testing
- **Autenticación**: JWT Ed25519 asimétrico (SimpleJWT) + Token Blacklist
- **Cache/Colas**: Redis 7.2 + Celery (worker + beat)
- **Monitoreo**: Prometheus + django-prometheus
- **Documentación**: drf-spectacular (OpenAPI 3.0 / Swagger UI)
- **Cola de tareas**: Celery + Redis (broker) + django-celery-beat/results
- **Logging**: Structured JSON logging con correlation IDs

### 1.2 Arquitectura Multi-Tenant con Aislamiento RLS
```
┌─────────────────────────────────────────────────────────────────┐
│                    ORGANIZACIÓN (Tenant Raíz)                    │
│  (ej. Hidroven)                                                 │
└──────────────────────┬──────────────────────────────────────────┘
                       │
        ┌──────────────┼──────────────┐
        ▼              ▼              ▼
┌───────────────┐ ┌───────────┐ ┌─────────────┐
│   SEDE CEN    │ │ SEDE EST  │ │  SEDE LARA  │
│ (Planta       │ │ (Estación │ │  (Sede      │
│  Central)     │ │  Norte)   │ │   Lara)     │
└───────┬───────┘ └─────┬─────┘ └──────┬──────┘
        │               │              │
   ┌────┴────┐     ┌────┴────┐    ┌────┴────┐
   ▼         ▼     ▼         ▼    ▼         ▼
Visitantes  Carnets Estacionam. Alertas  Novedades  Auditoría
(Visitantes) (Carnet) (Parking)   (WhatsApp) (Libro)   (Auditoría)
```

### 1.3 Principios de Diseño
1. **Aislamiento Multi-Tenant**: Row-Level Security (RLS) en PostgreSQL + `SedeScopedManager`
2. **Aislamiento por Sede**: `SedeScopedManager` filtra automáticamente por `sede_id` activa
3. **Inmutabilidad**: Registros inmutables tras confirmación (`is_locked`, hashes SHA-256)
4. **Trazabilidad Completa**: Correlation IDs, Request IDs, Hash chain en auditoría
5. **Seguridad por Defecto**: JWT Ed25519, RLS, Rate Limiting, CSP, Security Headers

---

## 2. Módulos del Dominio (Apps)

### 2.1 Apps Principales (9 módulos)

| App | Responsabilidad | Modelo Principal | Endpoints Base |
|-----|----------------|------------------|----------------|
| **tenants** | Multi-tenancy, usuarios, roles, sedes, config | `Organizacion`, `Sede`, `Usuario`, `UsuarioSede`, `ConfiguracionSede` | `/api/`, `/api/sedes/<id>/config/` |
| **visitors** | Visitantes, visitas, pre-registro, check-in/out | `Visitante`, `Visita`, `Vehiculo` | `/api/sedes/<id>/visitas/`, `/pre-registro/`, `/check-in/`, `/check-out/` |
| **badges** | Carnets físicos (inventario, asignación, devolución) | `Carnet` | `/api/sedes/<id>/carnets/` |
| **parking** | Estacionamiento vehicular (puestos, reservas, ocupación) | `ZonaEstacionamiento`, `PuestoEstacionamiento`, `ReservaPuesto`, `Estacionamiento` | `/api/sedes/<id>/estacionamiento/` |
| **alerts** | Alertas WhatsApp (programación, envío, reintentos, resolución) | `AlertaWhatsApp` | `/api/sedes/<id>/alertas/` |
| **audit** | Auditoría forense inmutable, hash chain, integridad, exportación | `Auditoria`, `Incidente` | `/api/sedes/<id>/auditoria/` |
| **branding** | White-label, temas, temas por sede, herencia | `TemaOrganizacion`, `TemaSede` | `/api/branding/`, `/api/org/branding/` |
| **novedades** | Libro digital de novedades (turnos, entradas, hash chain, QR) | `TurnoGuardia`, `EntradaNovedad`, `AdjuntoNovedad` | `/api/sedes/<id>/novedades/` |
| **notifications** | Proveedores de notificación (WhatsApp, Email, SMS) | Proveedores, Service | `/api/sedes/<id>/notificaciones/` |

---

## 3. Flujos Principales (Flujos de Negocio)

### 3.1 Flujo de Pre-Registro de Visita
```mermaid
sequenceDiagram
    participant R as Recepcionista
    participant API as API Backend
    participant DB as PostgreSQL
    participant WH as WhatsApp Worker
    
    R->>API: POST /api/sedes/{id}/visitas/pre-registro/
    API->>DB: Validar visitante (DNI único por org)
    API->>DB: Crear Visitante + Visita (PRE_REGISTRADO)
    API->>DB: log_audit(PRE_REGISTRO_CREATE)
    API-->>R: 201 Created {codigo_visita, visita_id}
    R->>Visitante: Entrega código QR/código
    Visitante->>Recepcionista: Presenta código en check-in
```

### 3.2 Flujo de Check-In (Entrada)
```mermaid
sequenceDiagram
    participant V as Visitante
    participant R as Recepcionista
    participant API as API Backend
    participant DB as PostgreSQL
    participant C as Carnet Service
    participant P as Parking Service
    participant WH as WhatsApp Worker
    
    V->>R: Presenta código QR / DNI
    R->>API: GET /api/sedes/{id}/visitas/buscar/?codigo=VIS-A1B2
    API->>DB: Buscar visita (RLS por sede)
    API-->>R: Visita encontrada (PRE_REGISTRADO)
    
    alt Vehicular
        R->>API: POST /api/sedes/{id}/visitas/{id}/check-in/ {carnet_id, puesto_id}
        API->>C: Validar carnet DISPONIBLE (lock fila)
        API->>P: Asignar puesto (OCUPADO)
        API->>DB: Visita EN_INSTALACIONES + Carnet ASIGNADO + Estacionamiento OCUPADO
    else Peatonal
        R->>API: POST /api/sedes/{id}/visitas/{id}/check-in/ {carnet_id}
        API->>C: Validar carnet DISPONIBLE
        API->>DB: Visita EN_INSTALACIONES + Carnet ASIGNADO
    end
    
    API->>DB: log_audit(CHECK_IN) + log_audit(CARNET_UPDATE)
    API-->>R: 200 OK {visita, carnet, puesto?}
    R->>V: Entrega carnet físico
```

### 3.3 Flujo de Check-Out (Salida)
```mermaid
sequenceDiagram
    participant V as Visitante
    participant S as Seguridad
    participant API as API Backend
    participant DB as PostgreSQL
    participant C as Carnet Service
    participant P as Parking Service
    participant WH as WhatsApp Worker
    
    V->>S: Entrega carnet en salida
    S->>API: POST /api/sedes/{id}/visitas/{id}/check-out/
    API->>DB: Visita FINALIZADA + Carnet DISPONIBLE
    
    alt Vehicular con puesto asignado
        API->>P: Liberar puesto (LIBERADO)
        API->>DB: Estacionamiento LIBERADO
    end
    
    API->>DB: log_audit(CHECK_OUT) + log_audit(CARNET_UPDATE)
    
    alt Carnet no devuelto
        API->>WH: Programar alerta WhatsApp (CARNET_NO_DEVUELTO)
    end
    
    API-->>S: 200 OK {visita, carnet, alerta?}
```

### 3.4 Flujo de Alertas WhatsApp (Worker Rust - Async)
```mermaid
sequenceDiagram
    participant WH as WhatsApp Worker (Rust)
    participant API as API Backend
    participant DB as PostgreSQL
    participant META as Meta WhatsApp API
    participant V as Visitante
    
    WH->>DB: SELECT alertas WHERE estado=PROGRAMADA AND programada_para <= NOW()
    WH->>META: POST /messages (template + payload)
    
    alt Éxito (2xx)
        API->>DB: UPDATE alerta SET estado=ENVIADA, enviada_en=NOW, meta_message_id=...
    else Fallo (4xx/5xx/timeout)
        API->>DB: UPDATE alerta SET intentos+=1, ultimo_error=...
        alt Intentos < max_intentos
            WH->>DB: Reprogramar (exponential backoff: 5m, 15m, 30m, 1h)
        else
            API->>DB: UPDATE alerta SET estado=FALLIDA, resuelta_en=NOW
        end
    end
```

### 3.5 Flujo de Auditoría (Hash Chain / Inmutabilidad)
```mermaid
sequenceDiagram
    participant API as API Backend
    participant DB as PostgreSQL
    participant LOG as Audit Logger
    
    Note over API: Operación sensible (ej. USER_CREATE)
    API->>DB: SELECT integrity_hash FROM auditoria WHERE sede_id=X ORDER BY timestamp DESC LIMIT 1
    DB-->>API: previous_hash (o '')
    API->>API: Calcular hash = SHA256(prev_hash + JSON_datos_actuales)
    API->>DB: INSERT INTO auditoria (...) VALUES (..., integrity_hash)
    DB-->>API: Auditoría creada con hash
    API->>LOG: Structured log (JSON) con hash
    
    Note over API: Verificación posterior
    API->>DB: SELECT * FROM auditoria WHERE sede_id=X ORDER BY timestamp
    API->>API: Recalcular cadena hashes
    API->>API: Validar integridad (hash actual == hash recalculado)
    alt Integridad OK
        API->>LOG: "Integridad verificada: N registros válidos"
    else Integridad ROTA
        API->>LOG: "ALERTA: Integridad comprometida en registro X"
        API->>ALERT: Alerta seguridad
    end
```

---

## 4. Modelos de Datos - Relaciones Principales

### 4.1 Diagrama Entidad-Relación (Simplificado)

```mermaid
erDiagram
    ORGANIZACION ||--o{ SEDE : tiene
    ORGANIZACION ||--o{ USUARIO : tiene
    ORGANIZACION ||--o{ VISITANTE : tiene
    ORGANIZACION ||--o{ CONFIGURACION : tiene
    
    SEDE ||--o{ DEPARTAMENTO : tiene
    SEDE ||--o{ VISITA : tiene
    SEDE ||--o{ CARNET : tiene
    SEDE ||--o{ ZONA_ESTACIONAMIENTO : tiene
    SEDE ||--o{ ALERTA_WHATSAPP : tiene
    SEDE ||--o{ INCIDENTE : tiene
    SEDE ||--o{ TURNO_GUARDIA : tiene
    SEDE ||--o{ CONFIGURACION_SEDE : tiene
    SEDE ||--o{ DEPARTAMENTO : tiene
    SEDE ||--o{ USUARIO_SEDE : tiene
    
    USUARIO ||--o{ USUARIO_SEDE : tiene
    USUARIO ||--o{ VISITA : crea
    USUARIO ||--o{ TURNO_GUARDIA : tiene
    USUARIO ||--o{ ENTRADA_NOVEDAD : registra
    
    SEDE }|--o{ USUARIO_SEDE : asigna
    SEDE ||--o{ VISITA : tiene
    SEDE ||--o{ CARNET : inventario
    SEDE ||--o{ ALERTA_WHATSAPP : envia
    SEDE ||--o{ INCIDENTE : registra
    SEDE ||--o{ TURNO_GUARDIA : opera
    SEDE ||--o{ ENTRADA_NOVEDAD : registra
    
    VISITANTE ||--o{ VISITA : realiza
    VISITANTE ||--o{ ALERTA_WHATSAPP : recibe
    VISITANTE ||--o{ NOVEDAD : referencia
    
    VISITA }|--|| SEDE : pertenece
    VISITA }|--|| VISITANTE : pertenece
    VISITA }|--|| DEPARTAMENTO : asignada
    VISITA ||--o{ CARNET : usa
    VISITA ||--o{ ESTACIONAMIENTO : usa
    VISITA ||--o{ ALERTA_WHATSAPP : genera
    VISITA ||--o{ INCIDENTE : genera
    VISITA ||--o{ NOVEDAD : referencia
    VISITA ||--o{ RESERVA_PUESTO : reserva
    
    CARNET ||--o{ VISITA : asignado
    CARNET ||--o{ ALERTA_WHATSAPP : referencia
    
    TURNO_GUARDIA ||--o{ ENTRADA_NOVEDAD : contiene
    ENTRADA_NOVEDAD }|--|| VISITA : referencia_opcional
    ENTRADA_NOVEDAD ||--o{ ADJUNTO_NOVEDAD : tiene
    ENTRADA_NOVEDAD }|--|| VEHICULO : referencia
    ENTRADA_NOVEDAD }|--|| ALERTA_WHATSAPP : referencia
    ENTRADA_NOVEDAD }|--|| ENTRADA_NOVEDAD : corrige (fe_erratas)
```

### 4.2 Tablas Principales - Resumen

| Tabla | Descripción | Claves Principales | Índices Clave |
|-------|-------------|-------------------|---------------|
| `organizacion` | Tenant raíz (ej. Hidroven) | `id` (PK) | `rif` (UNIQUE) |
| `sede` | Unidad física de aislamiento | `id` (PK) | `uq_sede_org_codigo` (org + codigo) |
| `usuario` | Usuario del sistema | `id` (PK) | `username` (UNIQUE), `email` (UNIQUE) |
| `usuario_sede` | Rol por sede | `id` (PK) | `uq_usuario_sede` (usuario+sede) |
| `visitante` | Ficha maestra global | `id` (PK) | `uq_visitante_org_dni` (org+dni) |
| `visita` | Registro operativo por sede | `id` (PK) | `codigo_visita` (UNIQUE), índices por sede/estado/fecha |
| `carnet` | Inventario físico por sede | `id` (PK) | `uq_carnet_sede_numero` (sede+numero) |
| `visita` ↔ `carnet` | Asignación 1:1 temporal | - | - |
| `estacionamiento` | Ocupación puesto vehicular | `id` (PK) | Índices por sede/estado/placa |
| `alerta_whatsapp` | Cola notificaciones | `id` (PK) | Índice compuesto (sede, estado, programada_para) |
| `auditoria` | Bitácora inmutable | `id` (PK) | Hash chain, índices por sede/timestamp/acción |
| `turno_guardia` | Folio de turno | `id` (PK) | unique (sede, numero_folio) |
| `entrada_novedad` | Entrada inmutable | `id` (PK) | unique (turno, numero_entrada), hash chain |

---

## 5. Flujo de Request/Response (Middleware Pipeline)

### 5.1 Pipeline de Middlewares (Orden de Ejecución)
```python
MIDDLEWARE = [
    1. PrometheusBeforeMiddleware          # Métricas Prometheus (inicio)
    2. CorsMiddleware                      # CORS headers
    3. SecurityMiddleware                  # Security headers base
    4. SessionMiddleware                   # Sesiones Django
    4. CommonMiddleware                    # Common (URLs, etc.)
    5. CsrfViewMiddleware                  # CSRF protection
    5. AuthenticationMiddleware            # Usuario autenticado
    6. AuditMiddleware                     # Auditoría automática POST/PUT/PATCH/DELETE
    7. RequestIdMiddleware                 # X-Request-Id / Correlation ID
    8. SedeEnforcementMiddleware           # RLS + X-Sede-Id enforcement
    8. MessageMiddleware                   # Messages framework
    8. XFrameOptionsMiddleware             # Clickjacking protection
    9. SecurityHeadersMiddleware           # CSP, Permissions-Policy, etc.
    10. PrometheusAfterMiddleware          # Métricas Prometheus (fin)
```

### 5.2 Flujo de Request con SedeEnforcementMiddleware
```mermaid
flowchart TD
    A[Request Entrante] --> B{Path en exempt_paths?}
    B -->|Sí| C[Next Middleware]
    B -->|No| D[Extraer X-Sede-Id Header]
    D --> E{Usuario autenticado?}
    E -->|No| F[401 Unauthorized]
    E -->|Sí| G{Rol super_admin?}
    G -->|Sí| H{Header X-Sede-Id presente?}
    H -->|Sí| I[Validar UUID + SET LOCAL app.current_sede_id]
    H -->|No| J[400 Bad Request: Sede requerida]
    G -->|No| K{Header X-Sede-Id presente?}
    K -->|Sí| L[Validar UUID + Verificar usuario tiene acceso a sede]
    L -->|Sí| I
    L -->|No| M[403 Forbidden: Sin acceso a sede]
    K -->|No| N{Usuario tiene 1 sola sede?}
    N -->|Sí| O[Auto-asignar sede única]
    N -->|No| J
    I --> C
    O --> C
    J --> C
    M --> C
    C --> N[Response]
```

### 5.3 RLS (Row-Level Security) en PostgreSQL
```sql
-- Política RLS automática vía SET LOCAL app.current_sede_id
CREATE POLICY sede_isolation ON visita
    USING (sede_id = current_setting('app.current_sede_id')::uuid);

-- El middleware ejecuta al inicio de cada request:
SET LOCAL app.current_sede_id = 'uuid-de-la-sede';

-- Todas las consultas filtran automáticamente:
SELECT * FROM visita WHERE ...  -- Solo ve registros de su sede
```

---

## 6. Autenticación y Autorización

### 6.1 JWT Ed25519 Asimétrico
```python
# Claves generadas una sola vez:
# Private Key (firma): 32 bytes = 64 hex chars
# Public Key (verificación): 32 bytes = 64 hex chars

SIMPLE_JWT = {
    'ALGORITHM': 'EdDSA',              # EdDSA (Ed25519)
    'SIGNING_KEY': _signing_key,       # Private key object
    'VERIFYING_KEY': _verifying_key,   # Public key object
    'ACCESS_TOKEN_LIFETIME': 15 min,
    'REFRESH_TOKEN_LIFETIME': 8 hours,
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
}
```

### 6.2 Flujo de Login
```mermaid
sequenceDiagram
    participant C as Cliente
    participant API as API Backend
    participant DB as PostgreSQL
    
    C->>API: POST /api/auth/login/ {username, password}
    API->>DB: Validar credenciales (UserManager)
    DB-->>API: Usuario válido + sedes asignadas
    API->>API: Generar access_token (15min) + refresh_token (8h) EdDSA
    API->>API: Incluir user.sedes_asignadas en payload JWT
    API-->>C: 200 {access, refresh, user: {id, username, rol_global, sedes[]}}
    
    Note over C: Cliente usa access_token en Authorization: Bearer <token>
    Note over C: Header X-Sede-Id requerido para endpoints /api/sedes/{id}/
```

### 6.3 Matriz de Permisos (RBAC por Sede)

| Acción | super_admin | admin_sede | recepcion | seguridad | auditor_local | anfitrion |
|--------|-------------|------------|-----------|-----------|---------------|-----------|
| **Usuarios** ||||||||
| Listar/Crear | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| Ver/Actualizar (own) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Roles (UsuarioSede)** |||||||
| Asignar/Remover | ✅ | ✅ (own sede) | ❌ | ❌ | ❌ | ❌ |
| **Visitantes** |||||||
| Pre-registro | ✅ | ✅ | ✅ | ✅ | ❌ | ✅ |
| Ver/Listar | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| **Visitas** |||||||
| Check-in/out | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ |
| **Carnets** |||||||
| CRUD | ✅ | ✅ | ✅ (read) | ✅ (read) | ❌ | ❌ |
| **Estacionamiento** |||||||
| CRUD | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ |
| **Alertas WhatsApp** |||||||
| Listar/Resolver | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| **Auditoría** |||||||
| Ver/Exportar/Integridad | ✅ | ❌ | ❌ | ❌ | ✅ (local) | ❌ |
| **Configuración Sede** |||||||
| CRUD | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |
| **Departamentos** |||||||
| CRUD | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |
| **Novedades (Libro Guardia)** |||||||
| Crear entrada | ✅ | ✅ | ✅ | ✅ | ✅ (read) | ❌ |
| Cerrar turno / QR | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |

---

## 7. Seguridad y Auditoría

### 7.1 Hash Chain de Auditoría (Inmutabilidad)
```python
# Hash Chain: hash(n) = SHA256(hash(n-1) + JSON(datos_registro_n))
# Verificación: recalcular cadena desde el genesis -> detectar alteraciones

def verify_audit_integrity(sede_id: str, limit: int = 1000) -> dict:
    records = Auditoria.objects.filter(sede_id=sede_id).order_by('-timestamp')[:limit]
    records.reverse()  # Cronológico
    
    previous_hash = ''
    errors = []
    
    for record in records:
        expected = _compute_integrity_hash(record, previous_hash)
        if record.integrity_hash != expected:
            errors.append({
                'audit_id': str(record.id),
                'error': 'HASH_MISMATCH',
                'expected': expected,
                'actual': record.integrity_hash
            })
        previous_hash = record.integrity_hash
    
    return {'valid': len(errors) == 0, 'checked': len(records), 'errors': errors}
```

### 7.2 Headers de Seguridad (SecurityHeadersMiddleware)
```python
# Headers agregados automáticamente:
X-Permitted-Cross-Domain-Policies: none
Cross-Origin-Embedder-Policy: require-corp
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Resource-Policy: same-origin
Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=(), usb=()
Content-Security-Policy: 
    default-src 'self';
    script-src 'self';
    style-src 'self' 'unsafe-inline';
    img-src 'self' data: blob:;
    font-src 'self' data:;
    connect-src 'self';
    frame-ancestors 'none';
    base-uri 'self';
    form-action 'self';
```

### 7.3 Rate Limiting (Throttling)
| Endpoint | Límite | Por |
|----------|--------|-----|
| `/api/auth/login/` | 5/min | IP + usuario |
| `/api/auth/refresh/` | 10/min | Usuario |
| `/api/sedes/{id}/visitas/pre-registro/` | 20/min | IP |
| `/api/sedes/{id}/visitas/{id}/check-in/` | 30/min | Usuario |
| `/api/sedes/{id}/carnets/` | 100/min | Usuario |
| `/api/sedes/{id}/estacionamiento/` | 30/min | Usuario |
| `/api/sedes/{id}/alertas/` | 100/min | Usuario |
| `/api/sedes/{id}/auditoria/export/` | 10/min | Usuario |

---

## 7. Flujos de Datos y APIs Principales

### 8.1 Endpoints Principales por Módulo

| Módulo | Endpoint | Método | Descripción |
|--------|----------|--------|-------------|
| **Auth** | `/api/auth/login/` | POST | Login JWT |
|  | `/api/auth/refresh/` | POST | Refresh token |
|  | `/api/auth/logout/` | POST | Blacklist refresh token |
| **Usuarios** | `GET /api/usuarios/` | GET | Listar usuarios (paginado, filtros) |
|  | `POST /api/usuarios/` | POST | Crear usuario (super_admin) |
|  | `GET /api/usuarios/{id}/` | GET | Detalle usuario |
|  | `PATCH /api/usuarios/{id}/` | PATCH | Actualizar usuario |
|  | `DELETE /api/usuarios/{id}/` | DELETE | Eliminar (super_admin) |
| **Roles (UsuarioSede)** | `GET /api/usuarios/{id}/sedes/` | GET | Roles del usuario |
|  | `POST /api/usuarios/{id}/sedes/` | POST | Asignar rol en sede |
|  | `PATCH /api/usuarios/{id}/sedes/{id}/` | PATCH | Actualizar rol |
|  | `DELETE /api/usuarios/{id}/sedes/{id}/` | DELETE | Remover rol |
| **Visitantes** | `GET /api/sedes/{id}/visitantes/` | GET | Directorio global (paginado, búsqueda) |
|  | `POST /api/sedes/{id}/visitantes/` | POST | Pre-registro |
|  | `GET /api/sedes/{id}/visitantes/{id}/visitas/` | GET | Historial visitas |
| **Visitas** | `GET /api/sedes/{id}/visitas/` | GET | Listar (filtros: estado, tipo, fecha) |
|  | `POST /api/sedes/{id}/visitas/pre-registro/` | POST | Pre-registro |
|  | `POST /api/sedes/{id}/visitas/{id}/check-in/` | POST | Check-in (asigna carnet/puesto) |
|  | `POST /api/sedes/{id}/visitas/{id}/check-out/` | POST | Check-out |
| **Carnets** | `GET /api/sedes/{id}/carnets/` | GET | Listar (filtros: estado, búsqueda) |
|  | `POST /api/sedes/{id}/carnets/` | POST | Crear (individual/lote ?lote=true) |
|  | `PATCH /api/sedes/{id}/carnets/{id}/` | PATCH | Actualizar estado |
|  | `DELETE /api/sedes/{id}/carnets/{id}/` | DELETE | Eliminar (solo DISPONIBLE) |
|  | `GET /api/sedes/{id}/carnets/disponibles/` | GET | Disponibles para check-in |
| **Estacionamiento** | `GET /api/sedes/{id}/estacionamiento/` | GET | Listar (filtros: estado, placa, zona) |
|  | `POST /api/sedes/{id}/estacionamiento/` | POST | Registrar ingreso vehicular |
|  | `PATCH /api/sedes/{id}/estacionamiento/{id}/` | PATCH | Liberar puesto |
| **Alertas WhatsApp** | `GET /api/sedes/{id}/alertas/` | GET | Listar (filtros: estado, solo_activas) |
|  | `GET /api/sedes/{id}/alertas/{id}/` | GET | Detalle alerta |
|  | `PATCH /api/sedes/{id}/alertas/{id}/` | PATCH | Resolver manualmente |
|  | `GET /api/sedes/{id}/alertas/activas/` | GET | Solo activas (dashboard) |
| **Auditoría** | `GET /api/sedes/{id}/auditoria/` | GET | Listar (filtros: acción, entidad, usuario, fechas) |
|  | `GET /api/sedes/{id}/auditoria/{id}/` | GET | Detalle registro |
|  | `GET /api/sedes/{id}/auditoria/export/` | GET | Exportar CSV |
|  | `GET /api/sedes/{id}/auditoria/integridad/` | GET | Verificar integridad hash chain |
| **Incidentes** | `GET /api/sedes/{id}/auditoria/incidentes/` | GET | Listar incidentes |
|  | `POST /api/sedes/{id}/auditoria/incidentes/` | POST | Crear incidente (seguridad) |
|  | `PATCH /api/sedes/{id}/auditoria/incidentes/{id}/` | PATCH | Actualizar severidad/descripción |
| **Novedades (Libro Guardia)** | `GET /api/sedes/{id}/novedades/turnos/` | GET | Listar turnos |
|  | `POST /api/sedes/{id}/novedades/turnos/` | POST | Crear turno |
|  | `GET /api/sedes/{id}/novedades/turnos/{id}/` | GET | Detalle turno + entradas |
|  | `POST /api/sedes/{id}/novedades/entradas/` | POST | Crear entrada |
|  | `GET /api/sedes/{id}/novedades/entradas/` | GET | Listar entradas (filtros) |
|  | `GET /api/sedes/{id}/novedades/validate/{folio}/` | GET | Validar QR/folio |
| **Configuración** | `GET /api/sedes/{id}/config/` | GET | Listar configs |
|  | `POST /api/sedes/{id}/config/` | POST | Crear config |
|  | `PATCH /api/sedes/{id}/config/{id}/` | PATCH | Actualizar config |
| **Departamentos** | `GET /api/sedes/{id}/departamentos/` | GET | Listar |
| | `POST /api/sedes/{id}/departamentos/` | POST | Crear |
| | `PATCH /api/sedes/{id}/departamentos/{id}/` | PATCH | Actualizar |
| | `DELETE /api/sedes/{id}/departamentos/{id}/` | DELETE | Desactivar |

---

## 9. Configuración de Despliegue (Docker)

### 9.1 docker-compose.full.yml (Producción)
```yaml
services:
  postgres:          # PostgreSQL 16 + pg_stat_statements + RLS
  redis:             # Redis 7.2 + password + maxmemory 256mb
  backend:           # Django + Gunicorn (3 workers, 2 threads)
  celery_worker:     # Celery worker (concurrency 4)
  celery_beat:       # Celery beat (DatabaseScheduler)
  frontend:          # Nginx + React build (producción)
  nginx:             # Reverse proxy + SSL + Rate limiting
  # rust-alertas:    # (Opcional) Worker Rust para WhatsApp
```

### 9.2 Variables de Entorno Críticas (.env)
```bash
# Django
DEBUG=False
DJANGO_SECRET_KEY=<50+ chars>
ALLOWED_HOSTS=scgv.example.com,api.scgv.example.com

# JWT Ed25519 (generar una vez)
JWT_PRIVATE_KEY_HEX=<64 hex chars>
JWT_PUBLIC_KEY_HEX=<64 hex chars>

# Database
POSTGRES_DB=scgv_db
POSTGRES_USER=scgv_admin
POSTGRES_PASSWORD=<strong-password>

# Redis
REDIS_PASSWORD=<strong-password>

# JWT
JWT_ACCESS_LIFETIME_MINUTES=15
JWT_REFRESH_LIFETIME_HOURS=8

# CORS
CORS_ALLOWED_ORIGINS=https://scgv.example.com,https://app.scgv.example.com

# Fotos
FOTOS_ENCRYPTION_KEY=<64 hex chars AES-256>

# SMTP (opcional)
EMAIL_HOST=smtp.example.com
EMAIL_PORT=587
EMAIL_HOST_USER=alerts@scgv.example.com
EMAIL_HOST_PASSWORD=<password>
EMAIL_USE_TLS=True
```

---

## 10. Monitoreo y Observabilidad

### 10.1 Métricas Prometheus (django-prometheus)
- `django_http_requests_total` - Requests por endpoint/método/status
- `django_http_request_duration_seconds` - Latencia percentiles
- `django_db_connections` - Conexiones DB activas
- `celery_tasks_total` - Tasks ejecutadas/fallidas
- `celery_worker_heartbeat` - Heartbeat workers

### 10.2 Health Checks
```bash
# Simple (load balancer)
GET /api/health/ -> {"status": "healthy", "service": "scgv-backend", "database": "healthy"}

# Completo (dependencias)
GET /api/health/full/ -> {
  "status": "healthy",
  "checks": {
    "database": {"status": "healthy", "latency_ms": 2},
    "redis": {"status": "healthy", "latency_ms": 1},
    "celery_worker": {"status": "healthy", "workers": 3},
    "celery_beat": {"status": "healthy"},
    "disk_space": {"status": "healthy", "free_gb": 45}
  }
}
```

### 10.3 Logging Estructurado (JSON)
```json
{
  "timestamp": "2026-11-29T10:30:00.123Z",
  "level": "INFO",
  "logger": "scgv.access",
  "message": "POST /api/sedes/.../visitas/123/check-in/ - 200 - 45.23ms",
  "request_id": "abc123-def456",
  "user_id": "uuid-usuario",
  "sede_id": "uuid-sede",
  "method": "POST",
  "path": "/api/sedes/.../visitas/123/check-in/",
  "status_code": 200,
  "duration_ms": 45.23,
  "user_agent": "Mozilla/5.0..."
}
```

---

## 11. Resumen de Capacidades Clave

| Capacidad | Estado | Detalle |
|-----------|--------|---------|
| **Multi-Tenant RLS** | ✅ | Row-Level Security automático por `X-Sede-Id` |
| **JWT Ed25519** | ✅ | Firma asimétrica, rotación refresh tokens |
| **RLS Automático** | ✅ | `SedeEnforcementMiddleware` + `SET LOCAL app.current_sede_id` |
| **Auditoría Inmutable** | ✅ | Hash chain SHA-256, verificación integridad |
| **Fotos Cifradas** | ✅ | AES-256-GCM + hash integridad SHA-256 |
| **Alertas WhatsApp** | ✅ | Cola persistente, reintentos exponenciales, templates Meta |
| **Carnets Físicos** | ✅ | Inventario + check-in/out atómico + alertas retención |
| **Estacionamiento** | ✅ | Puestos + reservas + liberación automática |
| **Libro Novedades** | ✅ | Turnos + entradas inmutables + hash chain + QR + Fe Erratas |
| **Auditoría Forense** | ✅ | Hash chain SHA-256, verificación integridad, export CSV |
| **RLS Automático** | ✅ | Middleware + `SET LOCAL app.current_sede_id` |
| **RBAC Multi-Sede** | ✅ | Roles globales + roles por sede (`UsuarioSede`) |
| **CSP + Security Headers** | ✅ | Middleware dedicado |
| **Rate Limiting** | ✅ | Por endpoint/IP/usuario (Redis) |
| **Observabilidad** | ✅ | Prometheus + Structured JSON Logging + Health Checks |
| **White-label Branding** | ✅ | Tema por organización + override por sede + cache Redis |

---

## 12. Próximos Pasos / Pendientes

| Área | Pendiente | Prioridad |
|------|-----------|-----------|
| **Rust Alertas Worker** | Implementar worker Rust para envío WhatsApp (performance) | Media |
| **Frontend Usuarios/Roles** | Completar páginas de gestión usuarios/roles en React | Alta |
| **Frontend Config/Departamentos** | Páginas de configuración sede/departamentos | Media |
| **Frontend Estacionamiento** | Mapa interactivo (SVG/Canvas) | Media |
| **Frontend Novedades** | QR validation pública + PDF certificado | Alta |
| **Tests E2E** | Playwright/Cypress E2E critical paths | Alta |
| **Load Testing** | Locust/k6 para 1000+ concurrent users | Media |
| **Backup/Restore** | Scripts automatizados + pruebas restore | Alta |
| **Disaster Recovery** | Runbook + RTO/RPO definidos | Alta |

---

*Documento generado automáticamente basado en análisis de código fuente - SCGV v2.0*
*Última actualización: 2026-11-29*