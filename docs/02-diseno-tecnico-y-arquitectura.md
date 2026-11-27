# 🏛️ Diseño Técnico y Arquitectura de Software
## Sistema de Control y Gestión de Visitantes (SCGV)
**Versión:** 2.0  
**Stack Principal:** Django 5 (DRF) · React 18 (Vite + TypeScript) · Rust (Tokio) · PostgreSQL 16 · Redis 7 · Nginx  

---

## 1. Visión General de la Arquitectura (Modelo C4)

### 1.1. Diagrama de Contenedores (C4 Nivel 2)

```mermaid
flowchart TD
    subgraph Clientes["Clientes & Dispositivos"]
        WebDesktop["Browser Recepción / Admin\n(Desktop)"]
        WebTablet["Tablet Recepción / Garita\n(Touch + Cámara)"]
    end

    subgraph Perimetro["Perímetro & Proxy Inverso"]
        Nginx["Nginx Reverse Proxy\n(TLS 1.3 Termination, HSTS, Rate Limit)"]
    end

    subgraph NucleoBackend["Backend & Servicios"]
        DRF["API Django REST Framework (Python 3.12)\n- SedeMiddleware\n- SedeScopedManager\n- JWT Auth & RBAC"]
        RustWorker["Motor de Alertas (Rust + Tokio)\n- Consumidor ZSET Redis\n- Multi-cuenta WhatsApp\n- Backoff Exponencial"]
    end

    subgraph Persistencia["Capa de Datos y Estado"]
        PG[("PostgreSQL 16\n- RLS (Row-Level Security)\n- Schemas & Constraints\n- Índices B-Tree / GIN")]
        RedisCache[("Redis 7.2\n- Colas ZSET\n- Caché por Sede\n- JWT Blacklist")]
        EncryptedStorage[("Storage Local / S3 Cifrado\n- Fotos AES-256-GCM\n- Deduplicación")]
    end

    subgraph Externo["Servicios Externos"]
        MetaAPI["Meta WhatsApp Business API\n(Cloud API / On-Premise)"]
    end

    WebDesktop -->|HTTPS / WSS| Nginx
    WebTablet -->|HTTPS / WSS| Nginx
    Nginx -->|Proxy HTTP /api| DRF
    Nginx -->|Static Assets| WebDesktop
    DRF -->|SQL con SET LOCAL app.current_sede_id| PG
    DRF -->|Enqueue / Cache / Blacklist| RedisCache
    DRF -->|Stream Cifrado AES-GCM| EncryptedStorage
    RustWorker -->|Lectura ZSET & Pop| RedisCache
    RustWorker -->|Verificación de Estado / Token| DRF
    RustWorker -->|Despacho HTTPS| MetaAPI
```

---

## 2. Modelo de Tenancy y Aislamiento Multi-Sede

### 2.1. Estrategia de Tenancy Jerárquico de 3 Niveles
El sistema adopta un modelo de **Base de Datos Compartida con Discriminador (`sede_id`) y Aislamiento de Doble Capa**:
1. **Nivel 1 (Organización):** Tenant raíz (`Organizacion`). Representa a la institución titular (ej. Hidroven). Contiene las entidades globales que trascienden sedes físicas (identidad ciudadana del `Visitante` y catálogo global de `Usuario`).
2. **Nivel 2 (Sede Operativa):** Tenant operativo y unidad estricta de aislamiento (`Sede`). Cada sede física opera como un recinto cerrado independiente.
3. **Nivel 3 (Departamento):** Sub-unidad organizativa dentro de una sede (`Departamento`).

### 2.2. Aislamiento en Capa de Aplicación (Django Middleware & Manager)
* **Inyección de Contexto:** Cada request HTTP entrante debe portar la cabecera `X-Sede-Id: <uuid>`.
* **Validación Categórica:** El middleware verifica que el usuario autenticado posea un registro activo en `UsuarioSede` para dicho `sede_id` (o rol `super_admin`).
* **Scoped QuerySet:** Todos los modelos operativos heredan de `SedeModelBase`, cuyo manager predeterminado (`objects`) filtra automáticamente `WHERE sede_id = request.sede_id`.
* **Manager sin Filtro:** Únicamente vistas declaradas con permisos especiales de consolidación acceden a `all_objects` (supervisado por auditoría).

