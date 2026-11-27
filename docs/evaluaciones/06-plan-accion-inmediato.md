# 🚀 Plan de Acción Inmediato - Sprint 0 (Próximas 2 Semanas)
## SCGV - Backend Robustez + White-Label Foundation

**Objetivo:** Resolver **TODOS** los hallazgos CRÍTICOS de seguridad y sentar bases para MVP operativo y White-Label.  
**Baseline:** Evaluación 27/11/2026 | **Meta Sprint 0:** Gate 0 (Seguridad Base) + Gate 1 Parcial (Endpoints Core)  
**Equipo Sugerido:** 2-3 Backend + 1 Rust + 1 DevOps/QA

---

## 📅 Cronograma Detallado (10 Días Hábiles)

### SEMANA 1: SEGURIDAD CRÍTICA + FUNDAMENTOS TESTING

#### Día 1 (Lunes) - JWT Asimétrico + Secrets Management
| Tarea | Responsable | Entregable | Validación |
|-------|-------------|------------|------------|
| Generar par claves Ed25519 (o RSA-2048) | DevOps | `jwt_private.pem`, `jwt_public.pem` | `openssl` / `ssh-keygen -t ed25519` |
| Almacenar en Vault/1Password + `.env.example` | DevOps | Secrets configurados | Acceso restringido, rotación documentada |
| Actualizar `settings.py`: `ALGORITHM='EdDSA'`, `SIGNING_KEY`/`VERIFYING_KEY` | Backend 1 | Settings actualizados | `python manage.py check` OK |
| Implementar JWKS endpoint `/api/auth/.well-known/jwks.json` | Backend 1 | Endpoint público | `curl /jwks.json` retorna `{"keys":[{"kty":"OKP","crv":"Ed25519",...}]}` |
| Actualizar Rust worker para verificación con clave pública | Rust | Cargo.toml + verificación | `cargo test` pasa |
| Probar login + refresh + access token decode | QA | Tokens válidos | `python -c "import jwt; jwt.decode(token, public_key, algorithms=['EdDSA'])"` |

#### Día 2 (Martes) - Triggers Auditoría + Índice Carnet
| Tarea | Responsable | Entregable | Validación |
|-------|-------------|------------|------------|
| Crear migración `0002_audit_immutability.py` con `RunSQL` triggers | Backend 2 | Migración Django | `python manage.py migrate --plan` muestra SQL |
| Ejecutar migración en staging | DevOps | DB actualizada | `psql -c "SELECT * FROM information_schema.triggers WHERE event_object_table='auditoria';"` |
| Verificar `REVOKE UPDATE,DELETE ON auditoria TO scgv_app_user` | DevOps | Permisos correctos | `psql -c "SELECT grantee, privilege_type FROM information_schema.table_privileges WHERE table_name='auditoria';"` |
| Test: Intentar `UPDATE auditoria SET ...` → debe fallar con `RAISE EXCEPTION` | QA | Test pasa | `pytest tests/security/test_audit_immutability.py -v` |
| Crear migración índice único parcial `uq_visita_activa_carnet` | Backend 2 | Migración Django | `python manage.py migrate` OK |
| Test: Insertar 2 visitas `EN_INSTALACIONES` mismo carnet → 2do falla | QA | Test pasa | `pytest tests/integrity/test_carnet_unique_active.py -v` |

#### Día 3 (Miércoles) - Sanitización Foto + Validaciones DNI/E.164
| Tarea | Responsable | Entregable | Validación |
|-------|-------------|------------|------------|
| Crear `apps/core/services/image_service.py` con `sanitizar_y_cifrar_foto()` | Backend 1 | Servicio completo | `pytest tests/unit/test_image_service.py -v` |
| Tests: JPEG válido, PNG válido, WebP, archivo >3MB, Decompression bomb, EXIF malicioso | QA | 6 tests pasando | Cobertura 100% servicio |
| Crear `apps/core/validators.py` con `VenezuelanDNIValidator`, `E164PhoneValidator` | Backend 1 | Validadores reutilizables | `pytest tests/unit/test_validators.py -v` |
| Añadir validadores a `Visitante.dni` y `telefono_e164` | Backend 1 | Modelos actualizados | `makemigrations` + `migrate` |
| Test: DNI inválidos (V-123, X-123, V-ABCD) → ValidationError | QA | Tests pasando | |
| Test: Teléfono inválidos (+57, 58412..., +58412123) → ValidationError | QA | Tests pasando | |

