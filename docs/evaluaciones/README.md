# 📁 Carpeta de Evaluaciones Técnicas - SCGV Backend
## Índice Maestro de Documentos de Análisis y Planificación

**Generado:** 27/11/2026  
**Baseline:** Código backend Django 5 + Rust vs Documentación técnica completa (6 docs)  
**Propósito:** Registrar hallazgos, decisiones, mejoras y plan de acción para robustez y white-label

---

## 📋 Documentos en esta Carpeta

| # | Archivo | Descripción | Audiencia | Estado |
|---|---------|-------------|-----------|--------|
| **00** | [`00-analisis-comparativo-backend-vs-documentacion.md`](00-analisis-comparativo-backend-vs-documentacion.md) | **Análisis exhaustivo** comparando cada RF/RNF/RN/CA/Vector/WBS contra código real. Matriz de cobertura, gaps críticos, deuda técnica cuantificada. | Arquitectos, Tech Leads, PM | ✅ Completo |
| **01** | [`01-resultados-evaluacion-tecnica.md`](01-resultados-evaluacion-tecnica.md) | **Scorecard técnico** con puntuación ponderada (61.1/100), estado de 14 Criterios de Aceptación, 7 Vectores de Amenaza, 15 RNF, Gates de Calidad. | QA, Security, Management | ✅ Completo |
| **02** | [`02-puntos-mejora-backend.md`](02-puntos-mejora-backend.md) | **Backlog priorizado** de 25 mejoras (ICE Score), categorizadas: Seguridad Crítica, Funcionalidad Core, Rust Worker, Calidad/Testing, Quick Wins, Arquitectónicas. | Dev Team, Sprint Planning | ✅ Completo |
| **03** | [`03-toma-decisiones-tecnicas.md`](03-toma-decisiones-tecnicas.md) | **ADR (Architecture Decision Records)** - 10 decisiones documentadas: Tenancy RLS, JWT Asimétrico, AES-GCM, Concurrencia Carnets, Rust Worker, Formato Hora 12h, White-Label Config, Auditoría Inmutable, Rate Limiting, Testing Strategy. | Arquitectos, Tech Leads | ✅ Completo |
| **04** | [`04-recomendaciones-tecnicas.md`](04-recomendaciones-tecnicas.md) | **Guía de implementación** con código listo para: JWT Ed25519, Triggers SQL, Sanitización Foto, Validaciones DNI/E.164, Endpoints Core (Pre-reg, Check-in, Check-out), Rust Worker Arquitectura, Testing (pytest, factories, RLS breach, k6), Observabilidad, CI/CD. | Developers, Backend Team | ✅ Completo |
| **05** | [`05-white-label-readiness.md`](05-white-label-readiness.md) | **Análisis White-Label** multi-institución: gaps por capa, `OrganizacionConfig` model, `ConfigResolver`, Frontend Theming Engine, Plantillas WhatsApp/Org, Dominios+ACME, Onboarding API, i18n, Roadmap 11 semanas. | Producto, Arquitectos, Frontend | ✅ Completo |
| **06** | [`06-plan-accion-inmediato.md`](06-plan-accion-inmediato.md) | **Plan Sprint 0 (2 semanas)** día a día: 10 días hábiles con tareas, responsables, validaciones, DoD, métricas de éxito, riesgos. Enfoque: Seguridad Crítica + Endpoints Core + Testing + Rust Foundation. | Todo el equipo, Sprint 0 | ✅ Completo |

---

## 🎯 Resumen Ejecutivo de Hallazgos

### Estado Actual del Backend
```
┌─────────────────────────────────────────────────────────────────┐
│                    SCORE GLOBAL: 61.1 / 100                     │
├──────────────────┬──────────────────────────────────────────────┤
│ 🟢 FORTALEZAS    │ • Arquitectura Multi-Tenant (RLS + Middleware)│
│                  │ • Modelos de datos completos y bien diseñados │
│                  │ • Seguridad por diseño (Threat Model aplicado)│
│                  │ • Docker/Infraestructura production-ready     │
│                  │ • Documentación técnica exhaustiva            │
├──────────────────┼──────────────────────────────────────────────┤
│ 🔴 GAPS CRÍTICOS │ • **JWT usa HS256 simétrico** (debe ser EdDSA)│
│                  │ • **Triggers auditoría inmutables FALTANTES** │
│                  │ • **Índice único parcial carnet NO migrado**  │
│                  │ • **0 endpoints operativos** (Pre-reg, Check-in,│
│                  │   Check-out, Foto, Carnets CRUD)              │
│                  │ • **Rust Worker = solo heartbeat** (esqueleto) │
│                  │ • **0 tests** (unit, integration, RLS, load)  │
│                  │ • **Sanitización foto NO implementada** en view│
├──────────────────┼──────────────────────────────────────────────┤
│ 🟡 WHITE-LABEL   │ Arquitectura lista (95%), Configuración 60%,  │
│                  │ Frontend 0%, Onboarding 0%, i18n 10%          │
└──────────────────┴──────────────────────────────────────────────┘
```

### Criterios de Aceptación (CA) - Baseline
| CA | Descripción | Estado |
|----|-------------|--------|
| CA-09 | Aislamiento sedes (403 + RLS 0 rows) | ✅ **PASA** |
| CA-10 | Carnets homónimos coexisten | ✅ **PASA** |
| CA-01 a CA-08, CA-11 a CA-14 | Requieren endpoints + tests | ❌ **FALLAN** |