### 2.3. Aislamiento en Capa de Persistencia (PostgreSQL Row-Level Security)
Como defensa en profundidad ante vulnerabilidades en código Django (ej. consultas raw, orm bypass, bugs en joins), PostgreSQL aplica RLS nativo en cada tabla operativa:

```sql
-- Habilitación forzosa de RLS
ALTER TABLE visita ENABLE ROW LEVEL SECURITY;
ALTER TABLE carnet ENABLE ROW LEVEL SECURITY;
ALTER TABLE estacionamiento ENABLE ROW LEVEL SECURITY;
ALTER TABLE incidente ENABLE ROW LEVEL SECURITY;
ALTER TABLE configuracion_sede ENABLE ROW LEVEL SECURITY;
ALTER TABLE auditoria ENABLE ROW LEVEL SECURITY;

-- Forzar RLS incluso si el dueño de la tabla ejecuta queries (evita descuidos de migrations)
ALTER TABLE visita FORCE ROW LEVEL SECURITY;

-- Política de aislamiento de lectura y escritura por variable de sesión
CREATE POLICY isolacion_visita_por_sede ON visita
    FOR ALL
    USING (sede_id = NULLIF(current_setting('app.current_sede_id', true), '')::uuid)
    WITH CHECK (sede_id = NULLIF(current_setting('app.current_sede_id', true), '')::uuid);
```

#### Flujo de Sesión Transaccional:
En cada conexión transaccional manejada por el backend:
1. El middleware abre la transacción y ejecuta inmediatamente:
   ```sql
   SET LOCAL app.current_sede_id = 'd3b07384-d113-4f44-9029-dc6e64433100';
   ```
2. Cualquier query que no cumpla la condición es filtrada silenciosamente o rechazada por violación de check constraint.
3. Si un script o atacante intenta consultar `SELECT * FROM visita`, la base de datos solo devolverá las filas de la sede activa fijada en la transacción.

---

## 3. Modelo de Datos Detallado (Esquema Relacional)

```mermaid
erDiagram
    Organizacion ||--o{ Sede : "posee"
    Organizacion ||--o{ Usuario : "emplea"
    Organizacion ||--o{ Visitante : "registra centralmente"
    Sede ||--o{ Departamento : "alberga"
    Sede ||--o{ UsuarioSede : "asigna permisos"
    Usuario ||--o{ UsuarioSede : "participa"
    Sede ||--o{ Carnet : "inventaría"
    Sede ||--o{ Visita : "controla"
    Visitante ||--o{ Visita : "realiza"
    Departamento ||--o{ Visita : "recibe"
    Visita ||--o| Carnet : "asigna (1 a 1)"
    Visita ||--o| Estacionamiento : "ocupa"
    Visita ||--o{ AlertaWhatsApp : "dispara"
    Visita ||--o{ Incidente : "registra"
    Sede ||--o{ ConfiguracionSede : "parametriza"
    Sede ||--o{ Auditoria : "traza"
```

### 3.1. Diccionario de Datos DDL (PostgreSQL 16)

