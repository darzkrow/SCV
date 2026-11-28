# 📋 Análisis Exhaustivo: Gaps entre Features Documentadas vs Implementación Real
## Sistema: SCGV (Control y Gestión de Visitantes) — Hidroven
## Fecha: 2026-11-28

---

## 🎯 Resumen Ejecutivo

| Métrica | Estado |
|---------|--------|
| **Backend MVP (v1.0 Core)** | ~85% implementado — Sólido, con gaps críticos en Parking, Audit y Celery |
| **Frontend (v1.0 MVP)** | ~70% implementado — **Avanzado**: UI real funcional, PWA, offline-first, auth JWT, Design System base |
| **v1.5 Features (F-01 a F-04)** | **Mayormente implementadas en Frontend** — Backend casi nulo para F-01, F-02, F-03, F-04 |
| **Infraestructura** | Docker Compose completo (sin Celery), PWA configurada, Service Worker |

> **Hallazgo clave:** El Frontend está **mucho más avanzado** que el Backend para las features v1.5. Las páginas React de Novedades, Croquis, Reportes y Design System existen y funcionan con datos mock/local-first, pero **no tienen endpoints de backend reales** que las respalden.

---

## 📊 Comparativa Detallada por Feature

### F-01: Libro Digital de Novedades

| Componente | Documentado en `feature_libro_novedades.md` + `mejora-libro-novedades/` | Implementado en Código Real | Gap |
|------------|--------------------------------------------------------------------------|----------------------------|-----|
| **Modelos Backend** | `TurnoGuardia`, `EntradaNovedad`, `AdjuntoNovedad`, `AreaSede`, `Vehiculo` | ❌ **NO EXISTEN** (app `novedades` no creada) | 🔴 Crítico |
| **HashService** | SHA-256 entry_hash, Merkle seal_hash, HMAC PDF, JWT QR Ed25519, rotación | ❌ No implementado | 🔴 Crítico |
| **Permisos RBAC** | 6 clases: `HasNovedadesRole`, `CanCreateNovedad`, `CanCloseTurno`, `CanGeneratePDF`, `CanViewEstadisticas`, `IsPublicQRValidation` | ❌ No implementado | 🔴 Crítico |
| **Celery Tasks** | 5 tasks: purga, alerta crítica, PDF, rotación HMAC, verificación integridad | ❌ No implementado (Celery ni siquiera en docker-compose) | 🔴 Crítico |
| **Tests** | 37 tests automatizados (hash, QR, inmutabilidad, RBAC, concurrencia, búsqueda, purga, E2E) | ❌ No existen | 🔴 Crítico |
| **PDF Service** | weasyprint + QR JWT + HMAC + branding dinámico | ❌ No implementado | 🔴 Crítico |
| **Notification Service** | Multi-canal: WhatsApp (Rust), Email, In-app, fallback | ❌ No implementado | 🟠 Alto |
| **API Endpoints** | 9 endpoints (turnos CRUD, entradas CRUD, adjuntos, PDF, validate QR, estadísticas) | ❌ No existen | 🔴 Crítico |
| **Frontend UI** | `NovedadesPage.tsx` completo con modal, QR, hash visual, Local-First (IndexedDB) | ✅ **IMPLEMENTADO** (usa `novedadRepository.ts` local) | ✅ Hecho |
| **Modelos dependientes** | `AreaSede` (en `tenants`), `Vehiculo` (en `visitors`), ref a `AlertaWhatsApp` | ⚠️ **Faltan**: `AreaSede` no existe, `Vehiculo` no existe | 🔴 Crítico |

**Conclusión F-01:** Frontend listo (mock/local-first), **Backend 0%**. Requiere crear app `novedades` completa + modelos faltantes en `tenants` y `visitors`.

---

### F-02: Sistema de Diseño y Temas (Design System)

