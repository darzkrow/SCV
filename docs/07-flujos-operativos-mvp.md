# Manual de Flujos Operativos y Arquitectura MVP — SCGV

**Sistema de Control y Gestión de Visitantes (SCGV)**  
**Desarrollado por:** DarzKrow Tech  
**Estado:** MVP Verificado (Backend + Frontend + E2E Chrome)

---

## 1. Arquitectura General y Seguridad en Profundidad

```mermaid
flowchart LR
    U["Usuario / Garita / Recepción"] -->|"HTTPS / SPA React 18"| NX["Nginx Reverse Proxy"]
    NX -->|"Estáticos + PWA Offline"| FE["Frontend Vite / React + IndexedDB"]
    NX -->|"/api/*"| BE["Django 5 + DRF"]
    BE -->|"SET LOCAL app.current_sede_id"| PG[("PostgreSQL 16 (RLS)")]
    BE -->|"Cache KPIs / Dedup Outbox"| RD[("Redis 7")]
    BE -->|"AES-256-GCM"| FS["Storage Cifrado (Fotos / Keys)"]
```

### Capas de Seguridad Verificadas
1. **Autenticación JWT + RBAC Multi-Sede:** `CustomTokenObtainPairSerializer` entrega roles y permisos efectivos (`PermisoRol` + `permisos_extra` / `permisos_denegados` restringidos a `super_admin`).
2. **Aislamiento de Tenant:** `SedeEnforcementMiddleware` valida `X-Sede-Id` y fija `app.current_sede_id` en PostgreSQL para Row-Level Security (RLS).
3. **Cifrado en Reposo:** Fotografías biométricas y `api_keys_externas` cifradas con `AESGCMCryptoService` (AES-256-GCM) y enmascaradas en respuestas API.
4. **Páginas de Error Personalizadas:** Códigos `400`, `403`, `404` y `500` manejados por `config/error_views.py` (HTML institucional en navegación y JSON en `/api/*`) y `ErrorPage` + `ErrorBoundary` en React.

---

## 2. Flujo 1: Pre-Registro de Citas y Pase QR

```mermaid
flowchart TD
    A["Anfitrión / Gerencia abre /pre-registro"] --> B["Selecciona Estado -> Sede Física -> Unidad Funcional"]
    B --> C["Ingresa Cédula (autocompletado SQLite / API Cédula)"]
    C --> D["Selecciona Motivo: Empresa, Personal, Médica, Ex-Trabajador, Jubilado"]
    D -->|"Si Empresa"| E["Busca o registra empresa en EmpresaAutocomplete"]
    D -->|"Si Acompañantes"| F["Agrega cédula/nombre de acompañantes"]
    E --> G["POST /api/sedes/{sede_id}/visitas/pre-registro/"]
    F --> G
    G --> H["Genera Código VIS-XXXXXX y Pase QR"]
    H --> I["Visitante presenta QR o Cédula en Recepción / Garita"]
```

---

## 3. Flujo 2: Recepción, Check-In, Estacionamiento y Salida

```mermaid
flowchart TD
    A["Visitante llega a Recepción (/recepcion)"] --> B{"¿Tiene Pase QR / Pre-registro?"}
    B -->|"Sí"| C["Escanea QR o selecciona de Citas Hoy (carga automática)"]
    B -->|"No"| D["Ingreso directo por Cédula (Lookup local / API)"]
    C --> E["Paso 1: Foto biométrica opcional + verificación de datos"]
    D --> E
    E --> F{"¿Ingresa a instalaciones?"}
    F -->|"Sí (Visitante / Acompañante)"| G["Asigna Carnet Disponible (bloqueo atómico select_for_update)"]
    F -->|"No (Conductor en área externa)"| H["Marca 'Sin Carnet (Conductor)'"]
    G --> I{"¿Ingreso Vehicular?"}
    H --> I
    I -->|"Sí"| J["Selecciona Tipo/Marca/Modelo + Placa + Puesto de Estacionamiento"]
    I -->|"No"| K["Registra equipos opcionales y confirma Check-In"]
    J --> K
    K --> L["Visita en estado EN_INSTALACIONES"]
    L --> M["Salida: Escaneo QR de Carnet, Check-Out individual o Cierre de Jornada"]
    M --> N["Carnet -> DISPONIBLE (o EXTRAVIADO/DAÑADO), Estacionamiento -> LIBERADO"]
```