```sql
-- Habilitar extensión UUID
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. Organización (Tenant Raíz)
CREATE TABLE organizacion (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    nombre VARCHAR(150) NOT NULL,
    rif VARCHAR(20) NOT NULL UNIQUE,
    activa BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 2. Sede (Tenant Operativo)
CREATE TABLE sede (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organizacion_id UUID NOT NULL REFERENCES organizacion(id) ON DELETE RESTRICT,
    codigo VARCHAR(10) NOT NULL,
    nombre VARCHAR(120) NOT NULL,
    direccion TEXT NOT NULL,
    ciudad VARCHAR(80) NOT NULL,
    estado VARCHAR(80) NOT NULL,
    timezone VARCHAR(50) NOT NULL DEFAULT 'America/Caracas',
    activa BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_sede_org_codigo UNIQUE (organizacion_id, codigo)
);

-- 3. Departamento (Catálogo específico de sede)
CREATE TABLE departamento (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    sede_id UUID NOT NULL REFERENCES sede(id) ON DELETE CASCADE,
    codigo VARCHAR(20) NOT NULL,
    nombre VARCHAR(100) NOT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT uq_dep_sede_codigo UNIQUE (sede_id, codigo)
);

-- 4. Usuario y Permisos Multi-Sede
CREATE TABLE usuario (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organizacion_id UUID NOT NULL REFERENCES organizacion(id) ON DELETE RESTRICT,
    username VARCHAR(50) NOT NULL UNIQUE,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    rol_global VARCHAR(20) NOT NULL DEFAULT 'por_sede' CHECK (rol_global IN ('super_admin', 'auditor_global', 'por_sede')),
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE usuario_sede (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    usuario_id UUID NOT NULL REFERENCES usuario(id) ON DELETE CASCADE,
    sede_id UUID NOT NULL REFERENCES sede(id) ON DELETE CASCADE,
    rol VARCHAR(20) NOT NULL CHECK (rol IN ('admin_sede', 'recepcion', 'seguridad', 'auditor_local', 'anfitrion')),
    CONSTRAINT uq_usuario_sede UNIQUE (usuario_id, sede_id)
);

-- 5. Ficha Maestra de Visitante (Global Org)
CREATE TABLE visitante (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organizacion_id UUID NOT NULL REFERENCES organizacion(id) ON DELETE RESTRICT,
    tipo_documento VARCHAR(2) NOT NULL DEFAULT 'V' CHECK (tipo_documento IN ('V', 'E', 'J', 'G', 'P')),
    dni VARCHAR(25) NOT NULL,
    nombre_completo VARCHAR(150) NOT NULL,
    telefono_e164 VARCHAR(25) NOT NULL,
    foto_storage_path VARCHAR(255),
    foto_hash_sha256 VARCHAR(64),
    foto_actualizada_en TIMESTAMPTZ,
    consentimiento_datos BOOLEAN NOT NULL DEFAULT FALSE,
    consentimiento_fecha TIMESTAMPTZ,
    consentimiento_ip INET,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_visitante_org_dni UNIQUE (organizacion_id, dni)
);

-- 6. Carnet Físico (Inventario por Sede)
CREATE TABLE carnet (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    sede_id UUID NOT NULL REFERENCES sede(id) ON DELETE CASCADE,
    numero VARCHAR(20) NOT NULL,
    estado VARCHAR(20) NOT NULL DEFAULT 'DISPONIBLE' 
        CHECK (estado IN ('DISPONIBLE', 'ASIGNADO', 'EXTRAVIADO', 'DAÑADO', 'RETENIDO')),
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_carnet_sede_numero UNIQUE (sede_id, numero)
);

-- 7. Registro de Visita (Operativa Sede)
CREATE TABLE visita (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    sede_id UUID NOT NULL REFERENCES sede(id) ON DELETE RESTRICT,
    codigo_visita VARCHAR(12) NOT NULL UNIQUE,
    visitante_id UUID NOT NULL REFERENCES visitante(id) ON DELETE RESTRICT,
    departamento_id UUID NOT NULL REFERENCES departamento(id) ON DELETE RESTRICT,
    anfitrion_nombre VARCHAR(120) NOT NULL,
    fecha_cita DATE NOT NULL,
    hora_cita_estimada TIME,
    hora_entrada TIMESTAMPTZ,
    hora_salida TIMESTAMPTZ,
    estado VARCHAR(20) NOT NULL DEFAULT 'PRE_REGISTRADO' 
        CHECK (estado IN ('PRE_REGISTRADO', 'EN_INSTALACIONES', 'FINALIZADA', 'CANCELADA', 'EXPIRADA')),
    tipo_ingreso VARCHAR(15) NOT NULL DEFAULT 'PEATONAL' CHECK (tipo_ingreso IN ('PEATONAL', 'VEHICULAR', 'ACOMPAÑADO')),
    numero_acompanantes INT NOT NULL DEFAULT 0,
    carnet_id UUID REFERENCES carnet(id) ON DELETE RESTRICT,
    hora_asignacion_carnet TIMESTAMPTZ,
    hora_devolucion_carnet TIMESTAMPTZ,
    observaciones_recepcion TEXT,
    observaciones_seguridad TEXT,
    creado_por_usuario_id UUID REFERENCES usuario(id),
    cerrado_por_usuario_id UUID REFERENCES usuario(id),
    creado_en TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 8. Estacionamiento / Control Vehicular
CREATE TABLE estacionamiento (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    sede_id UUID NOT NULL REFERENCES sede(id) ON DELETE CASCADE,
    visita_id UUID NOT NULL UNIQUE REFERENCES visita(id) ON DELETE CASCADE,
    placa VARCHAR(20) NOT NULL,
    marca_modelo VARCHAR(80),
    color VARCHAR(40),
    zona VARCHAR(40) NOT NULL,
    nivel VARCHAR(20),
    plaza_numero VARCHAR(20) NOT NULL,
    hora_ingreso TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    hora_liberacion TIMESTAMPTZ,
    estado VARCHAR(15) NOT NULL DEFAULT 'OCUPADO' CHECK (estado IN ('OCUPADO', 'LIBERADO'))
);

-- 9. Alertas WhatsApp
CREATE TABLE alerta_whatsapp (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    sede_id UUID NOT NULL REFERENCES sede(id) ON DELETE CASCADE,
    visita_id UUID NOT NULL REFERENCES visita(id) ON DELETE CASCADE,
    carnet_id UUID NOT NULL REFERENCES carnet(id) ON DELETE RESTRICT,
    telefono_destino VARCHAR(25) NOT NULL,
    plantilla_nombre VARCHAR(80) NOT NULL,
    payload_json JSONB NOT NULL,
    estado VARCHAR(20) NOT NULL DEFAULT 'PROGRAMADA' 
        CHECK (estado IN ('PROGRAMADA', 'ENVIADA', 'FALLIDA', 'RESUELTA_MANUAL', 'CANCELADA')),
    intentos INT NOT NULL DEFAULT 0,
    max_intentos INT NOT NULL DEFAULT 3,
    meta_message_id VARCHAR(100),
    ultimo_error TEXT,
    programada_para TIMESTAMPTZ NOT NULL,
    enviada_en TIMESTAMPTZ,
    resuelta_en TIMESTAMPTZ,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 10. Bitácora de Auditoría Forense (Inmutable)
CREATE TABLE auditoria (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    sede_id UUID REFERENCES sede(id) ON DELETE SET NULL,
    usuario_id UUID REFERENCES usuario(id) ON DELETE SET NULL,
    username VARCHAR(50),
    rol VARCHAR(30),
    accion VARCHAR(50) NOT NULL, -- EJ: LOGIN_SUCCESS, CHECKIN, FOTO_VIEW, CARNET_EXTR, EXPORT_CSV
    entidad VARCHAR(50) NOT NULL,
    entidad_id VARCHAR(100),
    ip_origen INET NOT NULL,
    user_agent TEXT,
    datos_anteriores JSONB,
    datos_nuevos JSONB,
    timestamp TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 11. Configuración de Sede
CREATE TABLE configuracion_sede (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    sede_id UUID NOT NULL REFERENCES sede(id) ON DELETE CASCADE,
    clave VARCHAR(60) NOT NULL,
    valor JSONB NOT NULL,
    descripcion TEXT,
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_config_sede_clave UNIQUE (sede_id, clave)
);
```