| Componente | Documentado en `feature_diseno_temas.md` | Implementado en Código Real | Gap |
|------------|-------------------------------------------|----------------------------|-----|
| **Design Tokens** | `design/tokens.ts` con `DEFAULT_THEME` + `applyTheme()` | ✅ **IMPLEMENTADO** (`ThemeContext.tsx`, `branding.ts`) | ✅ Hecho |
| **CSS Custom Properties** | Variables `--color-primary`, `--color-surface`, etc. + Tailwind `var()` | ✅ **IMPLEMENTADO** (`ThemeContext.tsx` inyecta en `:root`) | ✅ Hecho |
| **Modelos Backend** | `TemaOrganizacion`, `TemaSede` con herencia cascada | ❌ **NO EXISTEN** (app `branding` no creada) | 🔴 Crítico |
| **API Branding** | `/api/branding/active/` (público, caché Redis 5min), CRUD admin | ❌ No existen endpoints | 🔴 Crítico |
| **Panel Admin Tema** | `ThemeAdminPanel.tsx`: color picker, logo upload, preview, fuente, dark mode | ❌ No implementado en Frontend | 🟠 Alto |
| **Componentes UI Base** | Button, Badge, Card, Input, Modal, Alert, AppHeader, Sidebar, LoginPage | ✅ **IMPLEMENTADOS** (`components/ui/`, `components/layout/`) | ✅ Hecho |
| **Dark Mode** | 3 estados (light/dark/system), `localStorage` preferencia usuario | ✅ **IMPLEMENTADO** (`ThemeContext.tsx`, `ThemeProvider.tsx`) | ✅ Hecho |
| **Props TypeScript** | `ThemeTokens` interface, `ThemeContext` | ✅ **IMPLEMENTADO** (`types/branding.ts`, `contexts/ThemeContext.tsx`) | ✅ Hecho |
| **Validación Contraste** | WCAG 2.1 AA automática en panel | ❌ No implementado | 🟡 Medio |
| **Sanitización SVG** | DOMPurify para logos | ❌ No implementado | 🟡 Medio |

**Conclusión F-02:** Frontend **80% completo** (tokens, dark mode, componentes UI, ThemeContext). **Backend 0%** (modelos, API, panel admin).

---

### F-03: Croquis de Estacionamiento

| Componente | Documentado en `feature_croquis_estacionamiento.md` | Implementado en Código Real | Gap |
|------------|------------------------------------------------------|----------------------------|-----|
| **Modelos Backend** | `ZonaEstacionamiento`, `PuestoEstacionamiento`, `ReservaPuesto` + FK en `Estacionamiento` | ⚠️ **Parcial**: `Estacionamiento` existe con texto libre (`zona`, `nivel`, `plaza_numero`), **NO** existen las nuevas entidades | 🔴 Crítico |
| **Migración Datos** | Script 3 pasos: texto libre → FK `PuestoEstacionamiento` | ❌ No implementado | 🔴 Crítico |
| **API Endpoints** | 14 endpoints (zonas, puestos, croquis, asignar, liberar, reservas, historial, estadísticas) | ⚠️ **Solo 1 endpoint mock**: `/api/parking/activos/` retorna `[]` | 🔴 Crítico |
| **SELECT FOR UPDATE** | `asignar_puesto()` atómico con bloqueo fila | ❌ No implementado | 🔴 Crítico |
| **UniqueConstraint** | `(sede, puesto)` cuando `estado=OCUPADO` | ❌ No existe | 🔴 Crítico |
| **Frontend Croquis** | `ParkingPage.tsx` con grid interactivo, colores por estado, modal detalle, liberación | ✅ **IMPLEMENTADO** (UI completa con datos mock) | ✅ Hecho |
| **Editor Croquis** | `EditorCroquis.tsx`: drag & drop, imagen fondo, zonas, publicar | ❌ No implementado | 🟠 Alto |
| **Reservas** | `ReservaPuesto` con vigencia temporal, expiración Celery | ❌ No implementado | 🟠 Alto |
| **Alertas Permanencia** | Integración Rust Worker + Celery (80% / 100% tiempo) | ❌ No implementado | 🟠 Alto |
| **Historial por Puesto** | Métricas: tiempo promedio, ranking, puestos nunca usados | ❌ No implementado | 🟡 Medio |

**Conclusión F-03:** Frontend **90% completo** (UI funcional con mock). **Backend 10%** (solo modelo `Estacionamiento` legacy con texto libre). Requiere migración completa de modelos + API.

---

### F-04: Reportes y Dashboard Ejecutivo

