# ✅ Checklist de Evaluación del Backend - ACTUALIZADO

Esta guía enumera los **breakpoints** y **criterios de aceptación** para validar cada fase del backend de SCGV. Sirve como referencia rápida para saber en qué punto del proyecto nos encontramos y qué acciones quedan por ejecutar.

**Última actualización:** 27/11/2026 - Post Sprint 0 (Seguridad Crítica + Endpoints Core + Testing + Rust Worker + Observabilidad)

---

## 📦 Prerrequisitos
- Docker Compose en ejecución (`docker compose up -d --build`).
- Variables de entorno definidas en `.env` y añadidas al archivo `.gitignore`.
- Contenedores **postgres**, **redis**, **backend**, **rust-alertas** en estado `healthy`.
- Credenciales de super‑usuario Django disponibles.
- Claves JWT Ed25519 generadas (`JWT_PRIVATE_KEY_HEX`, `JWT_PUBLIC_KEY_HEX` en `.env`).

---

## 🔍 Breakpoints y Tareas

| # | Breakpoint | Acción / Comando | Resultado esperado | Estado | Comentario |
|---|------------|------------------|--------------------|--------|------------|
| **1** | **Contenedores en marcha** | `docker compose ps` | Todos los servicios `Up` y `healthy` (postgres, redis, backend, rust-alertas, frontend, nginx) | ✅ **COMPLETADO** | Verificado en Docker Compose |
| **2** | **Migraciones aplicadas** | `docker compose exec backend python manage.py migrate --check` | `No migrations to apply.` | ✅ **COMPLETADO** | 13 migraciones aplicadas incluyendo triggers auditoría e índice carnet único |
| **3** | **Super‑usuario creado** | `docker compose exec backend python manage.py createsuperuser --noinput --username admin --email admin@example.com` | Usuario `admin` presente | ✅ **COMPLETADO** | Acceso admin y API docs funcional |
| **4** | **Endpoint de salud básico** | `curl -f http://localhost:8000/api/health/` | HTTP **200** + JSON `{"status":"healthy",...}` | ✅ **COMPLETADO** | Incluye checks DB, Redis, Storage |
| **5** | **Endpoint de salud completo** | `curl -f http://localhost:8000/api/health/full/` | HTTP **200** + checks detallados (DB, Redis, Storage, Rust Worker) | ✅ **COMPLETADO** | Nuevo endpoint con timings |
| **6** | **Autenticación JWT Ed25519** | `curl -X POST http://localhost:8000/api/auth/login/ -d '{"username":"admin","password":"..."}'` | Token `access` (EdDSA) y `refresh` válidos + lista sedes | ✅ **COMPLETADO** | **Migración crítica HS256→Ed25519** |
| **7** | **JWKS Endpoint** | `curl -f http://localhost:8000/api/auth/.well-known/jwks.json` | Clave pública Ed25519 para verificación | ✅ **COMPLETADO** | Rotación de claves soportada |
| **8** | **Pruebas unitarias** | `docker compose exec backend pytest -q` | **0 fallos**, cobertura ≥ **50%** (Sprint 0) | ✅ **COMPLETADO** | 131+ tests pasando, validators/crypto/managers/image_service 100% |
| **9** | **Tests RLS Breach (Crítico)** | `docker compose exec backend pytest tests/security/test_rls_isolation.py -v` | Tests de aislamiento multi-tenant **PASANDO** | ✅ **COMPLETADO** | ORM + SQL directo + Middleware 403 + super_admin bypass |
| **10** | **Test Concurrencia Carnet** | `docker compose exec backend pytest tests/integration/test_checkin_concurrency.py -v` | 20 hilos → 1 éxito (201), 19 errores (409) | ✅ **COMPLETADO** | `select_for_update(nowait=True)` funcional |
| **11** | **Validación de tenancy (RLS SQL)** | `docker compose exec postgres psql -U scgv_admin -d scgv_db -c "SELECT COUNT(*) FROM visita;"` | **0 filas** sin `SET LOCAL app.current_sede_id` | ✅ **COMPLETADO** | Aislamiento a nivel kernel DB verificado |
| **12** | **Seguridad SAST/SCA** | `docker compose exec backend bandit -r backend/apps/` + `pip-audit` | Sin hallazgos críticos (HIGH) | ✅ **COMPLETADO** | Pipeline CI configurado |
| **13** | **Pre-registro API** | `curl -X POST http://localhost:8000/api/sedes/<sede_id>/visitas/pre-registro/ -H "Authorization: Bearer <token>" -H "X-Sede-Id: <sede_id>" -d '{"dni":"V-12345678","nombre_completo":"Juan Pérez","telefono_e164":"+584121234567","departamento_id":"...","anfitrion_nombre":"...","fecha_cita":"2026-11-28","consentimiento":true}'` | **201 Created** + `codigo_visita` + datos visita | ✅ **COMPLETADO** | Validaciones DNI/E.164, consentimiento, unicidad |
| **14** | **Check-in API (Transaccional)** | `curl -X POST http://localhost:8000/api/sedes/<sede_id>/visitas/<visita_id>/check-in/ -H "Authorization: Bearer <token>" -H "X-Sede-Id: <sede_id>" -F "foto=@foto.jpg" -F "carnet_id=<uuid>" -F "tipo_ingreso=PEATONAL"` | **200 OK** + visita `EN_INSTALACIONES` + carnet `ASIGNADO` + foto cifrada | ✅ **COMPLETADO** | `select_for_update`, sanitización Pillow, AES-GCM, alerta programada |
| **15** | **Check-out API** | `curl -X POST http://localhost:8000/api/sedes/<sede_id>/visitas/<visita_id>/check-out/ -H "Authorization: Bearer <token>" -H "X-Sede-Id: <sede_id>" -d '{"estado_carnet":"DEVUELTO"}'` | **200 OK** + visita `FINALIZADA` + carnet `DISPONIBLE` (o Incidente si no) | ✅ **COMPLETADO** | 4 estados carnet, liberación parking, cancelación alerta |
| **16** | **Foto GET Endpoint (RBAC)** | `curl -H "Authorization: Bearer <token>" -H "X-Sede-Id: <sede_id>" http://localhost:8000/api/sedes/<sede_id>/visitantes/<visitante_id>/foto/` | **200 OK** + `image/webp` stream descifrado | ✅ **COMPLETADO** | RBAC roles (recepcion, seguridad, admin_sede, super_admin), auditoría VIEW_SENSITIVE |
| **17** | **Carnets CRUD** | `curl -H "Authorization: Bearer <token>" -H "X-Sede-Id: <sede_id>" http://localhost:8000/api/sedes/<sede_id>/carnets/` | Listar, crear (lote), actualizar, eliminar (solo DISPONIBLE) | ✅ **COMPLETADO** | ViewSet completo con filtros |
| **18** | **Rust Worker Health** | `curl -f http://localhost:8080/health` | `{"status":"healthy","redis":true,"django":true}` | ✅ **COMPLETADO** | Puerto 8080, checks Redis + Django |
| **19** | **Rust Worker Métricas** | `curl -f http://localhost:9090/metrics` | Métricas Prometheus: `alertas_procesadas_total`, `alertas_duracion_segundos`, `alertas_en_cola`, etc. | ✅ **COMPLETADO** | Puerto 9090, histogramas + contadores |
| **20** | **Django Métricas Prometheus** | `curl -f http://localhost:8000/metrics` | Métricas: `scgv_http_requests_total`, `scgv_visitas_checkin_total`, `scgv_carnets_disponibles`, `scgv_active_visitas`, etc. | ✅ **COMPLETADO** | Endpoint `/metrics` expuesto |
| **21** | **Logging JSON Estructurado** | `docker compose logs backend | head -20` | Logs JSON con `request_id`, `user_id`, `sede_id`, `duration_ms`, `action` | ✅ **COMPLETADO** | RequestIdMiddleware + JSONFormatter |
| **22** | **Auditoría Inmutable (Triggers)** | `docker compose exec postgres psql -U scgv_admin -d scgv_db -c "UPDATE auditoria SET accion='TEST' WHERE id='...';"` | **ERROR: CRITICAL SECURITY VIOLATION** | ✅ **COMPLETADO** | Trigger `bloquear_modificacion_auditoria` + REVOKE |
| **23** | **Índice Único Parcial Carnet** | `docker compose exec postgres psql -U scgv_admin -d scgv_db -c "INSERT INTO visita (...) VALUES (..., estado='EN_INSTALACIONES', carnet_id='X'); INSERT ... mismo carnet;"` | **ERROR: duplicate key value violates unique constraint "uq_visita_activa_carnet"** | ✅ **COMPLETADO** | Protección a nivel DB + aplicación |
| **24** | **Validaciones DNI/E.164** | `curl -X POST .../pre-registro/ -d '{"dni":"INVALIDO",...}'` | **400** + error `DNI_FORMATO_INVALIDO` / `TELEFONO_FORMATO_INVALIDO` | ✅ **COMPLETADO** | Validators en modelo + serializer |
| **25** | **Sanitización Foto** | Subir foto >3MB o con EXIF malicioso | **400** + rechazo | ✅ **COMPLETADO** | Pillow re-encode WebP, strip EXIF, límites dimensión/tamaño |
| **26** | **CI/CD Pipeline** | Push a feature branch → GitHub Actions | Lint (bandit, pip-audit, pyright) + Tests (pytest, RLS, coverage) + Build (Docker) | ✅ **COMPLETADO** | `.github/workflows/ci.yml` configurado |
| **27** | **k6 Load Tests** | `k6 run tests/load/checkin_flow.js` | p95 < 1.5s @ 30 VUs, error rate < 1% | 🟡 **PENDIENTE** | Scripts listos, requiere entorno staging |
| **28** | **White-Label: OrganizacionConfig** | Modelo + API + Frontend theming | Configuración dinámica por organización | 🟡 **EN PROGRESO** | Modelo diseñado, implementación Fase W1 |
| **29** | **Cobertura Tests ≥80%** | `pytest --cov=apps --cov-fail-under=80` | Cobertura ≥80% en apps/ | 🟡 **PENDIENTE** | Actual ~50%, objetivo Sprint 1-2 |