### 3.2. Índices de Alto Rendimiento

```sql
-- Optimización de búsquedas operativas por sede
CREATE INDEX idx_visita_sede_estado ON visita (sede_id, estado);
CREATE INDEX idx_visita_sede_fecha ON visita (sede_id, fecha_cita DESC);
CREATE INDEX idx_visita_visitante ON visita (visitante_id);
CREATE INDEX idx_carnet_sede_estado ON carnet (sede_id, estado) WHERE estado = 'DISPONIBLE';
CREATE INDEX idx_alerta_programada ON alerta_whatsapp (sede_id, estado, programada_para) WHERE estado = 'PROGRAMADA';
CREATE INDEX idx_auditoria_sede_time ON auditoria (sede_id, timestamp DESC);
CREATE INDEX idx_visitante_dni ON visitante (organizacion_id, dni);
CREATE INDEX idx_visitante_telefono ON visitante (telefono_e164);
```

---

## 4. Microservicio Rust de Alertas (`rust-alertas`)

### 4.1. Arquitectura y Modelo de Concurrencia
El microservicio es un worker asíncrono construido sobre `tokio` y `redis-rs`. Diseñado para ejecución sin estado (stateless) y alta resiliencia.

```
┌────────────────────────────────────────────────────────────────────────┐
│                        rust-alertas (Daemon)                           │
│                                                                        │
│  ┌──────────────────┐     Polling ZSET       ┌──────────────────────┐  │
│  │ Tokio Scheduler  │───────────────────────►│  Redis ZRANGEBYSCORE │  │
│  │ (Tick cada 5s)   │                        │  score <= now()      │  │
│  └────────┬─────────┘                        └──────────┬───────────┘  │
│           │                                             │              │
│           │ Dispara Worker                              │ Lista IDs    │
│           ▼                                             ▼              │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │                    Worker Pool Asíncrono                         │  │
│  │                                                                  │  │
│  │  1. Pop atómico de la cola (Lua Script en Redis)                 │  │
│  │  2. Verificar estado en caché / API Django (¿Carnet devuelto?)   │  │
│  │  3. Consultar configuración WhatsApp de la sede (Phone ID/Token) │  │
│  │  4. Invocar Meta WhatsApp API (reqwest connection pool)          │  │
│  │  5. Si 200 OK -> Marcar ENVIADA en Django y Redis                │  │
│  │  6. Si Error 429/5xx -> Re-agendar en ZSET con Backoff           │  │
│  │  7. Si Error 400 (Token inválido/Teléfono erróneo) -> Incident   │  │
│  └──────────────────────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────────┘
```

