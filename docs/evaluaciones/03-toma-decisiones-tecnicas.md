# 📋 Registro de Decisiones Técnicas (ADR - Architecture Decision Records)
## SCGV - Sistema de Control y Gestión de Visitantes

**Formato:** ADR Ligero (Contexto → Decisión → Consecuencias → Alternativas)  
**Fecha Inicio:** 27/11/2026  
**Estado:** En evolución - Actualizar en cada decisión arquitectónica relevante

---

## ADR-001: Modelo de Tenancy - Base de Datos Compartida con RLS
**Fecha:** 2026-11-27  
**Estado:** ✅ Aceptado - Implementado

### Contexto
El sistema debe atender múltiples sedes físicas de una organización (Hidroven) con aislamiento estricto de datos. Futuro: white-label para múltiples instituciones.

### Decisión
**Arquitectura de 3 Niveles (Organización → Sede → Departamento) con:**
1. **Capa Aplicación:** `SedeEnforcementMiddleware` + `SedeScopedManager` (filtro automático `WHERE sede_id = ?`)
2. **Capa Base de Datos:** PostgreSQL 16 **Row-Level Security (RLS)** con `SET LOCAL app.current_sede_id = '<uuid>'` transaccional
3. **Modelo de Datos:** `sede_id` NOT NULL en todas las tablas operativas; `Visitante` a nivel organización (global)

### Consecuencias
✅ **Positivas:**
- Aislamiento verificable a nivel kernel DB (defensa en profundidad)
- Escalabilidad: una sola BD, conexión pool compartida
- Migración white-label natural: nueva `Organizacion` = nuevo tenant raíz
- RLS protege incluso contra bugs ORM, SQL raw, connection pooling

⚠️ **Negativas/Riesgos:**
- Complejidad en migraciones (políticas RLS + triggers)
- Overhead CPU ~2-5% por query (índices en `sede_id` críticos)
- Debugging más complejo (contexto de sesión requerido)
- `super_admin` bypass requiere auditoría obligatoria

### Alternativas Evaluadas
| Alternativa | Por Qué No |
|-------------|------------|
| **Schema por Tenant** (PostgreSQL schemas) | Complejidad migraciones cross-schema; connection pooling fragmentado; white-label requiere DDL dinámico |
| **Base de Datos por Tenant** | Costos infraestructura xN; operaciones masivas imposibles; no apto white-label SaaS |
| **Solo Filtro Aplicación (sin RLS)** | Un bug en middleware/ORM = fuga total; no cumple "Defensa en Profundidad" |

---

## ADR-002: Autenticación JWT - Firma Asimétrica RS256/Ed25519
**Fecha:** 2026-11-27  
**Estado:** 🔄 **Pendiente de Implementación** (Actual: HS256 simétrico - RIESGO CRÍTICO)

### Contexto
RNF-04 exige "Tokens JWT firmados con RSA-256 o Ed25519; access 15min, refresh 8h, rotación". Threat Model Vector 5 advierte sobre HS256 compartido.

### Decisión
**Migrar a Firma Asimétrica:**
- **Algoritmo:** `RS256` (RSA-PSS preferido) o `Ed25519` (más performante, claves menores)
- **Clave Privada:** Solo backend Django (firma access + refresh)
- **Clave Pública:** Distribuida a microservicios (Rust worker, API Gateway) para verificación
- **Rotación:** Semestral programada; JWKS endpoint `/api/auth/.well-known/jwks.json`
- **Refresh Tokens:** Almacenados en Redis con JTI + TTL; HttpOnly Cookie + SameSite=Strict

### Consecuencias
✅ **Positivas:**
- Compromiso de clave privada no permite forjar tokens (vs HS256)
- Microservicios verifican sin acceso a secreto compartido
- Cumple RNF-04, ISO 27001 A.9.4, Threat Model Vector 5

