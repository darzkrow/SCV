# 🎯 Puntos de Mejora Priorizados - Backend SCGV
## Clasificación por Impacto, Esfuerzo y Riesgo

**Metodología:** Matriz ICE (Impact × Confidence × Ease) adaptada + Risk-First  
**Baseline:** Evaluación 27/11/2026 vs Documentación Técnica Completa

---

## 1. Matriz de Priorización (Top 25)

| # | Mejora | Categoría | Impacto (1-10) | Esfuerzo (1-10) | Confianza (1-10) | ICE Score | Riesgo si No | Sprint Objetivo |
|---|--------|-----------|----------------|-----------------|------------------|-----------|--------------|-----------------|
| **1** | **JWT: Cambiar HS256 → RS256/Ed25519** | Seguridad Crítica | 10 | 3 | 10 | **300** | Crítico: Tokens forjables si SECRET_KEY filtrada | 0 |
| **2** | **Triggers SQL Auditoría Inmutable** | Seguridad Crítica | 10 | 2 | 10 | **200** | Crítico: Logs borrables, incumplimiento legal | 0 |
| **3** | **Índice Único Parcial Carnet Activo** | Seguridad/Integridad | 9 | 1 | 10 | **90** | Alto: Race condition carnet duplicado | 0 |
| **4** | **Sanitización Foto en View (Pillow re-encode + límites)** | Seguridad | 9 | 3 | 9 | **243** | Alto: RCE/DoS via upload malicioso | 1 |
| **5** | **Endpoint Check-in Transaccional (select_for_update)** | Funcionalidad Core | 10 | 4 | 9 | **360** | Crítico: Sin check-in no hay operación | 1 |
| **6** | **Endpoint Pre-registro + Validación DNI/E.164** | Funcionalidad Core | 9 | 3 | 9 | **243** | Crítico: Sin pre-registro no hay flujo | 1 |
| **7** | **Endpoint Check-out + Lógica Estado Carnet** | Funcionalidad Core | 9 | 3 | 9 | **243** | Crítico: Visitantes atrapados sin salida | 1 |
| **8** | **Rust Worker: Redis ZSET Consumer + Lua Atomic Pop** | Funcionalidad Core | 10 | 5 | 8 | **400** | Crítico: Alertas automáticas no existen | 2-3 |
| **9** | **Rust Worker: WhatsApp Client Meta API + Plantillas** | Funcionalidad Core | 10 | 5 | 7 | **350** | Crítico: Canal notificaciones roto | 2-3 |
| **10** | **Rust Worker: Backoff Exponencial (5/15/60 min)** | Fiabilidad | 8 | 3 | 8 | **192** | Alto: Spam WhatsApp, baneo número | 3 |
| **11** | **Test Suite: pytest + factory_boy + Coverage ≥80%** | Calidad/QA | 10 | 5 | 9 | **450** | Crítico: Sin confianza deploy, CI/CD roto | 1-2 |
| **12** | **Test RLS Breach (Intentar cross-sede → 0 rows)** | Seguridad/Calidad | 10 | 2 | 10 | **200** | Crítico: Fuga datos multi-tenant | 1 |
| **13** | **k6 Load Tests: Check-in, Búsqueda, Panel Seguridad** | Performance | 8 | 3 | 8 | **192** | Alto: Cuellos botella en producción | 3 |
| **14** | **Permisos RBAC Granulares por Rol/Sede** | Seguridad/Funcionalidad | 8 | 4 | 8 | **256** | Medio: Accesos indebidos operativos | 2 |
| **15** | **Validación DNI Venezolano (V/E/J/G/P) + E.164** | Calidad Datos | 7 | 2 | 9 | **126** | Medio: Datos sucios, duplicados | 1 |
| **16** | **Logging JSON Estructurado + Correlation ID** | Observabilidad | 7 | 3 | 9 | **189** | Medio: Debugging difícil en prod | 2 |
| **17** | **Job Purga Fotos Automático (Celery Beat)** | Legal/Compliance | 8 | 3 | 8 | **192** | Alto: Incumplimiento Art. 60 CRBV | 3 |
| **18** | **Métricas Prometheus (Django + Rust) + Health Checks** | Observabilidad | 7 | 2 | 9 | **126** | Medio: Ciego en producción | 2 |
| **19** | **OpenAPI Docs Enriquecidas (ejemplos, errors, auth)** | DX/Documentación | 6 | 2 | 9 | **108** | Bajo: Adopción API difícil | 2 |
| **20** | **Type Hints Completos + Pyright Strict** | Calidad Código | 6 | 3 | 8 | **144** | Bajo: Bugs tipos en runtime | 2 |
| **21** | **White-Label: BrandingConfig por Organización** | White-Label | 7 | 3 | 7 | **147** | Medio: No reutilizable multi-org | 3-4 |
| **22** | **White-Label: i18n Structure + Plantillas WhatsApp/Org** | White-Label | 7 | 4 | 7 | **196** | Medio: Hardcoded Venezuela | 3-4 |
| **23** | **White-Label: Onboarding API (Crear Org+Sede+Admin)** | White-Label | 6 | 3 | 8 | **144** | Bajo: Provisioning manual | 3 |
| **24** | **Rate Limiting DRF (complementar Nginx)** | Seguridad/DoS | 6 | 2 | 9 | **108** | Medio: Abuso API | 2 |
| **25** | **CI/CD Pipeline: SAST/SCA/Tests/Build/Deploy** | DevOps | 9 | 4 | 8 | **288** | Alto: Sin automatización calidad | 1-2 |