### 4.2. Estrategia de Colas en Redis
* `alertas:{sede_id}:programadas` (`ZSET`): Score = Timestamp UNIX de disparo. Los eventos se registran cuando el visitante hace check-in o supera la hora pactada.
* `alertas:{sede_id}:en_proceso` (`SET`): IDs de alertas tomadas por un worker activo para evitar duplicación.
* `alertas:{sede_id}:resueltas` (`SET`): IDs marcados en Django como resueltos físicamente. Antes del envío, Rust consulta este SET; si existe, aborta el envío.

### 4.3. Algoritmo de Backoff Exponencial y Reintentos
```rust
// Cálculo del retardo según el número de intento
pub fn calcular_proximo_reintento(intento_actual: u32) -> Option<Duration> {
    match intento_actual {
        1 => Some(Duration::from_secs(5 * 60)),   // 5 minutos
        2 => Some(Duration::from_secs(15 * 60)),  // 15 minutos
        3 => Some(Duration::from_secs(60 * 60)),  // 60 minutos
        _ => None, // Límite superado: se cancela y se notifica al administrador de sede
    }
}
```

---

## 5. Arquitectura del Frontend (React 18 + TypeScript)

### 5.1. Árbol de Módulos y Enrutamiento Protegido
```
frontend/src/
├── app/
│   ├── App.tsx
│   ├── routes.tsx               # Control de rutas con Guards por rol y sede
│   └── store/                  # Estado global liviano (Zustand)
├── features/
│   ├── auth/                   # Login, Refresh, Selección de Sede
│   ├── recepcion/              # Pre-registro, Check-in, Kiosco, Captura Foto
│   ├── checkout/               # Devolución de carnet, Cierre vehicular
│   ├── seguridad/              # Monitor en vivo, Incidentes, Alertas
│   ├── admin-sede/             # Usuarios locales, Carnets, Parámetros
│   └── organizacion/           # Sedes, Consolidado global (SuperAdmin)
├── components/
│   ├── ui/                     # Botones (≥48px), Inputs, Modales de confirmación
│   ├── camera/                 # Componente Webcam (getUserMedia + Canvas)
│   └── layouts/                # Header con Selector de Sede + Menú lateral
├── services/
│   ├── api.client.ts           # Axios configurado con Interceptor X-Sede-Id y Refresh JWT
│   └── websocket.client.ts     # Notificaciones en tiempo real para seguridad
└── contexts/
    ├── AuthContext.tsx
    └── SedeContext.tsx         # Contexto de sede activa y sincronización localStorage
```