---

## 4. Flujo 3: Garita Rápida Offline-First (10s Entrada / 3-5s Salida)

```mermaid
sequenceDiagram
    participant G as Guardia (/garita)
    participant IDB as IndexedDB (Bundle + Outbox)
    participant API as Backend (/sync/outbox/)
    participant LIB as Libro de Novedades

    G->>IDB: Carga bundle local (citas, carnets, empresas, sedes, seed nacional)
    G->>IDB: Escanea QR/Cédula -> Semáforo + Check-In en <10s (offline o online)
    Note over G,IDB: Si no hay conexión, encola CHECK_IN / CHECK_OUT / INCIDENCIA_CARNET
    G->>API: Flush Outbox (idempotencia por evento_id UUID)
    API->>API: Promueve Pre-Registro, asigna carnet, cierra múltiples visita_ids y libera Estacionamiento
    API->>LIB: Si INCIDENCIA_CARNET -> Asienta entrada automática crítica y marca carnet EXTRAVIADO
```

---

## 5. Flujo 4: Libro Digital de Novedades Inmutable y Control Automático de Carnets

```mermaid
flowchart TD
    A["Guardia abre Turno (Recepción de Guardia)"] --> B["Asiento #1 Automático: Inventario inicial de carnets activos"]
    B --> C["Guardia / Supervisor asienta novedades con Editor de Texto Enriquecido"]
    C --> D["Backend sanitiza HTML, sella con timestamp NTP y encadena Hash SHA-256"]
    D --> E{"¿Incidencia de carnet en Check-out / Garita?"}
    E -->|"Sí"| F["Asiento automático tipo INCIDENTE con carnet, visitante e inventario restante"]
    E -->|"No"| G["Operación normal del turno"]
    F --> H["Supervisor / Admin Sede sella Turno (Entrega de Guardia)"]
    G --> H
    H --> I["Asiento final automático: Balance de carnets + detalle de extraviados/dañados"]
    I --> J["Calcula seal_hash + Firma QR Ed25519 + PDF oficial verificable"]
```

### Validación de Sello QR
- **Autenticado por sede:** `GET /api/sedes/{sede_id}/novedades/validate/{folio}/` (con o sin `token` Ed25519; exige rol autorizado en la sede si no se envía `token`).
- **Público global con JWT Ed25519:** `GET /api/novedades/validate/{folio}/?token=...` (verifica firma criptográfica, `folio`, `sede_id` y `seal_hash` sin depender de `X-Sede-Id`).

---

## 6. Flujo 5: Reportes Globales / por Sede, Auditoría y Administración

- **Reportes y Métricas (`/reportes`):** Endpoint agregado `GET /api/sedes/{sede_id}/reportes/metricas/` con selector **Global (Todas las Sedes)** vs **Sede Actual**, períodos **HOY / SEMANA / MES**, flujo horario `07h–17h`, top departamentos, desglose por motivo (incluyendo *Ex-Trabajador* y *Jubilado*), tabla paginada **Resumen Operativo por Sede** y exportación CSV.
- **Auditoría e Incidentes (`/auditoria`):** Bitácora forense paginada en servidor, verificación de cadena SHA-256 y gestión de incidentes.
- **Paginación Consistente:** Todos los listados y grillas del sistema utilizan `PaginationBar` / `DataTable` con selector de registros por página y navegación completa.
- **Identidad y Créditos:** Footer global y modal **Acerca de** con derechos reservados dinámicos `© {año_en_curso} DarzKrow Tech`.