#### Día 4 (Jueves) - Configuración Testing + CI/CD Básico
| Tarea | Responsable | Entregable | Validación |
|-------|-------------|------------|------------|
| Crear `pytest.ini`, `tests/factories.py`, `tests/conftest.py` | QA | Infra testing lista | `pytest --collect-only` muestra tests |
| Escribir 15 tests unitarios: managers, crypto, middleware, validators, serializers | QA + Backend | Tests unitarios | `pytest -m unit --cov=apps --cov-fail-under=50` |
| Escribir 5 tests RLS Breach (Visita, Carnet, Estacionamiento, Alerta, Incidente) | QA | Tests seguridad | `pytest -m rls -v` **TODOS VERDES** |
| Configurar GitHub Actions: `bandit`, `pip-audit`, `pytest`, `cargo clippy`, `cargo audit` | DevOps | CI pipeline | Push a feature branch → CI pasa |
| Configurar `pyright` strict en `pyrightconfig.json` | DevOps | Type checking | `pyright backend/` sin errores |

#### Día 5 (Viernes) - Endpoint Pre-registro + Integración
| Tarea | Responsable | Entregable | Validación |
|-------|-------------|------------|------------|
| Implementar `PreRegistroView` + `PreRegistroSerializer` | Backend 1 | Endpoint funcional | `curl -X POST /api/sedes/{id}/visitas/pre-registro/...` → 201 |
| Validaciones: DNI único org, fecha futura, consentimiento obligatorio, departamento válido | Backend 1 | Lógica completa | Tests unitarios + integración |
| Test: Pre-registro duplicado mismo DNI/fecha/sede → 409 Conflict | QA | Test pasando | |
| Test: Pre-registro sin consentimiento → 400 | QA | Test pasando | |
| Documentar en OpenAPI (`@extend_schema`) | Backend 1 | Swagger actualizado | `/api/docs/` muestra endpoint |

---

### SEMANA 2: ENDPOINTS OPERATIVOS CORE + RUST WORKER INICIO

#### Día 6 (Lunes) - Check-in Transaccional
| Tarea | Responsable | Entregable | Validación |
|-------|-------------|------------|------------|
| Implementar `CheckInView` con `select_for_update(nowait=True)` | Backend 2 | Endpoint crítico | `curl -X POST /api/sedes/{id}/visitas/{id}/check-in/ -F foto=@... -F carnet_id=...` |
| Integrar `image_service.sanitizar_y_cifrar_foto()` en view | Backend 2 | Foto segura | Foto cifrada en storage, hash en BD |
| Transacción atómica: carnet→ASIGNADO, visita→EN_INSTALACIONES, hora_entrada, estacionamiento opcional | Backend 2 | ACID garantizado | Test concurrencia (ver abajo) |
| **Test Crítico Concurrencia**: 20 hilos simultáneos mismo carnet → 1 éxito (201), 19 error (409) | QA | **PRUEBA DE CARGA UNITARIA** | `pytest tests/integration/test_checkin_concurrency.py -v` |
| Programar alerta en Redis ZSET (`programar_alerta_carnet`) | Backend 2 + Rust | Integración Django→Redis | Verificar en Redis CLI: `ZRANGE alertas:{sede}:programadas 0 -1 WITHSCORES` |

#### Día 7 (Martes) - Check-out + Estados Carnet + Incidentes
| Tarea | Responsable | Entregable | Validación |
|-------|-------------|------------|------------|
| Implementar `CheckOutView` con validación `estado_carnet IN (DEVUELTO,EXTRAVIADO,DAÑADO,RETENIDO)` | Backend 1 | Endpoint completo | `curl -X POST /api/sedes/{id}/visitas/{id}/check-out/ -d '{"estado_carnet":"DEVUELTO"}'` |
| Lógica: DEVUELTO→carnet DISPONIBLE + cancelar alerta; OTROS→carnet estado + Incidente ALTA/MEDIA | Backend 1 | Reglas negocio | Tests unitarios cada caso |
| Liberar estacionamiento si existe (hora_liberacion, estado LIBERADO) | Backend 1 | Integrado | Test integración |
| Auditoría CHECK_OUT con datos_anteriores/nuevos | Backend 1 | Trazabilidad | Verificar tabla `auditoria` |
| Test: Check-out sin carnet asignado → 400 | QA | Test pasando | |
| Test: Check-out con estado_carnet inválido → 400 | QA | Test pasando | |