⚠️ **Negativas:**
- Complejidad gestión claves (generación, rotación, HSM futuro)
- `djangorestframework-simplejwt` requiere config `SIGNING_KEY`/`VERIFYING_KEY` separados
- Latencia verificación RSA > HMAC (mitigado con Ed25519)

### Alternativas Evaluadas
| Alternativa | Veredicto |
|-------------|-----------|
| **HS256 Actual** | ❌ Rechazado - Riesgo crítico si SECRET_KEY filtrada |
| **RS256** | ✅ Estándar, amplio soporte, claves 2048/4096 bits |
| **Ed25519** | ✅ Preferido moderno - 256 bits, rápido, determinista, libsodium |
| **JWT + PASETO** | ⚠️ Evaluar futuro - PASETO v4 más seguro por diseño pero menos ecosistema |

**Recomendación:** **Ed25519** por performance y simplicidad operativa.

---

## ADR-003: Cifrado Fotografías - AES-256-GCM con Envelope Encryption
**Fecha:** 2026-11-27  
**Estado:** ✅ Aceptado - Implementado en `core/crypto.py`

### Contexto
RF-10, RNF-02, RN-08, RN-09: Fotos biométricas deben cifrarse en reposo, destruirse tras retención legal (365 días), acceso solo con RBAC + auditoría.

### Decisión
**AES-256-GCM (Authenticated Encryption) con:**
- **Nonce/IV:** 96 bits aleatorio por archivo (`os.urandom(12)`)
- **AAD (Additional Authenticated Data):** `visitor_uuid` + `timestamp` (bind a entidad)
- **Key Derivation:** Envelope Encryption - Master Key (KMS/Env Var) → Key Encryption Key → Data Encryption Key por visitante
- **Almacenamiento:** Fuera webroot (`MEDIA_ROOT/fotos/`), volúmenes Docker `noexec`
- **Servicio:** Descifrado en memoria → stream `image/webp` → sin escritura disco temporal

### Consecuencias
✅ **Positivas:**
- Confidencialidad + Integridad + Autenticidad en una operación
- Nonce único por archivo evita ataques de reutilización
- AAD previene movimiento de ciphertext entre visitantes
- Cumple Art. 60 CRBV, ISO 27001 A.10.1, RNF-02

⚠️ **Negativas:**
- Master Key en variable entorno (riesgo si contenedor comprometido) → Futuro: HashiCorp Vault / AWS KMS
- Overhead CPU cifrado/descifrado (~2-5ms por foto 80KB)
- Rotación claves requiere re-cifrado masivo (planificar ventana mantenimiento)

### Alternativas Evaluadas
| Alternativa | Veredicto |
|-------------|-----------|
| **AES-256-CBC + HMAC** | ❌ Complejo, propenso a errores (encrypt-then-mac) |
| **ChaCha20-Poly1305** | ✅ Alternativa válida (más rápido CPU sin AES-NI) |
| **Age / libsodium sealed_box** | ⚠️ Evaluar para key management futuro |
| **Sin cifrado (solo permisos FS)** | ❌ Incumple RNF-02, Art. 11 Ley Delitos Informáticos |

---

## ADR-004: Control Concurrencia Carnets - Bloqueo Pesimista + Índice Parcial
**Fecha:** 2026-11-27  
**Estado:** 🟡 **Parcial** (Modelo/Índice documentado; View transaccional FALTANTE)

### Contexto
RF-21, RN-02, Threat Model Vector 2: Un carnet físico no puede asignarse a dos visitas simultáneas. Race condition TOCTOU en check-in concurrente.

### Decisión
**Doble Capa de Protección:**
1. **Base de Datos:** Índice único parcial
   ```sql
   CREATE UNIQUE INDEX uq_visita_activa_carnet 
   ON visita (carnet_id) 
   WHERE estado = 'EN_INSTALACIONES';
   ```