---

## 2. Categorización por Tipo de Mejora

### 🔴 SEGURIDAD CRÍTICA (Deben hacerse ANTES de cualquier deploy)

| # | Mejora | Archivos Afectados | Detalle Técnico |
|---|--------|-------------------|-----------------|
| 1 | **JWT Asimétrico** | `settings.py`, `docker/backend/entrypoint.sh`, `.env.example` | Generar par claves RSA/Ed25519; `SIMPLE_JWT['ALGORITHM']='RS256'`; `SIGNING_KEY`=private; `VERIFYING_KEY`=public; Rotación semestral |
| 2 | **Triggers Auditoría** | Nueva migración `RunSQL` en `apps/audit/migrations/` | `REVOKE UPDATE,DELETE ON auditoria TO scgv_app_user;` + `CREATE TRIGGER` con `RAISE EXCEPTION` |
| 3 | **Índice Carnet Activo** | Nueva migración `RunSQL` en `apps/visitors/migrations/` o `apps/badges/migrations/` | `CREATE UNIQUE INDEX uq_visita_activa_carnet ON visita (carnet_id) WHERE estado = 'EN_INSTALACIONES';` |
| 4 | **Sanitización Foto** | Nueva `apps/core/services/image_service.py` + View check-in | `Image.open()` → `verify()` → `thumbnail(1280,720)` → `convert('RGB')` → `save(WebP, quality=85)` → `AESGCMCryptoService.cifrar()` |

### 🟡 FUNCIONALIDAD CORE MVP (Endpoints Operativos)

| # | Endpoint | Método | Path | Lógica Clave |
|---|----------|--------|------|--------------|
| 5 | **Pre-registro** | POST | `/api/sedes/{sede_id}/visitas/pre-registro/` | Validar DNI único org + fecha/sede; generar `VIS-XXXXXX`; consentimiento obligatorio |
| 5b | **Cancelar/Modificar Pre-registro** | PATCH/DELETE | `/api/sedes/{sede_id}/visitas/{id}/` | Solo si `estado=PRE_REGISTRADO` |
| 6 | **Check-in** | POST (multipart) | `/api/sedes/{sede_id}/visitas/{id}/check-in/` | `select_for_update(carnet)` → validar `DISPONIBLE` → `carnet.estado=ASIGNADO` → `visita.estado=EN_INSTALACIONES` → `hora_entrada=now()` → foto sanitizada+cifrada → estacionamiento opcional |
| 7 | **Check-out** | POST | `/api/sedes/{sede_id}/visitas/{id}/check-out/` | Validar `estado_carnet IN (DEVUELTO,EXTRAVIADO,DAÑADO,RETENIDO)` → `visita.estado=FINALIZADA` → `hora_salida=now()` → `carnet.estado=DISPONIBLE` (si DEVUELTO) → `Incidente` si no devuelto |
| 7b | **Foto Visitante** | GET | `/api/sedes/{sede_id}/visitantes/{id}/foto/` | RBAC check (recepcion/seguridad/admin_sede/super_admin) → descifrar AES-GCM → stream `image/webp` + auditoría `VIEW_SENSITIVE` |
| 7c | **Carnets CRUD** | GET/POST/PATCH | `/api/sedes/{sede_id}/carnets/` | Listar (filtros estado), Crear lote, Cambiar estado, Asignar manual |
| 7d | **Estacionamiento** | POST/PATCH | `/api/sedes/{sede_id}/estacionamiento/` | Asignar plaza en check-in vehicular; Liberar en check-out |