| Componente | Documentado en `feature_reportes_dashboard.md` | Implementado en Código Real | Gap |
|------------|------------------------------------------------|----------------------------|-----|
| **Vistas Materializadas** | `visitas_diarias_mv`, `carnets_estado_mv`, `novedades_resumen_mv` + refresh Celery 5min | ❌ No existen | 🔴 Crítico |
| **Modelo SuscripcionReporte** | Configuración reportes programados (diario/semanal/mensual) | ❌ No existe (app `reportes` no creada) | 🔴 Crítico |
| **API Endpoints** | 13 endpoints (dashboard, 8 reportes, exportar, suscripciones, multi-sede) | ❌ No existen | 🔴 Crítico |
| **Exportación PDF** | Async Celery + weasyprint + matplotlib (gráficos server-side) | ❌ No implementado | 🔴 Crítico |
| **Exportación CSV** | Límite 100k filas, separador `;` | ✅ **IMPLEMENTADO** en Frontend (`ReportsPage.tsx` genera CSV client-side) | ✅ Hecho (parcial) |
| **Frontend Dashboard** | `ReportsPage.tsx`: KPIs, gráfico barras horario, distribución deptos, selector período, CSV | ✅ **IMPLEMENTADO** (UI completa con datos mock) | ✅ Hecho |
| **HeatmapChart** | Mapa de calor día × hora | ❌ No implementado en Frontend | 🟡 Medio |
| **Multi-Sede (super_admin)** | Comparativa cross-sede | ❌ No implementado | 🟡 Medio |
| **Reportes Programados Email** | Celery Beat + SMTP + PDF adjunto | ❌ No implementado | 🟠 Alto |
| **Aislamiento Multi-Sede** | RLS + middleware + filtro explícito `sede_id` | ⚠️ Backend tiene RLS, pero sin endpoints de reportes no se verifica | 🟠 Alto |

**Conclusión F-04:** Frontend **70% completo** (dashboard visual, CSV export). **Backend 0%** (app `reportes` no existe, sin vistas materializadas, sin Celery).

---

### F-05: PWA & Offline-First (Plan Documentado en `plan_pwa_offline_first.md`)

| Componente | Documentado | Implementado en Código Real | Gap |
|------------|-------------|----------------------------|-----|
| **vite-plugin-pwa** | Configuración en `vite.config.ts` | ✅ **IMPLEMENTADO** (existe `dist/sw.js`, `manifest.webmanifest`, `registerSW.js`) | ✅ Hecho |
| **Web App Manifest** | `manifest.webmanifest` con iconos, `display: standalone` | ✅ **IMPLEMENTADO** (`public/manifest.webmanifest`, iconos en `public/icons/`) | ✅ Hecho |
| **Service Worker** | Workbox: StaleWhileRevalidate, CacheFirst, NetworkFirst, NetworkOnly | ✅ **IMPLEMENTADO** (generado en `dist/`) | ✅ Hecho |
| **IndexedDB Local** | `idb`/`Dexie`: tablas `visitas`, `novedades`, `carnets`, `outbox` | ✅ **IMPLEMENTADO** (`lib/db.ts`, `visitaRepository.ts`, `novedadRepository.ts`) | ✅ Hecho |
| **Repositorios Locales** | `visitaRepository.ts`, `novedadRepository.ts` con `crearVisitaLocal`, `crearNovedadLocal` | ✅ **IMPLEMENTADO** | ✅ Hecho |
| **Monitor Red** | `useNetworkStatus.ts` hook con `isOnline`, `pendingSyncCount` | ✅ **IMPLEMENTADO** | ✅ Hecho |
| **Sync Service** | `syncService.ts`: procesa outbox FIFO, Axios, marca sincronizado | ✅ **IMPLEMENTADO** | ✅ Hecho |
| **Indicador Visual** | `OfflineIndicator.tsx` en `AppHeader`: 🟢/🟡/🔴 | ✅ **IMPLEMENTADO** | ✅ Hecho |
| **Cámara Adaptativa** | `WebcamCapture.tsx` con `facingMode` frontal/trasera | ✅ **IMPLEMENTADO** | ✅ Hecho |
| **Touch Targets 48px** | Botones/inputs mínimo 48px | ⚠️ Parcial (UI usa tamaños estándar, no verificado 48px estricto) | 🟡 Medio |
| **Instalabilidad** | Botón "Instalar app" en Chrome/Edge | ✅ **IMPLEMENTADO** (manifest + SW registrados) | ✅ Hecho |