#### Día 8 (Miércoles) - Foto Endpoint + CRUD Carnets Básico
| Tarea | Responsable | Entregable | Validación |
|-------|-------------|------------|------------|
| Implementar `GET /api/sedes/{id}/visitantes/{id}/foto/` con RBAC + descifrado AES-GCM + stream | Backend 2 | Endpoint seguro | Solo roles permitidos acceden; `image/webp` response |
| Auditoría `VIEW_SENSITIVE` en acceso a foto | Backend 2 | Trazabilidad | Verificar `auditoria` |
| `CarnetsViewSet`: list (filtros estado), create (lote), partial_update (estado), destroy (solo DISPONIBLE) | Backend 1 | CRUD completo | `pytest tests/integration/test_carnets_crud.py -v` |
| Validación: No permitir delete si estado != DISPONIBLE | Backend 1 | Integridad | Test pasando |
| Endpoint `GET /api/sedes/{id}/carnets/disponibles/` (ya existe, verificar) | Backend 1 | Funcional | |

#### Día 9 (Jueves) - Rust Worker: Fundación + ZSET Consumer
| Tarea | Responsable | Entregable | Validación |
|-------|-------------|------------|------------|
| Estructurar `rust-alertas/src/` según arquitectura (config, redis, whatsapp, domain, metrics) | Rust | Código base | `cargo build --release` OK |
| Implementar `Config` loading desde env + Django API (`/api/internal/sedes/{id}/config/`) | Rust | Config dinámica | Logs muestran config cargada |
| Implementar Redis `ConnectionManager` pool + health check | Rust | Conexión robusta | `redis-cli ping` desde contenedor |
| Implementar Lua script `atomic_pop.lua` + `ZSET consumer` (tick 5s, batch 50) | Rust | Colas funcionando | `cargo test queue::tests` |
| Endpoint Django interno `GET /api/internal/alertas/{id}/verify/` → retorna `{carnet_devuelto: bool}` | Backend 1 | Integración | `curl` desde Rust worker funciona |
| Test E2E: Crear alerta en Django → aparece en Redis ZSET → Rust worker la lee → verifica en Django | QA + Rust | Flujo completo | Logs Rust: "Processing alert {id}, verified: false" |

#### Día 10 (Viernes) - Integración E2E + Métricas + Demo
| Tarea | Responsable | Entregable | Validación |
|-------|-------------|------------|------------|
| Flujo E2E completo: Pre-registro → Check-in (foto) → Verificar foto → Check-out (DEVUELTO) → Carnet DISPONIBLE | QA + All | **DEMO FUNCIONAL** | Script `tests/e2e/test_full_flow.py` pasa |
| Test k6 smoke: 10 VUs x 30s check-in flow | QA | Performance baseline | p95 < 3s (dev), 0 errores |
| Añadir métricas Prometheus básicas: `scgv_checkin_total`, `scgv_checkin_duration` | Backend 1 | Observabilidad | `curl /metrics` muestra métricas |
| Health checks completos (DB, Redis, Storage) | Backend 1 | Operabilidad | `curl /api/health/` → `{"checks":{"database":true,"redis":true,"storage":true}}` |
| Documentar Sprint 0 en `CHANGELOG.md` + actualizar `docs/evaluaciones/` | All | Conocimiento | Commit con resumen |
| **Retrospectiva Sprint 0** + Planificar Sprint 1 | All | Mejora continua | Issues GitHub creados |

---

## ✅ DEFINICIÓN DE TERMINADO (DoD) SPRINT 0