---

## 🚀 Próximos Pasos Inmediatos (Esta Semana)

### Día 1-2: **Seguridad Crítica** (Bloquean todo)
1. **JWT Ed25519** - Generar claves, actualizar `simplejwt`, JWKS endpoint
2. **Triggers Auditoría** - Migración `RunSQL` con `REVOKE` + `RAISE EXCEPTION`
3. **Índice Carnet Activo** - Migración `CREATE UNIQUE INDEX ... WHERE estado='EN_INSTALACIONES'`

### Día 3-4: **Fundamentos Testing + Sanitización**
4. **pytest + factories + RLS breach tests** (5 modelos core)
5. **Sanitización Foto** - `image_service.py` con Pillow re-encode + AES-GCM
6. **Validaciones DNI VE + E.164** - Validators reutilizables en modelos

### Día 5-10: **Endpoints Core MVP + Rust Foundation**
7. **Pre-registro API** + validaciones negocio
8. **Check-in Transaccional** - `select_for_update(nowait=True)` + foto + carnet + alerta
9. **Check-out** - Estados carnet + Incidentes + Liberación parking
10. **Foto GET** - RBAC + Descifrado + Auditoría VIEW_SENSITIVE
11. **Rust Worker** - Config, Redis Pool, ZSET Consumer Lua, Django Verificación

---

## 📊 Métricas de Progreso (Actualizar Semanalmente)

| Métrica | Baseline (27/11) | Target Sprint 0 | Target Sprint 4 (Go-Live) |
|---------|------------------|-----------------|---------------------------|
| **Score Global** | 61.1 | 75 | 90+ |
| **Endpoints Core Funcionales** | 4/15 | 8/15 | 15/15 |
| **Tests Unitarios Coverage** | 0% | 50% | ≥80% |
| **RLS Breach Tests** | 0/5 | 5/5 | 15/15 (all models) |
| **Test Concurrencia Carnet** | N/A | ✅ Pasa | ✅ Pasa |
| **Rust Worker Funcionalidad** | 0% | 30% (ZSET+Verify) | 100% |
| **Vulnerabilidades Críticas SAST** | N/A | 0 | 0 |
| **JWT Algorithm** | HS256 | EdDSA | EdDSA + Rotación |
| **White-Label Config Items** | 0 | 2 (OrgConfig, Resolver) | 10+ |

---

## 🔗 Referencias Cruzadas

| Documento Original | Sección Relevante | Evaluación Relacionada |
|--------------------|-------------------|------------------------|
| `docs/01-requerimientos-y-alcance.md` | 56 RF, 15 RNF, 20 RN | 00 (Cobertura RF), 01 (RNF Status), 02 (Mejoras RF) |
| `docs/02-diseno-tecnico-y-arquitectura.md` | RLS DDL, Rust Arch, API Contracts | 00 (Gaps DDL), 03 (ADR-001,005), 04 (Implementación) |
| `docs/03-modelo-amenazas-y-seguridad-ofensiva.md` | 7 Vectores, Contramedidas | 01 (Vector Status), 03 (ADR-002,003,004), 04 (Sanitización) |
| `docs/04-planificacion-y-wbs-tasks.md` | 4 Fases, 20 Tasks, DoD | 00 (WBS Coverage), 01 (Gate Status), 06 (Sprint 0 Plan) |
| `docs/05-matriz-trazabilidad-y-criterios-aceptacion.md` | 14 CA, Matriz Trazabilidad | 01 (CA Baseline), 02 (Mejoras por CA) |
| `docs/06-backend-evaluation-checklist.md` | 11 Breakpoints | 01 (Breakpoint Status), 06 (Plan para pasar) |

---

## 📝 Cómo Usar Esta Carpeta

1. **Para Sprint Planning**: Leer `02-puntos-mejora-backend.md` (priorizado) + `06-plan-accion-inmediato.md` (día a día)
2. **Para Decisiones Arquitectónicas**: Consultar `03-toma-decisiones-tecnicas.md` (ADR) antes de cambiar diseño
3. **Para Implementar**: Seguir código en `04-recomendaciones-tecnicas.md` (copy-paste adaptado)
4. **Para White-Label**: `05-white-label-readiness.md` define roadmap y modelos necesarios
5. **Para QA/Security**: `01-resultados-evaluacion-tecnica.md` tiene criterios de aceptación y vectores
6. **Para Management**: `00-analisis-comparativo-backend-vs-documentacion.md` resume todo en 1 doc

---

## 🔄 Mantenimiento de Esta Carpeta

| Evento | Acción Requerida |
|--------|------------------|
| **Fin de Sprint** | Actualizar métricas en `README.md` + mover items completados en `02-puntos-mejora-backend.md` |
| **Nueva Decisión Arquitectónica** | Añadir ADR en `03-toma-decisiones-tecnicas.md` (formato ADR-XXX) |
| **Hallazgo Seguridad/Pentest** | Añadir en `01-resultados-evaluacion-tecnica.md` (Vector Status) + crear mejora en `02` |
| **Cambio Requisitos White-Label** | Actualizar `05-white-label-readiness.md` + `00` (cobertura) |
| **Release a Producción** | Archivar versión actual en `docs/evaluaciones/archive/YYYY-MM-DD/` + crear baseline nuevo |

---

*Esta carpeta es el **registro vivo** de la calidad técnica del backend. Debe actualizarse en cada sprint y revisarse en retrospecivas.*