### 5.2. Subsistema de Captura de Fotografía Facial (Webcam y Tablet)

El sistema soporta captura fotográfica directa en **mostradores con webcam USB (Desktop)** y en **tabletas con cámara integrada (frontal y trasera)**, eliminando la necesidad de software intermedio o plugins externos.

```mermaid
stateDiagram-v2
    [*] --> ChequeoDispositivos: Inicializar componente
    ChequeoDispositivos --> PermisoDenegado: Error / Bloqueo
    ChequeoDispositivos --> EnumerateDevices: navigator.mediaDevices.getUserMedia()
    EnumerateDevices --> SeleccionCamara: Listar cámaras disponibles (Front/Back)
    SeleccionCamara --> StreamingVideo: Conectar stream a <video autoplay muted>
    StreamingVideo --> CongelarFotograma: Click en "Capturar Foto"
    CongelarFotograma --> ProcesamientoCanvas: Renderizar en <canvas> oculto
    ProcesamientoCanvas --> CompresionCliente: Recorte centrado + WebP (Q=0.85)
    CompresionCliente --> PreviewConfirmacion: Mostrar preview al recepcionista
    PreviewConfirmacion --> StreamingVideo: "Reintentar Foto"
    PreviewConfirmacion --> UploadMultipart: "Aceptar y Guardar"
    PermisoDenegado --> FallbackInput: Activar <input type="file" capture="user">
```

#### 5.2.1. Gestión de Dispositivos de Captura y Orientación en Tabletas
1. **Detección Dinámica de Cámaras (`navigator.mediaDevices.enumerateDevices`):**
   * El sistema detecta todos los dispositivos de entrada de video (`kind === 'videoinput'`).
   * Si el dispositivo reporta múltiples cámaras (ej. tablet con cámara frontal y trasera), se provee un botón flotante para **conmutar entre cámaras** (`facingMode: 'user'` para selfie/visitante frente a tablet fija, o `facingMode: { exact: 'environment' }` si el recepcionista sostiene la tablet apuntando al visitante).
2. **Restricciones de Captura (MediaTrackConstraints):**
   ```typescript
   const constraints: MediaStreamConstraints = {
     video: {
       width: { ideal: 1280, min: 640 },
       height: { ideal: 720, min: 480 },
       facingMode: isFrontCamera ? 'user' : 'environment',
       aspectRatio: { ideal: 4 / 3 } // Proporción áurea para retratos
     },
     audio: false
   };
   ```
3. **Manejo de Permisos y HTTPS Obligatorio:**
   * La API `getUserMedia` solo se expone en contextos seguros (`https://` o `localhost` en desarrollo). En producción, Nginx fuerza HTTPS para que el navegador no bloquee el acceso a hardware.