2. **Aplicación:** Transacción con `SELECT FOR UPDATE NOWAIT`
   ```python
   with transaction.atomic():
       carnet = Carnet.objects.select_for_update(nowait=True).get(id=carnet_id, sede_id=request.sede_id)
       if carnet.estado != 'DISPONIBLE':
           raise ConflictError("Carnet no disponible")
       carnet.estado = 'ASIGNADO'
       carnet.save(update_fields=['estado', 'actualizado_en'])
       visita.carnet = carnet
       visita.estado = 'EN_INSTALACIONES'
       visita.save()
   ```

### Consecuencias
✅ **Positivas:**
- DB garantiza integridad incluso si app falla (índice parcial)
- `NOWAIT` evita deadlocks; devuelve error inmediato al 2do request
- Transacción atómica: carnet + visita en mismo commit

⚠️ **Negativas:**
- `NOWAIT` puede aumentar 409 Conflict bajo carga alta (acceptable UX: "Carnet acaba de ser asignado")
- Requiere `transaction.atomic()` en TODOS los paths de asignación (admin, API, futuro mobile)

### Alternativas Evaluadas
| Alternativa | Veredicto |
|-------------|-----------|
| **Optimista (version field)** | ❌ No previene asignación dual; solo detecta al commit |
| **Lock Redis distribuido** | ❌ Complejidad extra; DB ya tiene locks robustos |
| **Solo Índice Parcial (sin SELECT FOR UPDATE)** | ⚠️ Funciona pero error 500 IntegrityError feo vs 409 limpio |

---

## ADR-005: Microservicio Alertas - Rust (Tokio) Stateless Worker
**Fecha:** 2026-11-27  
**Estado:** 🔄 **En Diseño** (Solo esqueleto implementado)

### Contexto
RF-26 a RF-33: Motor autónomo detecta carnets no devueltos, despacha WhatsApp con backoff exponencial, multi-cuenta por sede, rate limiting.

### Decisión
**Arquitectura Rust Stateless Worker:**
- **Runtime:** `tokio` (multi-thread, work-stealing)
- **Colas:** Redis `ZSET` (`score = timestamp_disparo`) + Lua scripts para atomicidad
- **Estado:** Cero estado en memoria; todo en Redis + Django (source of truth)
- **Concurrencia:** Worker pool semaphore (configurable, ej. 50 concurrent)
- **Observabilidad:** Prometheus metrics + structured logging + health endpoint
- **Despliegue:** Contenedor Alpine minimal (~15MB), UID 10002 no-root

### Componentes Clave (Ver `02-puntos-mejora-backend.md`)

### Consecuencias
✅ **Positivas:**
- Performance: 500+ alertas/s, <64MB RAM (RNF-11)
- Seguridad: Memory safety, no segfaults, sin GIL
- Resiliencia: Stateless = escalado horizontal trivial, rolling updates sin drain
- Ecosistema: `reqwest`, `redis-rs`, `serde`, `tracing` maduros

⚠️ **Negativas:**
- Curva aprendizaje equipo (si solo Python)
- Debugging async requiere `tracing` + `tokio-console`
- Compilación más lenta (mitigado: Docker multi-stage cache)

### Alternativas Evaluadas
| Alternativa | Veredicto |
|-------------|-----------|
| **Celery (Python) + Redis/RabbitMQ** | ⚠️ Más simple equipo pero: memoria alta, GIL limita concurrencia, cold starts |
| **Go Worker** | ✅ Alternativa válida (similar performance, GC más predecible) |
| **Node.js Worker** | ❌ Single-thread, memoria variable, menos robusto para worker largo |
| **PostgreSQL pg_cron + NOTIFY/LISTEN** | ❌ Acopla lógica a DB; difícil testing, observabilidad, rate limiting |

**Decisión Mantenida:** Rust por requisitos RNF-11 (performance, memoria, stateless).

---