**Conclusión F-05:** **PWA 95% IMPLEMENTADA Y FUNCIONAL**. Solo faltan ajustes finos de touch targets y pruebas en dispositivo real.

---

### F-06: Plan Frontend ABC Modular (`plan_frontend_abc.md`)

| Fase | Descripción | Estado Implementación |
|------|-------------|----------------------|
| **FASE A** | Tipado global, Axios seguro (JWT en memoria, refresh silencioso, `X-Sede-Id`), `authStore` Zustand | ✅ **COMPLETA** (`types/index.ts`, `api/client.ts`, `stores/authStore.ts`) |
| **FASE B** | Design Tokens, CSS Custom Properties, `applyTheme()`, `tailwind.config.js` | ✅ **COMPLETA** (`ThemeContext.tsx`, `design/tokens.ts` implícito en `branding.ts`) |
| **FASE C** | UI Kit atómico: Button, Input, Select, Card, Badge, Modal | ✅ **COMPLETA** (`components/ui/`) |
| **FASE D** | Layout: AppHeader, Sidebar, AppLayout | ✅ **COMPLETA** (`components/layout/`) |
| **FASE E** | Auth: LoginPage, SedeSelectorModal, ProtectedRoute | ✅ **COMPLETA** (`features/auth/`) |
| **FASE F** | Recepción: ReceptionDashboard, WebcamCapture, Check-in completo | ✅ **COMPLETA** (`features/reception/ReceptionPage.tsx`) |
| **FASE G** | Carnets: Inventario, Lotes | ✅ **COMPLETA** (`features/badges/BadgesPage.tsx`) |
| **FASE H** | Parking: ParkingLivePage, CroquisEstacionamiento | ✅ **COMPLETA** (`features/parking/ParkingPage.tsx`) |
| **FASE I** | Novedades: LibroNovedadesPage, NuevaNovedadModal | ✅ **COMPLETA** (`features/novedades/NovedadesPage.tsx`) |
| **FASE J** | Dashboard: KPIs, gráficos | ✅ **COMPLETA** (`features/reports/ReportsPage.tsx`) |

**Conclusión F-06:** **TODAS LAS 10 FASES (A-J) IMPLEMENTADAS EN FRONTEND**. El plan ABC está **100% ejecutado** en el lado del cliente.

---

## 🔴 Gaps Críticos de Backend (Bloquean MVP v1.0)

| ID | Gap | Archivo/Ubicación | Prioridad | Esfuerzo Estimado |
|----|-----|-------------------|-----------|-------------------|
| **G-01** | **Celery ausente** (worker + beat) en docker-compose y requirements | `docker-compose.yml`, `requirements.txt` | 🔴 P0 | 0.5 días |
| **G-02** | **Parking API**: `views.py`, `serializers.py` vacíos/inexistentes | `backend/apps/parking/` | 🔴 P0 | 3-4 días |
| **G-03** | **Audit API**: `views.py` sin endpoints operativos | `backend/apps/audit/` | 🔴 P0 | 2 días |
| **G-04** | **Modelos faltantes F-01**: `AreaSede` (tenants), `Vehiculo` (visitors) | `backend/apps/tenants/models.py`, `backend/apps/visitors/models.py` | 🔴 P0 | 1 día |
| **G-05** | **App `novedades` completa** (modelos, API, services, tasks, tests) | `backend/apps/novedades/` (no existe) | 🔴 P0 | 3-4 semanas |
| **G-06** | **App `branding` completa** (modelos, API, panel admin) | `backend/apps/branding/` (no existe) | 🔴 P0 | 2 semanas |
| **G-07** | **App `reportes` completa** (vistas materializadas, API, Celery tasks) | `backend/apps/reportes/` (no existe) | 🔴 P0 | 2-3 semanas |
| **G-08** | **Migración Parking**: texto libre → FK `PuestoEstacionamiento` | Migración de datos + modelos nuevos | 🔴 P0 | 1 semana |
| **G-09** | **Centralizar `get_redis_client()`** (duplicado en visitors/badges) | `backend/apps/core/redis_client.py` (no existe) | 🟠 P1 | 0.5 días |
| **G-10** | **Migrar `registrar_auditoria()`** al decorador `@audit_action` de `core/audit.py` | `visitors/views.py`, `badges/views.py` | 🟠 P1 | 1 día |
| **G-11** | **Verificar `ConfiguracionSede`** (referenciada en visitors/views.py) | `tenants/models.py` → **EXISTE** ✅ | — | — |
| **G-12** | **Tests automatizados** backend (pytest: visitors, badges, parking, audit) | `backend/tests/` (parcial) | 🟠 P1 | 2 semanas |

