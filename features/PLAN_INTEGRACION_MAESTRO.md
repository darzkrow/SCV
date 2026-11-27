# 🏗️ Plan Maestro de Integración — SCGV

**Versión:** 1.0  
**Fecha:** 2026-11-27  
**Autor:** Análisis automático del codebase + features planificadas  
**Clasificación:** Estratégico — Arquitectura de Producto

---

## Tabla de Contenidos

1. [Diagnóstico del Estado Real del Codebase](#1-diagnóstico-del-estado-real-del-codebase)
2. [Inventario de Gaps Críticos](#2-inventario-de-gaps-críticos)
3. [Análisis Profundo por Módulo](#3-análisis-profundo-por-módulo)
4. [Recomendaciones de Mejora Transversales](#4-recomendaciones-de-mejora-transversales)
5. [Mapa de Dependencias Técnicas](#5-mapa-de-dependencias-técnicas)
6. [Plan de Integración Modular](#6-plan-de-integración-modular)
7. [Cronograma Unificado](#7-cronograma-unificado)
8. [Criterios de Calidad (Definition of Done)](#8-criterios-de-calidad-definition-of-done)
9. [Riesgos Globales](#9-riesgos-globales)
10. [Stack Tecnológico Definitivo](#10-stack-tecnológico-definitivo)

---

## 1. Diagnóstico del Estado Real del Codebase

### 1.1. Lo que EXISTE y funciona

| Componente | Estado | Calidad Estimada |
|-----------|--------|-----------------|
| **Modelos Django** (Visitante, Visita, Carnet, Estacionamiento, AlertaWhatsApp, Auditoria, Incidente) | ✅ Implementados | 85% — sólidos pero con gaps |
| **SedeModelBase + RLS Middleware** | ✅ Implementado | 90% — bien diseñado |
| **Rust Worker** (alertas WhatsApp, circuit breaker, Redis queue, Prometheus) | ✅ Implementado | 90% — robusto |
| **Docker Compose** (postgres, redis, backend, rust, frontend, nginx) | ✅ Configurado | 85% — falta Celery |
| **Health checks** (simple + comprehensive) | ✅ Implementados | 90% |
| **Views de Visitantes** (pre-registro, check-in, check-out, foto) | ✅ Implementadas | 80% |
| **Views de Carnets** (CRUD + lote + disponibles) | ✅ Implementadas | 80% |
| **AuditLog** (Auditoria + Incidente models) | ✅ Modelos listos | 70% — falta decorador unificado |
| **Observabilidad** (Prometheus, JSON logger, RequestIdMiddleware) | ✅ Implementado | 85% |
| **OpenAPI / Swagger** (drf-spectacular) | ✅ Configurado | 75% |
| **Frontend base** (React 18 + Vite + Tailwind + Zustand) | ✅ Scaffolding | 10% — solo página base |
| **Tenants** (Organizacion, Sede, Departamento, Usuario) | ✅ Implementados | 85% |

### 1.2. Lo que NO EXISTE (gaps confirmados por código)

| Gap | Impacto | Módulo |
|-----|---------|--------|
| ❌ **Celery + Worker** no está en docker-compose ni en requirements | 🔴 Crítico | Transversal |
| ❌ **Views de Parking** — `parking/urls.py` y `parking/views.py` están vacíos | 🔴 Crítico | Parking |
| ❌ **Views de Audit** — `audit/urls.py` sin endpoints operativos | 🔴 Alto | Audit |
| ❌ **Serializers de Parking** — no existen | 🔴 Crítico | Parking |
| ❌ **Frontend real** — solo página de bienvenida estática | 🔴 Crítico | Frontend |
| ❌ **Sistema de autenticación frontend** — no hay login UI, ni interceptor JWT | 🔴 Crítico | Frontend |
| ❌ **F-01 Libro de Novedades** — app `novedades` no creada | 🟠 Alto | Novedades |
| ❌ **F-02 Design System / Temas** — app `branding` no creada | 🟠 Alto | Branding |
| ❌ **F-03 Croquis Estacionamiento** — `PuestoEstacionamiento` no existe | 🟠 Medio | Parking |
| ❌ **F-04 Reportes / Dashboard** — app `reportes` no creada | 🟠 Medio | Reportes |
| ❌ **Tests automatizados** — `pytest.ini` existe pero sin tests para visitors/badges/parking | 🟠 Alto | QA |
| ❌ **Email backend** configurado en settings para reportes programados | 🟡 Medio | Reportes |
| ❌ **ConfiguracionSede** referenciada en views.py pero modelo no visible en tenants | 🟡 Medio | Tenants |
| ❌ **AreaSede** referenciada en F-01 pero no existe en BD | 🟡 Medio | Tenants |
| ❌ **Modelo Vehiculo** separado (actualmente fusionado en Estacionamiento) | 🟡 Medio | Parking |

---

## 2. Inventario de Gaps Críticos

### 🔴 P0 — Bloquean la operación del MVP

| ID | Gap | Por qué bloquea | Solución |
|----|-----|----------------|---------|
| **G-01** | Celery ausente del stack | Sin Celery no hay purga de fotos, alertas de parking ni reportes automáticos | Agregar `celery`, `django-celery-beat`, `django-celery-results` a requirements + docker-compose |
| **G-02** | Frontend sin pantallas reales | El sistema no es usable por ningún rol | Implementar páginas: Login, Dashboard, Recepción, Check-in, Visitantes |
| **G-03** | Parking sin views/serializers | Endpoint `/api/sedes/{id}/estacionamiento/` retorna 404 | Crear `parking/views.py`, `parking/serializers.py` completos |
| **G-04** | No hay sistema de login en frontend | Sin JWT flow no hay acceso a ninguna función | Implementar AuthContext, interceptor Axios, rutas protegidas |

### 🟠 P1 — Bloquean la completitud del MVP

| ID | Gap | Por qué bloquea | Solución |
|----|-----|----------------|---------|
| **G-05** | Tests de visitors/badges/parking ausentes | Sin tests, los cambios rompen silenciosamente | Sprint de tests (meta ≥ 70% coverage) |
| **G-06** | AuditLog sin API de consulta | El `auditor` no puede ver logs desde la UI | Completar `audit/views.py` con endpoints de consulta |
| **G-07** | `ConfiguracionSede` referenciada pero sin confirmar modelo | Puede causar ImportError en producción | Verificar y crear si falta |
| **G-08** | Decorador de auditoría duplicado | `registrar_auditoria()` está repetida en visitors/views.py y badges/views.py | Centralizar en `core.audit` usando el ya existente `audit.py` |

### 🟡 P2 — Deuda técnica que complica el futuro

| ID | Gap | Impacto futuro | Solución |
|----|-----|---------------|---------|
| **G-09** | `get_redis_client()` duplicado en visitors y badges | Si cambia la URL de Redis, hay que editar múltiples archivos | Centralizar en `core/redis_client.py` |
| **G-10** | Parking usa texto libre (`zona`, `nivel`, `plaza_numero`) | F-03 (Croquis) requiere migración de datos | Planificar la migración antes de tener datos reales en producción |
| **G-11** | Frontend no tiene estructura de carpetas (solo `src/App.tsx`) | Escalar el frontend será caótico | Establecer estructura antes de crear cualquier página |
| **G-12** | Sin `.gitattributes` para git-crypt de docs/eventos | F-01 planifica usar git-crypt | Configurar ahora para no reescribir el historial de git |
| **G-13** | Sin variables de entorno para features futuras | Al agregar F-01/F-02/F-03 habrá muchas variables sin documentar | Actualizar `.env.example` por módulo |

---

## 3. Análisis Profundo por Módulo

### 3.1. `core` — Calificación: 88/100 ✅

**Fortalezas:**
- `SedeModelBase` con `SedeScopedManager` bien diseñado; la separación `objects` (scoped) vs `all_objects` (global) es correcta.
- `RequestIdMiddleware` + `SedeEnforcementMiddleware` en cadena correcta.
- `crypto.py` para AES-256-GCM ya disponible (reutilizable en F-01 adjuntos y F-02 logos).
- `config_resolver.py` disponible (mencionado en F-01).
- `metrics.py` con funciones de Prometheus.

**Gaps:**
- `audit.py` existe (decorador `@audit_action`) pero NO está siendo usado; visitors y badges implementaron su propio `registrar_auditoria()`.
- Falta `core/redis_client.py` centralizado.
- Falta `core/email_service.py` para F-04 reportes programados.

**Recomendación:** Refactorizar visitors y badges para usar `@audit_action` de `core.audit`. Crear `core/redis_client.py`. Coste: 1 día.

---

### 3.2. `tenants` — Calificación: 82/100 ✅

**Fortalezas:**
- Modelo `Organizacion → Sede → Departamento → Usuario` bien estructurado con RBAC (`rol_global` + `UsuarioSede`).
- `views_auth.py` y `views_branding.py` existen (el branding de F-02 puede tener base aquí).
- Argon2 como hasher por defecto — excelente.

**Gaps:**
- `ConfiguracionSede` referenciada en `visitors/views.py` pero no encontrada en el modelo de tenants visible — **riesgo de ImportError**.
- Sin `AreaSede` (requerida por F-01 Libro de Novedades).
- `views_branding.py` existe pero su contenido es desconocido — puede solaparse con la app `branding` de F-02.

**Recomendación:** Verificar `ConfiguracionSede`. Agregar `AreaSede` a tenants (no como app separada). Revisar `views_branding.py` antes de crear app `branding`.

---

### 3.3. `visitors` — Calificación: 80/100 ✅

**Fortalezas:**
- Lógica de check-in con foto (cifrado AES-256-GCM), check-out, pre-registro completas.
- Uso de `@transaction.atomic`, `select_related`, streams para fotos.
- Modelo `Visita` bien normalizado con estados y FK correctos.

**Gaps:**
- `registrar_auditoria()` duplicada — no usa `core.audit`.
- `get_redis_client()` duplicada — no usa cliente centralizado.
- Falta endpoint de **búsqueda avanzada** (filtros por fecha, estado, departamento, DNI).
- Sin paginación configurable (usa DRF default).
- `update_active_visitas()` importada de `core.metrics` — bien, pero sin tests.

**Recomendación:** Refactorizar la duplicación, agregar filtros avanzados con `django-filter` (ya planificado en F-01).

---

### 3.4. `badges` — Calificación: 78/100 ✅

**Fortalezas:**
- CRUD completo de carnets con estados bien definidos.
- Lote de carnets (batch create) disponible.
- Integración con `Auditoria` y `Visita`.

**Gaps:**
- Misma duplicación de `registrar_auditoria()` y `get_redis_client()`.
- Sin endpoint de reportes de carnets por estado (necesario para R-03 de F-04).
- El modelo `Carnet` no tiene `descripcion` ni historial de cambios de estado — dificulta auditoría.

**Recomendación:** Agregar `HistorialCarnet` model con signals para registrar cada cambio de estado. Coste: 1 sprint.

---

### 3.5. `parking` — Calificación: 35/100 ⚠️

**Fortalezas:**
- Modelo `Estacionamiento` con campos básicos correctos.
- Hereda de `SedeModelBase` correctamente.

**Gaps (críticos):**
- `urls.py` y `views.py` **existen pero están vacíos** — el endpoint retorna 404.
- Sin `serializers.py`.
- Sin restricción de doble asignación (puede asignarse el mismo `plaza_numero` dos veces).
- Texto libre en `zona`, `nivel`, `plaza_numero` — incompatible con F-03.
- Sin integración con el Rust Worker para alertas de permanencia.

**Recomendación P0:** Crear `parking/views.py` + `parking/serializers.py` completos antes de ir a producción. Es el módulo más rezagado del MVP.

---

### 3.6. `alerts` — Calificación: 85/100 ✅

**Fortalezas:**
- Modelo `AlertaWhatsApp` completo con estados, reintentos, `meta_message_id`.
- `AlertaVerifyView` implementada para el Rust Worker.
- Rust Worker con circuit breaker, Prometheus, Redis ZSET queue.

**Gaps:**
- Sin endpoint para listar alertas activas desde la UI.
- Sin endpoint para **resolución manual** de alertas (`RESUELTA_MANUAL`).
- El Rust Worker verifica solo carnets — **no tiene lógica de parking aún**.

**Recomendación:** Completar `alerts/views.py` con endpoints de listado y resolución manual. Extender el Rust Worker para alertas de parking en v1.5.

---

### 3.7. `audit` — Calificación: 60/100 ⚠️

**Fortalezas:**
- Modelo `Auditoria` completo e inmutable.
- Modelo `Incidente` con severidades.
- Existe `core/audit.py` con decorador.

**Gaps:**
- `audit/views.py` y `audit/urls.py` están registrados pero sin endpoints reales de consulta.
- El decorador `@audit_action` de `core/audit.py` no está siendo usado en ningún módulo.
- Sin endpoint de exportación del AuditLog (necesario para R-07 de F-04).
- Sin filtros de búsqueda en el AuditLog.

**Recomendación:** Completar `audit/views.py` con endpoints de listado/filtrado y exportación CSV. Migrar todos los módulos a usar `@audit_action`.

---

### 3.8. Frontend — Calificación: 10/100 🔴

**Fortalezas:**
- Stack correcto: React 18 + Vite + TypeScript + Tailwind + Zustand + Lucide.
- Configuración base lista.

**Gaps (todos críticos):**
- Solo existe `App.tsx` con una página estática de bienvenida.
- Sin páginas: Login, Dashboard, Recepción, Check-in, Visitantes, Carnets, Estacionamiento.
- Sin autenticación JWT (interceptor Axios, refresh token, rutas protegidas).
- Sin estructura de carpetas escalable.
- Sin Design System (hardcodes de colores `blue-900`).
- Sin ningún componente reutilizable.
- Sin manejo de errores de API.
- Sin estado global configurado (Zustand instalado pero no usado).

**Recomendación:** El frontend necesita ser construido desde cero con la estructura correcta. Es la tarea más grande del proyecto en términos de horas-desarrollo.

---

### 3.9. Rust Worker — Calificación: 90/100 ✅

**Fortalezas:**
- Arquitectura sólida: módulos `config`, `domain`, `health`, `metrics`, `redis`, `verification`, `whatsapp`.
- Circuit breaker implementado.
- Prometheus + health server en Axum.
- Multi-cuenta WhatsApp por sede.
- Backoff exponencial.

**Gaps menores:**
- Solo maneja alertas de carnets — parking y novedades críticas deberán extenderse.
- Sin tests de integración del worker.

---

## 4. Recomendaciones de Mejora Transversales

### REC-01 — Centralizar la función de auditoría (URGENTE)

```python
# PROBLEMA ACTUAL: registrar_auditoria() duplicada en visitors/views.py y badges/views.py

# SOLUCIÓN: Usar el decorador ya existente en core/audit.py en TODOS los módulos
from apps.core.audit import audit_action

@audit_action('visita.check_in')   # ← Usar esto
class CheckInView(APIView):
    ...
```

**Beneficio:** Un solo punto de mantenimiento, coherencia en el AuditLog, garantía de que toda acción queda registrada.

---

### REC-02 — Centralizar el cliente Redis

```python
# Crear: backend/apps/core/redis_client.py
import redis
from django.conf import settings
from functools import lru_cache

@lru_cache(maxsize=1)
def get_redis() -> redis.Redis:
    return redis.from_url(settings.REDIS_URL, decode_responses=True)
```

**Beneficio:** Un solo cliente Redis con conexión lazy; evita la duplicación actual en visitors y badges.

---

### REC-03 — Agregar Celery al docker-compose (URGENTE)

```yaml
# Agregar a docker-compose.yml

  celery-worker:
    build: { context: ., dockerfile: docker/backend/Dockerfile }
    command: celery -A config worker -l info -c 4
    depends_on: [postgres, redis, backend]
    env_file: [.env]
    networks: [scgv_internal]

  celery-beat:
    build: { context: ., dockerfile: docker/backend/Dockerfile }
    command: celery -A config beat -l info --scheduler django_celery_beat.schedulers:DatabaseScheduler
    depends_on: [postgres, redis, backend]
    env_file: [.env]
    networks: [scgv_internal]
```

**Beneficio:** Habilita purga de fotos, alertas de parking, reportes automáticos (F-04), refresh de vistas materializadas.

---

### REC-04 — Estructura de carpetas del Frontend

```
frontend/src/
├── design/
│   └── tokens.ts               ← F-02: CSS Custom Properties
├── context/
│   ├── AuthContext.tsx          ← JWT + estado del usuario logueado
│   └── ThemeContext.tsx         ← F-02: tema activo
├── hooks/
│   ├── useAuth.ts
│   ├── useTheme.ts
│   └── useSede.ts
├── lib/
│   ├── axios.ts                 ← Instancia Axios con interceptor JWT
│   └── queryClient.ts          ← (futuro: React Query)
├── components/
│   ├── ui/                      ← F-02: Design System base
│   │   ├── Button.tsx
│   │   ├── Card.tsx
│   │   ├── Badge.tsx
│   │   ├── Input.tsx
│   │   └── Modal.tsx
│   └── layout/
│       ├── AppLayout.tsx        ← Sidebar + Header + content area
│       ├── AppHeader.tsx
│       └── Sidebar.tsx
├── pages/
│   ├── auth/
│   │   └── LoginPage.tsx
│   ├── dashboard/
│   │   └── DashboardPage.tsx
│   ├── reception/
│   │   ├── ReceptionPage.tsx
│   │   ├── CheckInPage.tsx
│   │   └── CheckOutPage.tsx
│   ├── visitors/
│   │   └── VisitorsPage.tsx
│   ├── badges/
│   │   └── BadgesPage.tsx
│   ├── parking/
│   │   ├── ParkingPage.tsx
│   │   └── CroquisPage.tsx      ← F-03
│   ├── novedades/
│   │   └── NovedadesPage.tsx    ← F-01
│   └── reports/
│       └── ReportsPage.tsx      ← F-04
├── stores/
│   ├── authStore.ts             ← Zustand: usuario + JWT
│   └── sedeStore.ts             ← Zustand: sede activa
├── App.tsx                      ← Router principal
└── main.tsx                     ← bootstrapTheme() + ReactDOM
```

---

### REC-05 — Agregar `django-filter` y paginación consistente

```python
# requirements.txt — agregar:
django-filter>=23.x

# settings.py — actualizar REST_FRAMEWORK:
REST_FRAMEWORK = {
    'DEFAULT_FILTER_BACKENDS': ['django_filters.rest_framework.DjangoFilterBackend'],
    'DEFAULT_PAGINATION_CLASS': 'apps.core.pagination.SedePagination',
    'PAGE_SIZE': 25,
}
```

**Beneficio:** Filtros avanzados en todos los listados (visitantes, novedades, reportes) con un solo decorador.

---

### REC-06 — Usar `HistorialCarnet` para trazabilidad de carnets

```python
# badges/models.py — agregar:
class HistorialCarnet(SedeModelBase):
    carnet       = models.ForeignKey(Carnet, on_delete=models.CASCADE, related_name='historial')
    estado_antes = models.CharField(max_length=20, choices=Carnet.ESTADOS)
    estado_despues = models.CharField(max_length=20, choices=Carnet.ESTADOS)
    motivo       = models.TextField(blank=True)
    operador     = models.ForeignKey('tenants.Usuario', on_delete=models.SET_NULL, null=True)
    
    class Meta(SedeModelBase.Meta):
        db_table = 'historial_carnet'
        ordering = ['-creado_en']
```

**Beneficio:** Permite auditar cada cambio de estado de un carnet (disponible → asignado → extraviado, etc.). Requerido por R-03 de F-04.

---

### REC-07 — Estrategia de testing (Deuda técnica crítica)

El proyecto tiene `pytest.ini` y `requirements-test.txt` pero sin cobertura real en los módulos principales.

**Meta mínima antes de producción:**

| Módulo | Cobertura mínima | Tipos de test |
|--------|-----------------|--------------|
| `core` (models, middleware, audit) | 85% | Unit |
| `visitors` (pre-registro, check-in, check-out) | 80% | Integration |
| `badges` (CRUD, estados) | 75% | Integration |
| `parking` (asignación, liberación) | 80% | Integration + Concurrencia |
| `alerts` (verify, listado) | 70% | Integration |
| `audit` (log, filtros) | 70% | Unit |
| F-01 novedades | 80% | Unit + Integration |
| F-02 branding | 70% | Unit |

---

## 5. Mapa de Dependencias Técnicas

```mermaid
flowchart TD
    subgraph INFRA["🔧 Infraestructura (ya existe)"]
        PG[("PostgreSQL 16\nRLS + Schemas")]
        REDIS[("Redis 7.2\nQueues + Cache")]
        NGINX["Nginx\nTLS + Proxy"]
        DOCKER["Docker Compose\n6 servicios"]
    end

    subgraph CORE["🏗️ Core (implementado ~85%)"]
        COREMOD["core/models.py\nUUIDModel, SedeModelBase"]
        MIDDLEWARE["SedeEnforcementMiddleware\nRequestIdMiddleware"]
        AUDIT_DEC["core/audit.py\n@audit_action (sin usar)"]
        CRYPTO["core/crypto.py\nAES-256-GCM"]
        METRICS["core/metrics.py\nPrometheus"]
    end

    subgraph MVP["📦 MVP v1.0 (implementado ~75%)"]
        TENANTS["tenants\nOrg, Sede, Depto, Usuario ✅"]
        VISITORS["visitors\nVisitante, Visita ✅\n+ fotos cifradas ✅"]
        BADGES["badges\nCarnet CRUD ✅"]
        PARKING_B["parking\nModelo ✅ / Views ❌"]
        ALERTS["alerts\nAlertaWhatsApp ✅"]
        RUST["rust-alertas\nWorker completo ✅"]
        AUDIT_B["audit\nModelos ✅ / API ❌"]
    end

    subgraph V15["🚀 v1.5 Features (no implementadas)"]
        F01["F-01\nLibro Novedades"]
        F02["F-02\nDesign System"]
        F03["F-03\nCroquis Parking"]
        F04["F-04\nReportes Dashboard"]
        CELERY["Celery\nWorker + Beat ❌"]
    end

    subgraph FE["🖥️ Frontend (10% — solo scaffolding)"]
        AUTH_FE["Auth (JWT)\nLogin ❌"]
        DASH_FE["Dashboard ❌"]
        RECEP_FE["Recepción ❌"]
        CROQUIS_FE["Croquis SVG ❌"]
        REPORT_FE["Reportes UI ❌"]
    end

    %% Core apoya todo
    COREMOD --> TENANTS
    COREMOD --> VISITORS
    COREMOD --> BADGES
    COREMOD --> PARKING_B

    %% MVP depende de infra
    TENANTS --> VISITORS
    VISITORS --> BADGES
    VISITORS --> PARKING_B
    BADGES --> ALERTS
    ALERTS --> RUST
    REDIS --> RUST
    REDIS --> CELERY

    %% Features dependen de MVP
    PARKING_B --> F03
    VISITORS --> F01
    VISITORS --> F04
    BADGES --> F04
    PARKING_B --> F04
    F01 --> F04
    F03 --> F04

    %% Celery transversal
    CELERY --> F01
    CELERY --> F02
    CELERY --> F04

    %% Frontend depende de todo
    AUTH_FE --> DASH_FE
    DASH_FE --> RECEP_FE
    F02 --> RECEP_FE
    F03 --> CROQUIS_FE
    F04 --> REPORT_FE
```

---

## 6. Plan de Integración Modular

> [!IMPORTANT]
> El plan está organizado en **Módulos independientes** que pueden desarrollarse en paralelo una vez cumplidos sus prerequisitos. Cada módulo tiene un equipo/desarrollador sugerido y sus dependencias claras.

---

### 🔴 MÓDULO 0 — Prerequisitos y Deuda Técnica
**Duración:** 1 semana | **Prerequisito de:** Todo lo demás

| Tarea | Descripción | Días | Responsable |
|-------|-------------|------|-------------|
| **M0-T01** | Agregar Celery worker + beat a docker-compose.yml y requirements.txt | 0.5 | DevOps |
| **M0-T02** | Centralizar `get_redis_client()` en `core/redis_client.py` y refactorizar visitors + badges | 0.5 | Backend |
| **M0-T03** | Migrar `registrar_auditoria()` duplicada al decorador `@audit_action` de `core/audit.py` | 1 | Backend |
| **M0-T04** | Verificar `ConfiguracionSede` y crear si falta (sin romper imports) | 0.5 | Backend |
| **M0-T05** | Crear `AreaSede` en `tenants/models.py` + migración | 0.5 | Backend |
| **M0-T06** | Establecer estructura de carpetas del frontend (`design/`, `context/`, `hooks/`, `lib/`, `components/`, `pages/`, `stores/`) | 0.5 | Frontend |
| **M0-T07** | Implementar interceptor Axios con JWT (refresh automático) | 1 | Frontend |
| **M0-T08** | Actualizar `.env.example` con todas las variables de F-01, F-02, F-03, F-04 | 0.5 | DevOps |

---

### 🔴 MÓDULO 1 — Completar MVP Backend
**Duración:** 2 semanas | **Prerequisito:** M0 completo

#### 1A. Parking API (P0)

| Tarea | Descripción | Días |
|-------|-------------|------|
| **M1A-T01** | Crear `parking/serializers.py` (EstacionamientoSerializer, CreateSerializer, etc.) | 1 |
| **M1A-T02** | Crear `parking/views.py` completo: list, create (con check de plaza libre), retrieve, liberar | 2 |
| **M1A-T03** | Agregar `UniqueConstraint` para `(sede, plaza_numero)` cuando `estado=OCUPADO` (migración) | 0.5 |
| **M1A-T04** | Integrar `audit_action` en todas las operaciones de parking | 0.5 |
| **M1A-T05** | Tests de integración: asignación, liberación, colisión concurrente | 1 |

#### 1B. Audit API

| Tarea | Descripción | Días |
|-------|-------------|------|
| **M1B-T01** | Crear `audit/views.py`: list (con filtros fecha, accion, usuario, sede), retrieve, exportar CSV | 1.5 |
| **M1B-T02** | Crear `audit/serializers.py` para Auditoria e Incidente | 0.5 |
| **M1B-T03** | Agregar `Incidente`: endpoint create (rol seguridad) y list (auditor) | 0.5 |
| **M1B-T04** | Tests de acceso por rol | 0.5 |

#### 1C. Alerts API (completar)

| Tarea | Descripción | Días |
|-------|-------------|------|
| **M1C-T01** | Crear endpoints en `alerts/views.py`: list activas, detail, resolver manualmente | 1 |
| **M1C-T02** | Crear `alerts/serializers.py` | 0.5 |
| **M1C-T03** | Tests de resolución y listado | 0.5 |

---

### 🔴 MÓDULO 2 — Frontend Core (Auth + Layout + Recepción)
**Duración:** 3 semanas | **Prerequisito:** M0 completo, MVP Backend funcional

| Tarea | Descripción | Días |
|-------|-------------|------|
| **M2-T01** | `AuthContext.tsx` + `authStore.ts`: JWT login, refresh, logout, persistencia en localStorage | 2 |
| **M2-T02** | `LoginPage.tsx`: formulario, validación, manejo de errores | 1 |
| **M2-T03** | `AppLayout.tsx` + `Sidebar.tsx` + `AppHeader.tsx`: estructura base con navegación | 2 |
| **M2-T04** | Rutas protegidas (`PrivateRoute`) y redirección por rol | 1 |
| **M2-T05** | `DashboardPage.tsx`: KPIs básicos (visitantes hoy, carnets asignados, alertas activas) | 2 |
| **M2-T06** | `ReceptionPage.tsx`: búsqueda de visita por DNI/código, check-in rápido | 2 |
| **M2-T07** | `CheckInPage.tsx`: formulario completo con captura de foto (webcam/tablet) | 3 |
| **M2-T08** | `CheckOutPage.tsx`: búsqueda + devolución de carnet + liberación de parking | 1.5 |
| **M2-T09** | `VisitorsPage.tsx`: lista paginada con filtros | 1.5 |
| **M2-T10** | `BadgesPage.tsx`: inventario de carnets con estados y batch create | 1.5 |
| **M2-T11** | Manejo global de errores de API (interceptor respuesta Axios) | 0.5 |

---

### 🟠 MÓDULO 3 — F-02 Design System + Temas
**Duración:** 2 semanas | **Prerequisito:** M0, M2-T01 (estructura frontend establecida)

| Tarea | Descripción | Días |
|-------|-------------|------|
| **M3-T01** | Crear `design/tokens.ts` + `applyTheme()` + `tailwind.config.js` actualizado | 1 |
| **M3-T02** | Crear app Django `branding` con modelos `TemaOrganizacion` + `TemaSede` | 1 |
| **M3-T03** | API branding: `/api/branding/active/` (público) + CRUD admin | 1 |
| **M3-T04** | Integración `bootstrapTheme()` en `main.tsx` antes del render | 0.5 |
| **M3-T05** | `ThemeContext.tsx` + `useTheme.ts` hook | 0.5 |
| **M3-T06** | Refactorizar todos los componentes existentes a usar tokens (eliminar hardcodes) | 1 |
| **M3-T07** | Componentes UI base del Design System: `Button`, `Card`, `Badge`, `Input`, `Modal`, `Alert` | 2 |
| **M3-T08** | `ThemeAdminPanel.tsx`: color picker, logo upload, preview sandbox, modo oscuro | 2 |
| **M3-T09** | Caché Redis para `/api/branding/active/` + invalidación al guardar | 0.5 |
| **M3-T10** | Sanitización SVG de logos subidos | 0.5 |
| **M3-T11** | Tests: fallback de tema, cascada sede→org, validación contraste WCAG | 1 |

---

### 🟠 MÓDULO 4 — F-01 Libro de Novedades
**Duración:** 4 semanas | **Prerequisito:** M0, M1 (parking API), M3 (Design System)

| Tarea | Descripción | Días |
|-------|-------------|------|
| **M4-T01** | Crear app `novedades` con estructura de carpetas definida en F-01 | 0.5 |
| **M4-T02** | Modelos: `TurnoGuardia`, `EntradaNovedad`, `AdjuntoNovedad` + migraciones | 1.5 |
| **M4-T03** | `hash_service.py`: `entry_hash` SHA-256 + Merkle `seal_hash` + HMAC PDF | 2 |
| **M4-T04** | `permissions.py`: 6 clases RBAC granulares (usar archivos de `mejora-libro-novedades/`) | 0.5 |
| **M4-T05** | API CRUD: TurnoGuardia (open/close), EntradaNovedad (create/read), adjuntos | 2 |
| **M4-T06** | Lógica de inmutabilidad: bloqueo post-confirmación, Fe de Erratas | 1 |
| **M4-T07** | `pdf_service.py`: weasyprint + QR JWT + HMAC + branding dinámico (usar `mejora-libro-novedades/07`) | 2 |
| **M4-T08** | Endpoint público validación QR `/api/novedades/validate/{folio}/` | 0.5 |
| **M4-T09** | Tasks Celery: purga retención, alerta crítica, refresh PDF | 1.5 |
| **M4-T10** | `notification_service.py`: multi-canal (WhatsApp via Rust, Email, in-app) | 1 |
| **M4-T11** | Frontend `NovedadesPage.tsx`: panel turno activo, formulario nueva entrada, búsqueda | 3 |
| **M4-T12** | Frontend cierre de turno + preview PDF | 1 |
| **M4-T13** | 37 tests automatizados (usar `mejora-libro-novedades/05-tests-integridad.py`) | 2 |

---

### 🟠 MÓDULO 5 — F-03 Croquis de Estacionamiento
**Duración:** 3 semanas | **Prerequisito:** M1A (Parking API), M3 (Design System)

| Tarea | Descripción | Días |
|-------|-------------|------|
| **M5-T01** | Crear modelos `ZonaEstacionamiento` + `PuestoEstacionamiento` + `ReservaPuesto` | 1 |
| **M5-T02** | Script de migración de datos: `zona/nivel/plaza_numero` texto libre → FK PuestoEstacionamiento | 1.5 |
| **M5-T03** | Agregar `UniqueConstraint` y FK al modelo `Estacionamiento` existente | 0.5 |
| **M5-T04** | API de puestos: list, create, croquis, historial, posición (editor) | 1.5 |
| **M5-T05** | `asignar_puesto()` service con `SELECT FOR UPDATE` | 0.5 |
| **M5-T06** | API de reservas: create, list, cancel | 0.5 |
| **M5-T07** | Componente React `CroquisEstacionamiento.tsx` (SVG nativo): estados, colores, tooltips, zoom | 3 |
| **M5-T08** | Componente `EditorCroquis.tsx` (drag & drop de puestos) | 2 |
| **M5-T09** | `ParkingPage.tsx` integrada con croquis | 1 |
| **M5-T10** | Integración alerta de permanencia en Rust Worker o Celery | 1 |
| **M5-T11** | Tests: colisión concurrente, reservas, croquis API | 1.5 |

---

### 🟡 MÓDULO 6 — F-04 Reportes y Dashboard Ejecutivo
**Duración:** 3 semanas | **Prerequisito:** M2 (Frontend), M3 (Design System), datos de M1/M4/M5

| Tarea | Descripción | Días |
|-------|-------------|------|
| **M6-T01** | Crear app `reportes` + modelo `SuscripcionReporte` | 0.5 |
| **M6-T02** | Crear vistas materializadas en PostgreSQL: `visitas_diarias_mv`, `carnets_estado_mv` | 1 |
| **M6-T03** | Job Celery de refresh de vistas materializadas (cada 5 min) | 0.5 |
| **M6-T04** | API endpoints R-01 a R-07 con caché Redis diferenciado | 2 |
| **M6-T05** | Frontend `DashboardOperativo.tsx`: 4 KPI cards + gráfico de visitas por hora (Recharts) | 2 |
| **M6-T06** | `ReportePage.tsx`: selector período + filtros + visualización de reportes R-02, R-03 | 2 |
| **M6-T07** | `HeatmapChart.tsx`: mapa de calor día × hora | 1 |
| **M6-T08** | Generación asíncrona de PDF con Celery + matplotlib + weasyprint | 2 |
| **M6-T09** | Exportación CSV de reportes | 1 |
| **M6-T10** | Reportes programados: `SuscripcionReporte` + Celery Beat + email | 1.5 |
| **M6-T11** | R-06 multi-sede para super_admin | 1 |
| **M6-T12** | Tests: caché, aislamiento multi-sede, rendimiento < 5s | 1 |

---

## 7. Cronograma Unificado

```mermaid
flowchart LR
    M0["M0\nPrerequisitos\n1 sem"]
    M1A["M1A\nParking API\n1.5 sem"]
    M1B["M1B\nAudit API\n0.5 sem"]
    M1C["M1C\nAlerts API\n0.5 sem"]
    M2["M2\nFrontend Core\n3 sem"]
    M3["M3\nDesign System\n2 sem"]
    M4["M4\nNovedades F-01\n4 sem"]
    M5["M5\nCroquis F-03\n3 sem"]
    M6["M6\nReportes F-04\n3 sem"]
    
    M0 --> M1A
    M0 --> M1B
    M0 --> M1C
    M0 --> M2
    M2 --> M3
    M1A --> M3
    M3 --> M4
    M3 --> M5
    M1A --> M5
    M4 --> M6
    M5 --> M6
    M2 --> M6
```

### Tabla de Semanas

| Semanas | Módulo(s) en curso | Hito |
|---------|-------------------|------|
| **Sem 1** | M0 completo | Stack listo, Celery operativo, frontend estructurado |
| **Sem 2–3** | M1A + M1B + M1C + M2 (paralelo) | MVP Backend 100%, Frontend con auth y recepción básica |
| **Sem 4** | M2 (continúa) + M3 comienza | Pantallas de visitantes, carnets, dashboard básico |
| **Sem 5–6** | M3 completo + M2 finaliza | Design System operativo, hardcodes eliminados |
| **Sem 7–10** | M4 (Novedades) + M5 (Croquis) paralelo | F-01 y F-03 completos |
| **Sem 11–13** | M6 (Reportes Dashboard) | F-04 completo |
| **Sem 14** | Hardening global + pentest | Preparación producción |
| **Sem 15** | Piloto en staging | Deploy y validación con datos reales |
| **Sem 16** | Producción v1.5 | 🚀 |

**Duración total estimada: 16 semanas** con equipo de 2 desarrolladores backend + 1 desarrollador frontend.  
**Con equipo de 2 fullstack:** 20–22 semanas.

---

## 8. Criterios de Calidad (Definition of Done)

### Por módulo completado

| Criterio | Verificación |
|----------|-------------|
| **Tests** pasan al 100% sin saltar | `pytest --no-header -q` retorna 0 |
| **Cobertura** del módulo ≥ objetivo definido | `pytest --cov=apps.{modulo}` |
| **Linting** Python sin errores | `ruff check .` + `mypy --strict` |
| **Sin hardcodes** en frontend | Grep por `blue-\|slate-\|gray-` en JSX → 0 resultados |
| **Auditoría** de toda acción | Revisar AuditLog post-prueba |
| **Aislamiento multi-sede** verificado | Test de RLS breach para el módulo |
| **OpenAPI** actualizado | Schema generado sin warnings |
| **Docker** levanta sin errores | `docker compose up --build` → healthy |
| **Performance** cumple SLA | Test de carga p95 < límite definido |

### Checklist Pre-Producción Global

- [ ] Todos los endpoints tienen autenticación JWT (excepto los explícitamente públicos)
- [ ] `DEBUG=False` en producción
- [ ] Todas las variables de `.env.example` tienen documentación
- [ ] Backup de PostgreSQL configurado y probado
- [ ] Rotación de HMAC_KEY documentada y probada
- [ ] Rate limiting en Nginx para endpoints públicos (branding, QR validate)
- [ ] SSL/TLS configurado con certificado válido
- [ ] Monitoreo Prometheus + Grafana dashboard básico
- [ ] Plan de rollback documentado
- [ ] Capacitación del personal de guardia (F-01) y recepción (M2) completada

---

## 9. Riesgos Globales

| Riesgo | Probabilidad | Impacto | Plan de Mitigación |
|--------|-------------|---------|-------------------|
| **Deuda técnica del frontend** acumula más tiempo del estimado | Alta | Alto | Establecer la estructura M0-T06 el primer día; no agregar páginas antes de tener AuthContext |
| **Migración de datos de parking** (texto libre → FK) falla con datos en producción | Media | Crítico | Script de migración con rollback; ejecutar en staging primero con datos reales |
| **Celery mal configurado** causa pérdida silenciosa de tareas | Media | Alto | Tests de integración de cada Celery task; monitoreo de cola Redis |
| **RLS no cubre algún endpoint nuevo** | Baja | Crítico | Test de RLS breach obligatorio por módulo |
| **weasyprint no instala en Alpine Linux** (Docker) | Media | Medio | Cambiar base image a Debian slim para el contenedor del worker de PDF, o usar headless Chrome |
| **Recharts incompatible con weasyprint** para PDF | Alta | Medio | Usar matplotlib para gráficos en PDF (server-side), Recharts solo en la UI web |
| **Rust Worker** requiere extensión para alertas de parking/novedades | Baja | Medio | La extensión es modular (nuevo módulo en el dominio); no requiere reescritura |

---

## 10. Stack Tecnológico Definitivo

### Backend

| Componente | Tecnología | Versión | Estado |
|-----------|-----------|---------|--------|
| Framework | Django | 5.0.x | ✅ |
| API | DRF + SimpleJWT | 3.15.x | ✅ |
| DB | PostgreSQL | 16 | ✅ |
| Cache/Queue | Redis | 7.2 | ✅ |
| Task Queue | Celery + Beat | 5.x | ❌ Falta |
| Alertas | Rust + Tokio | 1.x | ✅ |
| Crypto | cryptography (AES-256-GCM) | 42.x | ✅ |
| Hashing | Argon2 | 23.x | ✅ |
| PDF | weasyprint | 62.x | ❌ Falta |
| QR | qrcode[pil] | 8.x | ❌ Falta |
| Filtros | django-filter | 23.x | ❌ Falta |
| Gráficos PDF | matplotlib | 3.9.x | ❌ Falta |
| Observabilidad | django-prometheus + json-logger | ✅ | ✅ |
| Docs API | drf-spectacular | 0.27.x | ✅ |

### Frontend

| Componente | Tecnología | Versión | Estado |
|-----------|-----------|---------|--------|
| Framework | React | 18.3.1 | ✅ |
| Bundler | Vite | 5.2.x | ✅ |
| Lenguaje | TypeScript | 5.4.x | ✅ |
| Estilos | Tailwind CSS | 3.4.x | ✅ |
| Estado | Zustand | 4.5.x | ✅ (sin usar) |
| HTTP | Axios | 1.7.x | ✅ (sin config JWT) |
| Router | React Router DOM | 6.x | ✅ |
| Iconos | Lucide React | 0.383.x | ✅ |
| Fechas | date-fns | 3.6.x | ✅ |
| Gráficos | Recharts | 2.12.x | ❌ Falta |
| DnD (Editor) | @dnd-kit/core | 6.x | ❌ Falta (M5) |
| Sanitización | DOMPurify | 3.x | ❌ Falta (M3) |

### Infraestructura

| Componente | Tecnología | Estado |
|-----------|-----------|--------|
| Contenedores | Docker + Compose | ✅ |
| Proxy | Nginx 1.25 (TLS 1.3) | ✅ |
| CI/CD | GitHub Actions | ✅ (skeleton) |
| Secretos | git-crypt | ✅ (.gitattributes) |
| Monitoreo | Prometheus | ✅ |

---

*Plan generado el 2026-11-27 basado en análisis directo del codebase. Actualizar al completar cada módulo. El estado real de cada componente puede variar; verificar siempre contra el código fuente antes de implementar.*