## ADR-006: Formato Hora - 12 Horas AM/PM Zona Caracas (Venezuela)
**Fecha:** 2026-11-27  
**Estado:** ✅ Aceptado - Implementado en Settings + Frontend

### Contexto
RNF-12, RN-15: Venezuela usa formato 12 horas oficialmente. Todo el sistema (backend, frontend, logs, WhatsApp) debe mostrar `hh:mm AM/PM` en zona `America/Caracas`.

### Decisión
**Estándar Unificado:**
- **Backend:** `TIME_ZONE = 'America/Caracas'`, `TIME_FORMAT = 'h:i A'`, `DATETIME_FORMAT = 'd/m/Y h:i A'`
- **DRF:** `REST_FRAMEWORK['TIME_FORMAT'] = '%I:%M %p'`, `DATETIME_FORMAT = '%d/%m/%Y %I:%M %p'`
- **Frontend:** `Intl.DateTimeFormat('es-VE', { hour12: true, timeZone: 'America/Caracas' })`
- **Rust:** `chrono-tz::America::Caracas` + formato `%I:%M:%S %p`
- **Base de Datos:** `TIMESTAMPTZ` (UTC internamente) + `SET timezone = 'America/Caracas'` por sesión
- **Logs:** Timestamp Caracas 12h para correlación humana

### Consecuencias
✅ **Positivas:**
- Consistencia total UX/API/Logs/DB
- Cumple normativa local y expectativa usuarios (recepción, seguridad)
- `chrono-tz` maneja DST histórico correctamente (Venezuela no tiene DST actual)

⚠️ **Negativas:**
- Parsing input debe aceptar tanto 12h como 24h (`TIME_INPUT_FORMATS` configurado)
- Serialización JSON usa ISO 8601 UTC (estándar); frontend convierte a 12h display
- Cuidado con comparaciones temporales en queries (siempre UTC en DB)

---

## ADR-007: White-Label - Configuración por Organización via JSONB
**Fecha:** 2026-11-27  
**Estado:** 🟡 **Arquitectura Lista** (Modelo `ConfiguracionSede` existe; Uso White-Label Parcial)

### Contexto
App debe volverse white-label para múltiples instituciones. Cada organización necesita: branding, plantillas WhatsApp, límites tiempo, retención, dominios, idiomas.

### Decisión
**Estrategia Híbrida:**
1. **Nivel Organización (Global):** Modelo `OrganizacionConfig` (NUEVO) - branding, dominio, idioma default, legal entity
2. **Nivel Sede (Operativo):** `ConfiguracionSede` EXISTENTE (JSONB clave/valor) - tiempo gracia, plantilla WhatsApp, retención, phone_id
3. **Herencia:** Sede hereda de Organización; puede sobrescribir
4. **Resolución:** `ConfigResolver.get(sede_id, clave)` → busca en sede → si no, en organización → default hardcoded

### Modelo Nuevo Propuesto
```python
# apps/tenants/models.py - ADD
class OrganizacionConfig(UUIDModel):
    organizacion = models.OneToOneField(Organizacion, on_delete=models.CASCADE, related_name='configuracion')
    # Branding
    nombre_corto = models.CharField(max_length=50)  # Para UI header
    logo_url = models.URLField(blank=True)
    color_primario = models.CharField(max_length=7, default='#1E3A8A')  # Hex
    color_secundario = models.CharField(max_length=7, default='#3B82F6')
    favicon_url = models.URLField(blank=True)
    # Dominio
    dominio_personalizado = models.CharField(max_length=100, blank=True, unique=True)  # ej. visitantes.cliente.com
    # Legal/Compliance
    razon_social = models.CharField(max_length=200)
    rif = models.CharField(max_length=20)
    direccion_legal = models.TextField()
    # Defaults operativos
    zona_horaria_default = models.CharField(max_length=50, default='America/Caracas')
    formato_hora_12h = models.BooleanField(default=True)
    idioma_default = models.CharField(max_length=10, default='es-VE')
    # Retención global (días)
    retencion_fotos_dias = models.PositiveIntegerField(default=365)
    retencion_visitas_dias = models.PositiveIntegerField(default=2555)  # 7 años
    # Metadata
    actualizado_en = models.DateTimeField(auto_now=True)
```