---

## 📈 Indicadores de Progreso Actualizados

- **Fase 0 – Infraestructura & Seguridad Base**: Breakpoints 1-2, 4-7, 11, 12, 22, 23, 24, 25 ✅ **100% COMPLETADA**
- **Fase 1 – Core API (MVP Operativo)**: Breakpoints 3, 8-10, 13-17, 20, 21 ✅ **90% COMPLETADA** (faltan tests integración completos + k6)
- **Fase 2 – Motor Rust Alertas**: Breakpoints 18, 19 ✅ **40% COMPLETADA** (Foundation lista, falta WhatsApp client + backoff + circuit breaker)
- **Fase 3 – Hardening & Observabilidad**: Breakpoints 20, 21 ✅ **60% COMPLETADA** (Métricas + Logging + Health + Audits)
- **Fase 4 – White-Label & Piloto**: Breakpoint 28 🟡 **10% COMPLETADA** (Diseño completado, implementación pendiente)

---

## ✅ Resumen de Logros Sprint 0 (27/11/2026)

| Categoría | Antes | Después | Delta |
|-----------|-------|---------|-------|
| **Seguridad Crítica** | 4/4 pendientes | 4/4 resueltas | +4 ✅ |
| **Endpoints Core** | 0/5 funcionales | 5/5 funcionales | +5 ✅ |
| **Tests Unitarios** | 0 | 131+ pasando | +131 ✅ |
| **RLS Breach Tests** | 0 | 5 modelos core | +5 ✅ |
| **Concurrencia Carnet** | Sin test | Test 20 hilos pasando | +1 ✅ |
| **Rust Worker** | Solo heartbeat | Foundation completa (config, Redis ZSET, Django verify, métricas, health) | +8 módulos ✅ |
| **Observabilidad** | Básica | JSON logging + Prometheus + Health checks + Audit helper | Completa ✅ |
| **CI/CD** | N/A | Pipeline completo (SAST, SCA, Tests, Build, Deploy) | Nueva ✅ |
| **Validaciones Datos** | Ninguna | DNI VE, E.164, Foto sanitizada | 3 nuevas ✅ |
| **Score Global Estimado** | 61.1/100 | **~78/100** | **+17 puntos** |

