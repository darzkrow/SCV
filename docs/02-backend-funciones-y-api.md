# 02. Backend — Funciones y Referencia API

Base de URLs en `backend/config/urls.py`. Todas las rutas bajo `/api/sedes/<uuid:sede_id>/` aplican aislamiento de sede y RBAC granular.

---

## 1. `apps/tenants` — Identidad, Sedes, Unidades y Configuración

- **Autenticación (`/api/auth/`):** `login/` (JWT + permisos), `refresh/`, `logout/`.
- **Organización y Territorio (`/api/organizacion/`):**
  - `GET/PATCH /api/organizacion/config/`: Solo `super_admin`; cifra `api_keys_externas` con AES-256-GCM y las enmascara al leer.
  - `GET /api/organizacion/territorio/`: Cascada `Estado → Sede → SedeUnidad` para pre-registros.
  - `GET/POST /api/organizacion/sedes/` y `PATCH/DELETE /api/organizacion/sedes/<id>/`: Gestión de sedes principales y sucursales con `prefijo_carnet`.
  - `GET/POST /api/organizacion/areas/` y `GET/POST /api/sedes/<sede_id>/unidades/`: Matriz de Áreas Funcionales y Oficinas.
- **Usuarios, Roles y Permisos (`/api/usuarios/`):**
  - CRUD de usuarios, reseteo de contraseña, asignación/edición/eliminación de `UsuarioSede`.
  - `UsuarioSedeViewSet.partial_update`: permite actualizar `rol`, o `permisos_extra`/`permisos_denegados` (solo `super_admin`, validando `list[str]`).
  - `GET/PUT /api/usuarios/me/tema/`: Persistencia de tema visual por usuario.
- **Configuración y Departamentos por Sede:**
  - `/api/sedes/<sede_id>/departamentos/` y `/api/sedes/<sede_id>/configuracion/`.

---

## 2. `apps/visitors` — Visitantes, Recepción, Garita Offline y Reportes

- **Pre-Registro y Catálogos:**
  - `POST /api/sedes/<sede_id>/visitas/pre-registro/`: Crea `Visitante` (si no existe) y `Visita` en estado `PRE_REGISTRADO` con código `VIS-XXXXXX`. Soporta motivos `EMPRESA`, `PERSONAL`, `MEDICA`, `EX_TRABAJADOR`, `JUBILADO` y acompañantes.
  - `GET/POST /api/sedes/<sede_id>/empresas/`: Catálogo normalizado (`normalizar_nombre_empresa`) sin duplicados.
  - `GET/POST /api/sedes/<sede_id>/vehiculos/catalogo/`: Catálogo estructurado `Tipo → Marca → Modelo`.
  - `GET /api/sedes/<sede_id>/seed-nacional/<cedula>/`: Autocompletado de nombre por cédula con caché local SQLite y control de cuota por hora.
- **Recepción (`CheckInView`, `CheckOutView`, `AutoridadVIP*`):**
  - `POST /api/sedes/<sede_id>/visitas/<id>/check-in/`: Asigna carnet atómicamente (`select_for_update`), permite **conductor sin carnet**, registra vehículo, plaza de estacionamiento, equipos y foto WebP cifrada.
  - `POST /api/sedes/<sede_id>/visitas/<id>/check-out/`: Libera carnet (`DISPONIBLE`) o registra incidencia (`EXTRAVIADO`/`DAÑADO`/`RETENIDO`) creando `Incidente` + asiento automático en Libro de Novedades; libera `Estacionamiento` (`LIBERADO`, `hora_liberacion`) incluso en visitas `sin_carnet`.
  - `/api/sedes/<sede_id>/vip/`: Pase directo para autoridades con carnet permanente.
- **Garita Offline-First y Salida Grupal (`views_garita.py`):**
  - `GET /api/sedes/<sede_id>/garita/bundle/`: Bundle local (citas del día, activas, carnets, empresas, departamentos, unidades).
  - `POST /api/sedes/<sede_id>/sync/outbox/`: Sincronización idempotente (`evento_id`) para `CHECK_IN`, `CHECK_OUT`, `INCIDENCIA_CARNET` (soporta múltiples `visita_ids` y asienta novedad crítica) y `CIERRE_GRUPAL`, liberando `Estacionamiento`.
  - `POST /api/sedes/<sede_id>/visitas/salida-grupal/`: Cierre masivo de jornada o grupo vehicular liberando carnets y plazas de estacionamiento.