### 🔵 RUST WORKER ALERTAS (Arquitectura Completa)

```
rust-alertas/src/
├── main.rs                 # Entry, signals, config loading
├── config.rs               # Config struct + Env + Django API fetch
├── redis/
│   ├── pool.rs             # ConnectionManager pool
│   └── queue.rs            # ZSET consumer: ZRANGEBYSCORE + Lua atomic pop
├── whatsapp/
│   ├── client.rs           # reqwest Client + Meta Cloud API
│   ├── templates.rs        # Template registry por sede (cache TTL)
│   └── backoff.rs          # ExponentialBackoffScheduler
├── domain/
│   ├── alert.rs            # Alerta entity + StateMachine
│   └── sede.rs             # SedeConfig cache (tiempo_gracia, phone_id, token)
├── verification.rs         # HTTP call a Django /api/internal/alertas/{id}/verify/
├── metrics.rs              # Prometheus metrics (counter, histogram, gauge)
└── health.rs               # /health endpoint + Redis ping
```

**Flujo Principal:**
1. Tick cada 5s → `ZRANGEBYSCORE alertas:{sede_id}:programadas -inf +inf LIMIT 50`
2. Para cada alerta: Lua script `EVAL` para mover a `en_proceso` atómicamente
3. Verificar en Django si carnet ya devuelto (`GET /api/internal/alertas/{id}/verify/`)
4. Si no devuelto: Cargar config sede (plantilla, phone_id, token) → Renderizar payload
5. `POST https://graph.facebook.com/v18.0/{phone_id}/messages` con template
6. Si 200: Marcar `ENVIADA` en Django + Redis `resueltas` + `meta_message_id`
7. Si 429/5xx: Re-agendar en ZSET con `backoff(intento)` + incrementar `intentos`
8. Si 400 (token/tel inválido): Marcar `FALLIDA` + `Incidente` + alerta seguridad
9. Si `intentos >= max_intentos`: Marcar `FALLIDA` + notificar admin sede

### 🟢 CALIDAD, TESTING, OBSERVABILIDAD

| # | Mejora | Herramientas | Métrica Objetivo |
|---|--------|--------------|------------------|
| 11 | Test Suite | `pytest`, `pytest-django`, `factory_boy`, `coverage`, `pytest-mock` | ≥80% coverage; 0 flaky; RLS breach tests obligatorios |
| 12 | RLS Breach Tests | Tests custom `test_rls_isolation.py` | `assert Visita.objects.count() == 0` sin `X-Sede-Id` |
| 13 | k6 Load Tests | `k6` scripts en `tests/load/` | p95 check-in <1.5s @ 30 VUs; 0% errores 5xx |
| 16 | Structured Logging | `python-json-logger`, `structlog` | JSON con `request_id`, `user_id`, `sede_id`, `action`, `duration_ms` |
| 17 | Purga Fotos | `django-celery-beat`, management command `purge_expired_photos` | Ejecución diaria 03:00; Dry-run mode; Preserva incidentes abiertos |
| 18 | Prometheus Metrics | `django-prometheus`, `prometheus-client` (Rust) | `/metrics` expuesto; `django_http_requests_total`, `db_queries`, `cache_hits` |
| 19 | OpenAPI Docs | `drf_spectacular` + `@extend_schema` en serializers/views | Ejemplos request/response; Códigos error; Auth schemes; Tags por módulo |

---

## 3. Quick Wins (Alto Impacto, Bajo Esfuerzo - < 1 día cada uno)

| # | Quick Win | Archivo | Cambio |
|---|-----------|---------|--------|
| QW-1 | Añadir `db_index=True` a `Visita.estado`, `Visita.fecha_cita`, `Carnet.estado` | `models.py` | Mejorar queries panel seguridad |
| QW-2 | `select_related('visitante', 'departamento', 'carnet')` en `VisitasActivasListView` | `visitors/views.py` | Evitar N+1 queries |
| QW-3 | `prefetch_related('sedes_asignadas__sede')` en `CustomTokenObtainPairSerializer` | `tenants/serializers.py` | Optimizar login |
| QW-4 | Añadir `X-Request-Id` header propagation en middleware | `core/middleware.py` | Trazabilidad end-to-end |
| QW-5 | `ReadOnlyModelViewSet` para `Auditoria` (solo list/retrieve) | `audit/views.py` + `urls.py` | Exponer auditoría a auditores |
| QW-6 | Validar `Content-Type: multipart/form-data` en check-in view | Nueva view | Rechazar JSON en subida foto |
| QW-7 | `unique_together` / `UniqueConstraint` en `UsuarioSede` ya existe ✓ | - | Verificar migración aplicada |
| QW-8 | Añadir `help_text` y `verbose_name` completos en todos los modelos | `models.py` | Mejora admin Django + OpenAPI |
| QW-9 | `corsheaders` permitir `X-Request-Id` header | `settings.py` | Ya está en `CORS_ALLOW_HEADERS` ✓ |
| QW-10 | `.env.example` completo con todos los secrets necesarios | Raíz proyecto | Documentar configuración |