4. **Procesamiento y Compresión en el Cliente (Navegador):**
   * El fotograma capturado se dibuja en un elemento `<canvas>` temporal de 640x480 píxeles.
   * Se convierte a `Blob` con formato `image/webp` (calidad 0.82), reduciendo el peso de la imagen de ~4 MB a solo **40 - 75 KB** antes de iniciar la transmisión por red. Esto optimiza dramáticamente el ancho de banda en sedes con conexiones inestables.
5. **Fallback de Emergencia (Resiliencia de Hardware):**
   * Si el navegador bloquea la cámara por políticas de privacidad o el hardware está ocupado por otra aplicación, la UI conmuta de inmediato a un botón `<input type="file" accept="image/*" capture="user">`, permitiendo capturar la foto usando la app de cámara nativa del sistema operativo de la tablet.

---

## 6. Especificación de la API REST (Contratos Clave)

### 6.1. Convenciones Globales
* Todas las respuestas siguen la estructura estándar:
  ```json
  {
    "data": {},
    "meta": { "request_id": "c1f7b8...", "timestamp": "2026-11-27T17:00:00Z" }
  }
  ```
* En caso de error:
  ```json
  {
    "error": {
      "code": "BAD_REQUEST",
      "message": "Descripción clara del error",
      "details": []
    }
  }
  ```

### 6.2. Endpoints Operativos Principales

