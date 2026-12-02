# 04. Flujos Operativos End-to-End — SCGV

## 1. Pre-Registro de Citas y Pase QR

```mermaid
flowchart TD
    A["Anfitrión abre /pre-registro"] --> B["Cascada: Estado -> Sede -> Unidad Funcional"]
    B --> C["Ingresa Cédula (autocompletado caché SQLite / API)"]
    C --> D["Selecciona Motivo: Empresa, Personal, Médica, Ex-Trabajador, Jubilado"]
    D --> E["POST /api/sedes/{sede_id}/visitas/pre-registro/"]
    E --> F["Genera código VIS-XXXXXX y Pase QR"]
    F --> G["Visitante presenta QR en Recepción o Garita"]
```

## 2. Recepción: Check-In, Conductores, VIP y Cierre de Jornada

```mermaid
flowchart TD
    A["Llegada a Recepción (/recepcion)"] --> B{"¿Pre-registro / QR?"}
    B -->|"Sí"| C["Escaneo QR o selección en bandeja Citas Hoy"]
    B -->|"No"| D["Búsqueda por Cédula / Ingreso directo"]
    C --> E["Foto opcional + verificación de datos"]
    D --> E
    E --> F{"¿Requiere Carnet?"}
    F -->|"Sí"| G["Asigna carnet DISPONIBLE (select_for_update)"]
    F -->|"No (Conductor)"| H["Marca 'Sin Carnet (Conductor)'"]
    G --> I["Vehículo + Plaza de Estacionamiento + Equipos"]
    H --> I
    I --> J["Visita EN_INSTALACIONES"]
    J --> K["Salida por QR de Carnet, Check-Out individual o Cierre de Jornada"]
    K --> L["Carnet -> DISPONIBLE/incidencia · Estacionamiento -> LIBERADO"]
```

## 3. Garita Rápida Offline-First y Sincronización Outbox

```mermaid
sequenceDiagram
    participant G as Guardia (/garita)
    participant IDB as IndexedDB (Bundle + Outbox)
    participant API as Backend (/sync/outbox/)
    participant LIB as Libro de Novedades

    G->>IDB: Descarga bundle de sede (citas, carnets, empresas, seed)
    G->>IDB: Registra CHECK_IN (<10s) o CHECK_OUT / INCIDENCIA_CARNET (3-5s)
    G->>API: Envía lote con evento_id único (idempotente)
    API->>API: Promueve pre-registro, cierra visita(s) y libera Estacionamiento
    API->>LIB: Si INCIDENCIA_CARNET -> Marca EXTRAVIADO y asienta incidente automático
```

## 4. Libro de Novedades Inmutable e Inventario Automático de Carnets

```mermaid
flowchart TD
    A["Abrir Turno (Recepción de Guardia)"] --> B["Entrada #1 Automática: Inventario inicial de carnets"]
    B --> C["Asentar Novedad con RichTextEditor (HTML sanitizado + SHA-256)"]
    C --> D{"¿Extravío o daño en Check-Out / Garita?"}
    D -->|"Sí"| E["Entrada Automática INCIDENTE con carnet, visitante y saldo"]
    D -->|"No"| F["Operación regular"]
    E --> G["Sellar Turno (Entrega de Guardia)"]
    F --> G
    G --> H["Entrada Final Automática: Balance de carnets + detalle de incidencias"]
    H --> I["Calcula seal_hash + Token QR Ed25519 + PDF oficial"]
```

## 5. Reportes Globales / por Sede y Auditoría

- **Métricas (`/reportes`):** `GET /api/sedes/{sede_id}/reportes/metricas/` consolida todas las sedes permitidas en modo `GLOBAL` o la sede activa en modo `SEDE` para los rangos `HOY`, `SEMANA` y `MES`, con exportación CSV.
- **Auditoría (`/auditoria`):** Consulta paginada en servidor, validación de cadena SHA-256 e historial de incidentes.