---

## 4. Mejoras Arquitectónicas (Mediano Plazo - Post-MVP)

| # | Mejora | Descripción | Beneficio |
|---|--------|-------------|-----------|
| A1 | **Event Sourcing / CQRS para Auditoría** | Separar comando (escritura) de consulta; log inmutable en Kafka/EventStore | Escalabilidad auditoría, replay, analytics |
| A2 | **WebSockets / Server-Sent Events** | Tiempo real para panel seguridad (visitas activas, alertas) | UX recepción/seguridad sin polling |
| A3 | **Celery para Tareas Asíncronas Django** | Purga fotos, reportes programados, notificaciones email, sync externo | Desacoplar request-response |
| A4 | **API Versioning (`/api/v1/`)** | Preparar para breaking changes futuros | Evolución sin romper clientes |
| A5 | **Feature Flags (LaunchDarkly/Unleash)** | Rollout gradual, kill switches, A/B testing | Seguridad deploy, experimentación |
| A6 | **Multi-region / Read Replicas** | Réplicas lectura para reportes cross-sede | Performance consolidados, DR |
| A7 | **GraphQL Gateway (Opcional)** | Unificar REST + consultas flexibles para dashboards | Flexibilidad frontend/reportes |
| A8 | **Service Mesh (Istio/Linkerd)** | mTLS, traffic splitting, observabilidad nativa | Seguridad red, resiliencia |

---

## 5. Métricas de Seguimiento de Mejoras

| KPI | Baseline Actual | Objetivo Sprint 1 | Objetivo Sprint 4 | Objetivo Go-Live |
|-----|-----------------|-------------------|-------------------|------------------|
| **Cobertura Tests** | 0% | 40% | 75% | ≥80% |
| **RLS Breach Tests** | 0 | 5 (core models) | 15 (all models) | 100% models |
| **Endpoints Operativos** | 4 (health, login, sedes, buscar) | 8 (+pre-reg, check-in, check-out, foto) | 15 (+CRUD carnets, parking, alertas, auditoría) | 20+ |
| **Rust Worker Funcionalidad** | 0% (heartbeat) | 30% (ZSET consumer) | 80% (WhatsApp + backoff) | 100% |
| **Vulnerabilidades Críticas SAST** | N/A | 0 | 0 | 0 |
| **JWT Algorithm** | HS256 | RS256 | RS256 + rotación | RS256 + rotación + HSM |
| **Tiempo Respuesta Check-in (p95)** | N/A | <3s (dev) | <1.5s (staging) | <1.5s (prod) |
| **Logs Estructurados** | Básico | Request/Response | +Business Events | +Correlation ID full |
| **White-Label Config Items** | 0 | 2 (Branding, i18n base) | 5 (+plantillas, dominios) | 10+ |

---

## 6. Plan de Acción Inmediato (Próximos 14 Días)

### Semana 1: Seguridad + Fundamentos Testing
- **Día 1-2**: JWT RS256 + Triggers Auditoría + Índice Carnet (3 migraciones)
- **Día 3-4**: Configurar CI (GitHub Actions): `bandit`, `pip-audit`, `cargo clippy`, `pytest`, `coverage`
- **Día 5**: Escribir primeros 10 tests unitarios (managers, middleware, crypto, serializers)
- **Fin de semana**: RLS Breach Tests (5 modelos core)

### Semana 2: Endpoints MVP + Rust Inicio
- **Día 6-7**: Pre-registro API + Validación DNI/E.164 + Tests
- **Día 8-9**: Check-in API + `select_for_update` + Foto sanitización + Tests
- **Día 10**: Check-out API + Lógica carnet + Tests
- **Día 11-12**: Rust Worker: Config + Redis Pool + ZSET Consumer básico + Tests unitarios Rust
- **Día 13-14**: Integración Django-Rust (endpoint verificación carnet) + Primer test E2E

---

*Este documento es vivo. Actualizar tras cada sprint con estado real y nuevos hallazgos.*