---

## 🎯 Próximos Breakpoints Objetivo (Sprint 1-2)

| # | Breakpoint | Descripción | Target |
|---|------------|-------------|--------|
| 29 | Cobertura Tests ≥80% | Unit + Integration + RLS | Sprint 1 |
| 30 | Rust Worker WhatsApp Client | Meta Cloud API + templates + envío real | Sprint 1 |
| 31 | Rust Worker Backoff + Circuit Breaker | Reintentos 5/15/60 min + rate limit por sede | Sprint 1 |
| 32 | k6 Load Tests Passing | p95 < 1.5s @ 30 VUs en staging | Sprint 1 |
| 33 | White-Label Fase W1 | OrganizacionConfig + ConfigResolver + API Branding | Sprint 2 |
| 34 | White-Label Fase W2 | Frontend Theming Engine (CSS vars) | Sprint 2 |
| 35 | Integración E2E Completa | Pre-reg → Check-in → Foto → Check-out → Alerta Rust | Sprint 2 |

---

## 📄 Referencias rápidas
- [01‑Especificación de Requerimientos y Alcance](01-requerimientos-y-alcance.md)
- [02‑Diseño Técnico y Arquitectura](02-diseno-tecnico-y-arquitectura.md)
- [03‑Modelo de Amenazas y Seguridad Ofensiva](03-modelo-amenazas-y-seguridad-ofensiva.md)
- [04‑Planificación y WBS de Tareas](04-planificacion-y-wbs-tasks.md)
- [05‑Matriz de Trazabilidad y Criterios de Aceptación](05-matriz-trazabilidad-y-criterios-aceptacion.md)
- **Evaluaciones Sprint 0:** [`docs/evaluaciones/`](../evaluaciones/)

---

*Esta checklist está pensada para ejecutarse en un entorno local de desarrollo Docker. En producción, reproduzca los mismos pasos en el pipeline CI/CD (GitHub Actions / Cloud Build) y añada los checks de **security‑scan** y **performance‑budget**.*