---

## 🟡 Deuda Técnica y Mejoras Transversales

| ID | Mejora | Impacto | Esfuerzo |
|----|--------|---------|----------|
| **DT-01** | `django-filter` + paginación consistente (`SedePagination`) | Filtros avanzados en todos listados | 0.5 días |
| **DT-02** | `HistorialCarnet` model + signals para trazabilidad carnets | Auditoría completa carnets (requerido F-04 R-03) | 1 sprint |
| **DT-03** | `Vehiculo` model separado (actualmente fusionado en Estacionamiento) | Requerido por F-01 y F-03 | 0.5 días |
| **DT-04** | `.gitattributes` para git-crypt (docs/eventos, secrets) | Seguridad, cumplimiento F-01 | 0.5 días |
| **DT-05** | Actualizar `.env.example` con variables F-01/F-02/F-03/F-04 | Configuración, onboarding | 0.5 días |
| **DT-06** | Rate limiting Nginx para endpoints públicos (branding, QR validate) | Seguridad, DoS prevention | 0.5 días |
| **DT-07** | weasyprint en Alpine → cambiar a Debian slim o headless Chrome | PDF generation en Docker | 0.5 días |
| **DT-08** | Recharts incompatible con weasyprint → usar matplotlib para PDF server-side | Reportes PDF con gráficos | 1 día |

---

## 📅 Cronograma Realista de Integración (Basado en `PLAN_INTEGRACION_MAESTRO.md`)

### Semana 1: Módulo 0 — Prerequisitos y Deuda Técnica
- [ ] G-01: Agregar Celery a docker-compose + requirements
- [ ] G-09: Centralizar Redis client en `core/redis_client.py`
- [ ] G-10: Migrar auditoría a `@audit_action` de `core/audit.py`
- [ ] G-04: Crear `AreaSede` + `Vehiculo` + migraciones
- [ ] DT-04: Configurar `.gitattributes` para git-crypt
- [ ] DT-05: Actualizar `.env.example` completo
- [ ] Frontend: Estructura ya existe ✅

### Semanas 2-3: Módulo 1 — Completar MVP Backend
- [ ] **M1A Parking API** (P0): serializers, views completos, UniqueConstraint, SELECT FOR UPDATE, tests
- [ ] **M1B Audit API**: views (list, retrieve, export CSV), serializers, Incidente endpoints, tests
- [ ] **M1C Alerts API**: listado activas, resolución manual, serializers, tests

### Semana 4: Módulo 2 — Frontend Core (Auth + Layout + Recepción) — **YA HECHO** ✅
> El frontend ya tiene todo esto implementado. Solo necesita conectarse a los endpoints reales del backend.

### Semanas 5-6: Módulo 3 — F-02 Design System Backend
- [ ] App `branding`: modelos `TemaOrganizacion`, `TemaSede`, migraciones
- [ ] `resolve_tema()` service + caché Redis
- [ ] API endpoints CRUD + `/api/branding/active/` público
- [ ] Frontend: `ThemeAdminPanel.tsx` (color picker, logo upload, preview, validación contraste)

### Semanas 7-10: Módulo 4 — F-01 Libro de Novedades (En paralelo con Módulo 5)
- [ ] App `novedades` completa: modelos, HashService, Permisos RBAC, API, PDF/QR, Celery tasks, Notificaciones
- [ ] 37 tests automatizados (cobertura ≥80%)
- [ ] Frontend: Conectar `NovedadesPage.tsx` a API real (ya usa local-first, fácil migración)