- **KPIs, Alerta Estadía y Reportes:**
  - `GET /api/sedes/<sede_id>/kpis/resumen/` (cacheado en Redis) y `GET/PATCH /api/sedes/<sede_id>/alerta-estadia/`.
  - `GET /api/sedes/<sede_id>/reportes/metricas/?alcance=GLOBAL|SEDE&periodo=HOY|SEMANA|MES&filter_sede_id=...`: Agregación SQL directa con KPIs, flujo `07h–17h`, top departamentos, motivos de visita, resumen por sede y datos para CSV.

---

## 3. `apps/badges` — Inventario de Carnets Físicos

- `GET/POST /api/sedes/<sede_id>/carnets/` (soporta creación individual y `?lote=true` por rango correlativo).
- `PATCH/DELETE /api/sedes/<sede_id>/carnets/<id>/`: Gestión de estados (`DISPONIBLE`, `ASIGNADO`, `VIP_PERMANENTE`, `RETENIDO`, `EXTRAVIADO`, `DAÑADO`).
- `GET /api/sedes/<sede_id>/carnets/disponibles/`.

---

## 4. `apps/parking` — Estacionamiento y Croquis

- `/api/sedes/<sede_id>/estacionamiento/subestacionamientos/`: Zonas/sótanos por sede.
- `/api/sedes/<sede_id>/estacionamiento/croquis/`: Persistencia de plano SVG (`puestos` y `vialidad`).
- `/api/sedes/<sede_id>/estacionamiento/puestos/`, `activos/`, `ocupar/`, `liberar/`.

---

## 5. `apps/novedades` — Libro Digital de Novedades Inmutable

- **Turnos (`TurnoGuardiaViewSet` + `TurnoService`):**
  - `POST .../novedades/turnos/`: Abre turno y genera automáticamente la entrada `RECEPCIÓN DE GUARDIA` con el inventario inicial de carnets.
  - `POST .../novedades/turnos/<id>/cerrar/`: Genera automáticamente la entrada `ENTREGA DE GUARDIA` con balance final de carnets e incidencias ocurridas durante el turno, calcula `seal_hash` y firma JWT Ed25519.
- **Entradas (`EntradaNovedadViewSet`):**
  - `POST .../novedades/entradas/`: Sanitiza HTML enriquecido (`_sanitize_rich_html`), valida `>= 10` caracteres de texto visible (`strip_tags`) y sella hash **SHA-256** encadenado.
  - `PATCH .../novedades/entradas/<id>/`: Registra **Fe de Erratas** inmutable sin alterar la entrada original.
  - `GET .../pdf/`: Genera PDFs limpiando etiquetas HTML con `strip_tags`.
- **Validación QR:**
  - `GET /api/sedes/<sede_id>/novedades/validate/<folio>/` (`QRValidateView`): Autenticado por sede sin token, o verificación criptográfica completa con `token` Ed25519 (validando `folio`, `sede_id` y `seal_hash`, retornando `400` en `SEAL_MISMATCH`).
  - `GET /api/novedades/validate/<folio>/?token=...` (`ValidarQRPublicoView`): Endpoint público global exento en middleware usando `TurnoGuardia.all_objects`.
- **Cronograma y Puestos:** `.../novedades/cronograma/` (`en-turno/`, `guardias/`, `puestos/`).

---

## 6. `apps/audit`, `apps/branding` y `apps/notifications`

- **Auditoría (`/api/sedes/<sede_id>/auditoria/`):** Logs paginados, exportación CSV, verificación de integridad (`integridad/`) y CRUD de `Incidentes`.
- **Branding (`/api/org/branding/`, `/api/branding/`):** Logo, nombre corto/completo y paleta institucional.
- **Notificaciones (`/api/sedes/<sede_id>/notificaciones/`):** Suscripción VAPID Web Push y envío deduplicado.