### Consecuencias
✅ **Positivas:**
- Un solo deployment sirve N instituciones
- Configuración dinámica sin code changes
- Aislamiento: cada org ve solo su config
- Extensible: JSONB permite claves arbitrarias futuras

⚠️ **Negativas:**
- Complejidad en onboarding (crear Org + Config + Sede + Admin inicial)
- Dominios personalizados requieren DNS + TLS certs (Let's Encrypt wildcard o ACME)
- Testing: matrix combinatoria org/sede/config

### Alternativas Evaluadas
| Alternativa | Veredicto |
|-------------|-----------|
| **Config solo en Settings/Env por deployment** | ❌ No escala white-label SaaS |
| **Base de datos por organización** | ❌ Costos xN, ops complejas |
| **Feature Flags servicio externo (LaunchDarkly)** | ⚠️ Complementario, no sustituto de config tenant |

---

## ADR-008: Auditoría Forense - Append-Only con Triggers DB
**Fecha:** 2026-11-27  
**Estado:** 🔄 **Pendiente Migración** (Modelo listo; Triggers SQL faltantes)

### Contexto
RF-50, RN-12, CA-11, Threat Model Vector 7: Logs inmutables, 100% operaciones auditadas, imposibilidad de borrado/modificación incluso por admin DB.

### Decisión
**Implementar a Nivel PostgreSQL (No solo App):**
1. **Permisos:** `GRANT INSERT, SELECT ON auditoria TO scgv_app_user; REVOKE UPDATE, DELETE, TRUNCATE;`
2. **Trigger Inmutabilidad:**
   ```sql
   CREATE OR REPLACE FUNCTION bloquear_modificacion_auditoria()
   RETURNS TRIGGER AS $$
   BEGIN
       RAISE EXCEPTION 'CRITICAL SECURITY VIOLATION: Los registros de auditoría son inmutables.';
   END;
   $$ LANGUAGE plpgsql;
   
   CREATE TRIGGER trg_inmutabilidad_auditoria
   BEFORE UPDATE OR DELETE ON auditoria
   FOR EACH ROW EXECUTE FUNCTION bloquear_modificacion_auditoria();
   ```
3. **Particionamiento:** Mensual (`auditoria_2026_11`, `auditoria_2026_12`...) para performance + retención
4. **App Layer:** Middleware `AuditMiddleware` que registra automáticamente en `request_finished` signal

### Consecuencias
✅ **Positivas:**
- Garantía matemática de inmutabilidad (kernel DB)
- Cumple ISO 27001 A.12.4, Art. 12 Ley Delitos Informáticos
- Particionamiento permite purge viejo sin afectar tabla activa

⚠️ **Negativas:**
- Crecimiento almacenamiento (estimado: ~500MB/mes sede activa)
- Requiere estrategia backup/archival particiones viejas
- `super_admin` no puede "limpiar" logs (por diseño)

---

## ADR-009: Rate Limiting - Capa Nginx + DRF Throttling
**Fecha:** 2026-11-27  
**Estado:** 🟡 **Parcial** (Nginx configurado; DRF throttling faltante)

### Contexto
RNF-14: Rate limiting dinámico: 5 login/min, 20 pre-reg/min/IP. Nginx tiene `limit_req_zone` pero DRF necesita throttling por usuario autenticado.

### Decisión
**Defensa en Profundidad Dos Capas:**
1. **Nginx (Edge):** Por IP - `limit_req_zone $binary_remote_addr zone=auth_limit:10m rate=5r/m;`
2. **DRF (App):** Por Usuario - Custom Throttle Classes
   ```python
   class LoginRateThrottle(UserRateThrottle):
       scope = 'login'
       rate = '5/minute'
   
   class PreRegistroThrottle(UserRateThrottle):
       scope = 'preregistro'
       rate = '20/minute'
   ```
3. **Redis Backend:** `THROTTLE_RATES` en settings + `django-redis` cache backend

### Consecuencias
✅ **Positivas:**
- Nginx protege ante ataques volumétricos (DDoS, credential stuffing)
- DRF protege lógica negocio por identidad real (usuario autenticado)
- Headers `Retry-After`, `X-RateLimit-Limit`, `X-RateLimit-Remaining` estándar

---

## ADR-010: Testing Strategy - Pirámide con Enfoque Seguridad
**Fecha:** 2026-11-27  
**Estado:** 🔄 **Pendiente Implementación** (0 tests actuales)

### Decisión
**Estrategia de Testing Obligatoria:**

| Nivel | Herramientas | Cobertura Objetivo | Qué Testear |
|-------|--------------|-------------------|-------------|
| **Unitario** | `pytest`, `factory_boy`, `pytest-mock` | ≥85% | Managers, Crypto, Serializers, Validators, Middleware logic |
| **Integración** | `pytest-django`, `django.test.Client` | ≥70% | Views completas, Transacciones, RLS context, Permisos RBAC |
| **RLS Breach** | Custom `test_rls_isolation.py` | 100% modelos operativos | `assert Visita.objects.count() == 0` sin sede; cross-sede 403 |
| **Contrato API** | `schemathesis` / `pytest-openapi` | 100% endpoints | Request/Response vs OpenAPI spec |
| **Carga** | `k6` scripts | p95 < 1.5s @ 30 VUs | Check-in, Búsqueda, Panel Seguridad, Login |
| **Seguridad** | `bandit`, `pip-audit`, `OWASP ZAP` (DAST) | 0 Critical/High | SAST cada PR; DAST mensual staging |
| **E2E Críticos** | `playwright` (headless) | 5 flujos core | Pre-reg → Check-in → Foto → Carnet → Check-out → Alerta |

### Gate Obligatorio en CI:
```yaml
# .github/workflows/ci.yml
- name: Test Suite
  run: |
    pytest --cov=apps --cov-fail-under=80
    pytest tests/security/rls_breach_tests.py -v
- name: Security Scan
  run: |
    bandit -r apps/ -ll
    pip-audit
    cargo clippy -- -D warnings  # Rust
```

---

## Registro de Decisiones Pendientes (Backlog ADR)

| ADR-ID | Tema | Prioridad | Responsable | Target Date |
|--------|------|-----------|-------------|-------------|
| ADR-011 | **Celery vs RQ vs Dramatiq** para tasks async Django | Alta | Backend Lead | Sprint 2 |
| ADR-012 | **WebSocket vs SSE** para panel tiempo real | Media | Frontend Lead | Sprint 3 |
| ADR-013 | **Particionamiento Auditoría** (pg_partman vs manual) | Alta | DBA | Sprint 2 |
| ADR-014 | **Secret Management** (Vault vs Sealed Secrets vs Env) | Crítica | DevOps | Sprint 1 |
| ADR-015 | **Multi-region / DR Strategy** (RPO/RTO) | Media | Arquitectura | Post-MVP |
| ADR-016 | **API Versioning Strategy** (URL vs Header vs Accept) | Baja | Backend Lead | Sprint 4 |
| ADR-017 | **Observabilidad Stack** (Loki+Grafana vs ELK vs Datadog) | Media | DevOps | Sprint 3 |
| ADR-018 | **White-Label Onboarding Flow** (Self-service vs Admin-assisted) | Alta | Producto | Sprint 3 |

---

*Este documento debe actualizarse en cada decisión arquitectónica. Formato: ADR-XXX en minúsculas con guiones.*