| Criterio | Estado Requerido |
|----------|------------------|
| **Seguridad Crítica** | JWT EdDSA ✅ | Triggers Auditoría ✅ | Índice Carnet Único ✅ | Sanitización Foto ✅ | Validaciones DNI/E.164 ✅ |
| **Endpoints Core** | Pre-registro ✅ | Check-in (transaccional, concurrencia) ✅ | Check-out (estados carnet) ✅ | Foto GET (RBAC) ✅ | Carnets CRUD ✅ |
| **Testing** | Unit tests ≥50% coverage ✅ | RLS Breach Tests 5/5 modelos ✅ | Concurrencia Check-in test ✅ | CI/CD Pipeline verde ✅ |
| **Rust Worker** | Config loading ✅ | Redis Pool + ZSET Consumer ✅ | Django Verificación ✅ | Logs estructurados ✅ |
| **Observabilidad** | Logging JSON + Request-ID ✅ | Prometheus métricas base ✅ | Health Checks completos ✅ |
| **Documentación** | OpenAPI endpoints documentados ✅ | CHANGELOG actualizado ✅ | Evaluaciones actualizadas ✅ |

---

## 🎯 MÉTRICAS DE ÉXITO SPRINT 0

| Métrica | Target |
|---------|--------|
| **Vulnerabilidades Críticas SAST** | 0 |
| **Tests RLS Breach Pasando** | 5/5 (100%) |
| **Test Concurrencia Carnet** | 1 éxito, N-1 errores 409 (0 race conditions) |
| **Cobertura Tests Unitarios** | ≥50% (apps/) |
| **CI/CD Pipeline Tiempo** | < 10 min |
| **Check-in p95 (dev, 10 VUs)** | < 3 segundos |
| **Rust Worker Memory (idle)** | < 20 MB |
| **Endpoints Core Funcionales** | 5/5 (Pre-reg, Check-in, Check-out, Foto, Carnets) |

---

## ⚠️ RIESGOS Y MITIGACIONES

| Riesgo | Probabilidad | Impacto | Mitigación |
|--------|--------------|---------|------------|
| Ed25519 no soportado por `simplejwt` versión actual | Media | Alto | Verificar versión ≥5.3.0; si no, usar RS256 como fallback |
| `select_for_update(nowait=True)` lanza `DatabaseError` en SQLite (dev) | Alta | Medio | Tests de concurrencia solo en PostgreSQL (CI usa PG); dev documentar limitación |
| Rust worker Lua script atomicidad falla en Redis Cluster | Baja | Alto | Usar `redis-py` connection manager; documentar solo Redis standalone por ahora |
| Migración triggers auditoría falla en staging por permisos | Media | Alto | Ejecutar como superuser `postgres` en migración; testear en staging idéntico a prod |
| Validación DNI muy estricta bloquea casos edge (pasaportes antiguos) | Media | Medio | Hacer `regex_documento_por_tipo` configurable por `OrganizacionConfig` (Fase W3) |
| Equipo sin experiencia Rust retrasa worker | Media | Alto | Pair programming Rust+Python; priorizar ZSET consumer + verificación; WhatsApp client Sprint 1 |

---

## 📋 TAREAS PARA SPRINT 1 (Post-Sprint 0)

1. **Rust Worker Completo**: WhatsApp Client Meta API + Backoff Exponencial + Circuit Breaker + Métricas
2. **Endpoints Faltantes**: Estacionamiento CRUD, Alertas CRUD (list, resolver manual), Auditoría Query, Incidentes CRUD
3. **White-Label Fase W1**: `OrganizacionConfig` model + `ConfigResolver` + API Branding pública
4. **Testing Avanzado**: k6 Load Tests (30 VUs), Schemathesis Contract Tests, Playwright E2E Critical Paths
5. **Observabilidad**: Loki/Grafana Logs, Alertas Prometheus, Distributed Tracing (OpenTelemetry)
6. **CI/CD Completo**: Build Docker multi-arch, Deploy Staging automático, Smoke Tests post-deploy
7. **Validaciones Cross-Field**: Pre-registro duplicado mismo visitante/fecha/sede, Carnet estado coherente

---

*Este plan es accionable inmediatamente. Cada día tiene entregables verificables. Ajustar capacidad de equipo según disponibilidad real.*