| Método | Endpoint | Cabeceras | Payload de Entrada | Respuesta Exitosa |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/login` | Ninguna | `{ "username": "...", "password": "..." }` | `200 OK` + JWT, `sedes`: `[{ id, nombre, rol }]` |
| `POST` | `/api/sedes/{sede_id}/visitas/pre-registro/` | `Authorization`, `X-Sede-Id` | `{ "dni": "V-12345678", "nombre": "Juan Pérez", "telefono": "+584121234567", "departamento_id": "...", "anfitrion": "...", "fecha_cita": "2026-11-28", "hora_estimada": "10:00", "consentimiento": true }` | `201 Created` + `{ "codigo_visita": "VIS-AB92K1", "id": "..." }` |
| `GET` | `/api/sedes/{sede_id}/visitas/buscar/` | `Authorization`, `X-Sede-Id` | Query params: `?dni=V-12345678` o `?codigo=VIS-AB92K1` | `200 OK` + Datos de la visita y visitante |
| `POST` | `/api/sedes/{sede_id}/visitas/{id}/check-in/` | `Authorization`, `X-Sede-Id`, `Content-Type: multipart/form-data` | `foto` (Blob/File), `carnet_id`: UUID, `tipo_ingreso`: `PEATONAL|VEHICULAR`, `vehiculo_placa` (opc), `plaza` (opc) | `200 OK` + Estado cambiado a `EN_INSTALACIONES`, Carnet cambiado a `ASIGNADO` |
| `POST` | `/api/sedes/{sede_id}/visitas/{id}/check-out/` | `Authorization`, `X-Sede-Id` | `{ "estado_carnet": "DEVUELTO|EXTRAVIADO|DAÑADO", "observaciones": "..." }` | `200 OK` + Carnet liberado o reportado, visita cerrada |
| `GET` | `/api/sedes/{sede_id}/seguridad/en-instalaciones/` | `Authorization`, `X-Sede-Id` | Filtros: `?tipo=ALL|VEHICULAR` | `200 OK` + Array de visitas activas con tiempo transcurrido y carnet |
| `GET` | `/api/sedes/{sede_id}/visitantes/{id}/foto/` | `Authorization`, `X-Sede-Id` | Ninguno (Verificación RBAC estricta) | `200 OK` + Stream de imagen descifrada (`image/webp`) |

---

## 7. Estrategia Completa de Dockerización y Orquestación

Toda la plataforma está diseñada para ser empaquetada, desplegada y ejecutada de forma **100% contenerizada**, sin dependencias directas instaladas en el sistema operativo anfitrión más allá del runtime de Docker (`Docker Engine >= 24.0` y `Docker Compose >= 2.20`).

```mermaid
graph TD
    subgraph RedExterna["Red Pública / DMZ"]
        Cliente["Navegador Web / Tablet"]
    end

    subgraph HostDocker["Host Docker (Red Aislada: scgv_internal)"]
        NginxProxy["nginx (Reverse Proxy TLS)\nPuertos: 80, 443"]
        FrontendService["frontend (React Nginx Runtime)\nPuerto interno: 80"]
        BackendService["backend (Django Gunicorn)\nPuerto interno: 8000"]
        RustService["rust-alertas (Worker Daemon)\nBackground Tokio"]
        PostgresDB[("postgres (PostgreSQL 16)\nPuerto interno: 5432\nVolumen: pg_data")]
        RedisQueue[("redis (Redis 7.2 Alpine)\nPuerto interno: 6379\nVolumen: redis_data")]
        FotoVolume[("Volumen Cifrado\n/data/scgv/fotos")]
    end

    Cliente -->|443 HTTPS| NginxProxy
    NginxProxy -->|Static / SPA| FrontendService
    NginxProxy -->|/api/*| BackendService
    BackendService --> PostgresDB
    BackendService --> RedisQueue
    BackendService --> FotoVolume
    RustService --> RedisQueue
    RustService --> BackendService
```

### 7.1. Topología de Contenedores y Roles

| Contenedor / Servicio | Imagen Base | Usuario de Ejecución | Volúmenes Montados | Salud / Healthcheck |
| :--- | :--- | :--- | :--- | :--- |
| **`postgres`** | `postgres:16-alpine` | `postgres` (UID 70) | `pg_data:/var/lib/postgresql/data`<br>`./docker/postgres:/docker-entrypoint-initdb.d:ro` | `pg_isready -U postgres` |
| **`redis`** | `redis:7.2-alpine` | `redis` (UID 999) | `redis_data:/data` | `redis-cli ping` |
| **`backend`** | Multi-stage `python:3.12-slim` | `django` (No root UID 10001) | `fotos_cifradas:/app/media/fotos`<br>`static_volume:/app/staticfiles` | `curl -f http://localhost:8000/api/health/` |
| **`frontend`** | Multi-stage `node:20-alpine` → `nginx:alpine` | `nginx` (UID 101) | Servido internamente por Nginx estático | `curl -f http://localhost/` |
| **`rust-alertas`** | Multi-stage `rust:1.78-alpine` → `alpine:3.19` | `rustworker` (UID 10002) | Ninguno (Stateless) | Verificación de proceso y heartbeat en Redis |
| **`nginx`** | `nginx:1.25-alpine` | `nginx` | `./docker/nginx/certs:/etc/nginx/certs:ro`<br>`static_volume:/var/www/static:ro` | `curl -f -k https://localhost/healthz` |

### 7.2. Principios de Seguridad en la Contenerización
1. **Contenedores Rootless:** Ningún servicio de aplicación (`backend`, `frontend`, `rust-alertas`) corre con usuario `root`. Se definen UIDs no privilegiados dedicados en cada `Dockerfile`.
2. **Red Bridge Interna Estricta (`scgv_internal`):** PostgreSQL y Redis no exponen puertos al host (`ports` omitido, solo `expose` interno). El único punto de entrada accesible desde el exterior es el proxy inverso Nginx en los puertos 80 y 443.
3. **Persistencia Cifrada y Aislada:** Los datos de base de datos (`pg_data`) y los binarios de fotos (`fotos_cifradas`) residen en volúmenes Docker gestionados con permisos `chmod 700`.
4. **Construcción Multi-Stage:** Los binarios de Rust y los assets de React se compilan en imágenes de builder temporales que se descartan al finalizar, dejando en producción imágenes mínimas sin compiladores, código fuente ni herramientas de depuración.