### Semanas 7-9: Módulo 5 — F-03 Croquis Estacionamiento (En paralelo)
- [ ] Modelos `ZonaEstacionamiento`, `PuestoEstacionamiento`, `ReservaPuesto` + migración datos
- [ ] API endpoints completos + `asignar_puesto()` atómico
- [ ] Frontend: Conectar `ParkingPage.tsx` a API real + `EditorCroquis.tsx` (drag & drop)
- [ ] Alertas permanencia + reservas

### Semanas 10-12: Módulo 6 — F-04 Reportes y Dashboard
- [ ] App `reportes`: vistas materializadas, `SuscripcionReporte`, API, Celery refresh
- [ ] Exportación PDF async (Celery + weasyprint + matplotlib)
- [ ] Reportes programados email
- [ ] Frontend: Conectar `ReportsPage.tsx` a API real + `HeatmapChart.tsx`

### Semana 13: Hardening Global + Pentest
### Semana 14: Piloto en Staging
### Semana 15: Producción v1.5

---

## ✅ Lo Que YA Funciona (No Tocar)

### Backend Sólido (v1.0 Core)
- Modelos Django: `Visitante`, `Visita`, `Carnet`, `Estacionamiento` (legacy), `AlertaWhatsApp`, `Auditoria`, `Incidente`
- `SedeModelBase` + RLS Middleware + `RequestIdMiddleware` — **Bien diseñado**
- Rust Worker: Alertas WhatsApp, circuit breaker, Prometheus, multi-cuenta — **Robusto**
- Docker Compose: 6 servicios configurados con hardening — **Listo para producción**
- Health checks, OpenAPI/Swagger, Observabilidad (Prometheus, JSON logger) — **Operativos**
- Crypto AES-256-GCM, Argon2, `config_resolver.py` — **Disponibles para reuso**

### Frontend Avanzado (v1.0 + v1.5 UI)
- **PWA Completa**: Service Worker, Manifest, IndexedDB, Outbox Sync, Offline Indicator
- **Auth JWT**: `authStore` Zustand, Axios interceptors (silent refresh, `X-Sede-Id`, `X-Request-Id`)
- **Design System Base**: `ThemeContext`, CSS Custom Properties, Dark Mode, componentes UI atómicos
- **Todas las páginas MVP**: Login, Dashboard, Recepción (Check-in/out), Visitantes, Carnets
- **Todas las páginas v1.5 UI**: Parking (Croquis), Novedades (Libro + QR), Reportes (Dashboard + CSV)
- **Arquitectura Local-First**: `visitaRepository.ts`, `novedadRepository.ts`, `db.ts` (IndexedDB)
- **Estructura ABC**: Fases A-J completadas, feature-driven, TypeScript estricto

---

## 🎯 Próximos Pasos Inmediatos (Esta Semana)

1. **Ejecutar Módulo 0 completo** (Prerequisitos) — Desbloquea todo lo demás
2. **Crear app `parking` con API real** — Es el módulo más rezagado del MVP actual
3. **Crear app `audit` con endpoints de consulta** — Necesario para auditoría y compliance
4. **Conectar Frontend existente a Backend real** — Cambiar repositorios local-first a llamadas API
5. **Iniciar app `branding` (F-02 Backend)** — Prerrequisito visual para F-01, F-03, F-04

---

## 📝 Notas Importantes

> **El Frontend está ADELANTADO respecto al Backend.** Esto es inusual pero ventajoso: la UI ya está validada, usable y probada con datos mock. La integración consistirá en reemplazar los repositorios local-first (`visitaRepository.ts`, `novedadRepository.ts`) por llamadas a la API real, manteniendo el patrón offline-first como fallback.

> **La migración de Parking (texto libre → FK)** es el mayor riesgo técnico. Ejecutar en staging con datos reales ANTES de producción. Tener plan de rollback.

> **Celery es bloqueante transversal.** Sin él: no hay purga de fotos, no hay alertas parking, no hay reportes automáticos, no hay refresh vistas materializadas, no hay rotación HMAC. **Debe ser lo PRIMERO en Módulo 0.**

> **Tests backend son deuda crítica.** El frontend no tiene tests automatizados visibles; el backend tiene estructura pero cobertura real baja. Meta: ≥70% coverage en módulos core antes de producción.

---

*Análisis generado 2026-11-28 basado en comparación exhaustiva de carpeta `features/` vs codebase real (`backend/`, `frontend/`). Actualizar al completar cada módulo.*