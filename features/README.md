# 📋 SCGV — Mapa Maestro de Features y Roadmap de Producto

**Sistema:** Control y Gestión de Visitantes (SCGV)  
**Organización piloto:** Hidroven  
**Versión del Mapa:** 1.0  
**Fecha:** 2026-11-27  
**Clasificación:** Estratégico — Producto

---

## Resumen Ejecutivo

```
SCGV v1.0 (MVP)       → Recepción, Visitantes, Carnets, Alertas WhatsApp
SCGV v1.5 (Mejoras)   → Novedades, Temas, Croquis Estacionamiento, Reportes
SCGV v2.0 (Avanzado)  → Firma digital CA, TSA RFC 3161, App móvil, Sensores IoT
```

---

## 🗂️ Inventario de Features Documentadas

| # | Feature | Archivo | Versión | Estado | Prioridad |
|---|---------|---------|---------|--------|-----------|
| **F-01** | [Libro Digital de Novedades](./feature_libro_novedades.md) | `feature_libro_novedades.md` | v1.5 | ✅ Documentada + Mejoras aplicadas | 🔴 Alta |
| **F-02** | [Sistema de Diseño y Temas](./feature_diseno_temas.md) | `feature_diseno_temas.md` | v1.5 | ✅ Documentada | 🔴 Alta |
| **F-03** | [Croquis de Estacionamiento](./feature_croquis_estacionamiento.md) | `feature_croquis_estacionamiento.md` | v1.5 | ✅ Documentada | 🟠 Media |
| **F-04** | [Reportes y Dashboard Ejecutivo](./feature_reportes_dashboard.md) | `feature_reportes_dashboard.md` | v1.5 | ✅ Documentada | 🟠 Media |
| **F-05** | [Arquitectura PWA & Offline-First](./plan_pwa_offline_first.md) | `plan_pwa_offline_first.md` | v1.5 | ✅ Planificada (Sustituye App Móvil) | 🔴 Alta |
| **F-06** | [Plan Frontend ABC Modular](./plan_frontend_abc.md) | `plan_frontend_abc.md` | v1.0 | ✅ En Ejecución (Fases A-E listas) | 🔴 Alta |
| **F-07** | Seguridad Eventos (consolidado previo) | `feature_security_events.md` | v1.0 | ⚠️ Supersedida por F-01 | — |

---

## 🏗️ Arquitectura de Versiones

```mermaid
flowchart LR
    subgraph v10["v1.0 — MVP (en desarrollo)"]
        M1["Visitantes & Recepción\n(Check-in / Check-out)"]
        M2["Carnets & Credenciales\n(Inventario Físico)"]
        M3["Estacionamiento\n(Texto libre — básico)"]
        M4["Alertas WhatsApp\n(Rust Worker)"]
        M5["AuditLog\n(app: audit)"]
        M6["Multi-sede RLS\n(PostgreSQL + Django)"]
    end

    subgraph v15["v1.5 — Mejoras Planificadas"]
        F01["F-01: Libro Novedades\n(Digital + QR + PDF)"]
        F02["F-02: Design System\n(Temas + Logo + Dark Mode)"]
        F03["F-03: Croquis Parking\n(SVG interactivo + Reservas)"]
        F04["F-04: Reportes & Dashboard\n(Analítica ejecutiva)"]
    end

    subgraph v20["v2.0 — Avanzado (Futuro)"]
        V01["Firma CA pública\n(LMDFE avanzada)"]
        V02["Sellado TSA RFC 3161"]
        V03["PWA Offline"]
        V04["IoT / Sensores"]
        V05["LPR / OCR Placas"]
    end

    v10 --> v15
    v15 --> v20
```

---

## 📆 Roadmap de Implementación

```mermaid
flowchart LR
    A["Fase 0\nCimientos\n2 sem"] --> B["Fase 1\nMVP Core\n5 sem"]
    B --> C["Fase 2\nRust Alertas\n3 sem"]
    C --> D["Fase 3\nHardening\n3 sem"]
    D --> E["Fase 4\nPiloto\n2 sem"]
    E --> F["v1.0\nProducción"]
    F --> G["v1.5\nFeatures\n10 sem"]
    G --> H["v2.0\nAvanzado"]
```

| Fase | Período Estimado | Contenido |
|------|-----------------|-----------|
| **Fase 0–4 (v1.0 MVP)** | Sem 1–17 | Visitantes, Carnets, Alertas, Hardening, Piloto |
| **v1.5 — F-02 Design System** | Sem 18–22 | Temas + Logo + Dark Mode (prerequisito visual de F-01, F-03, F-04) |
| **v1.5 — F-01 Novedades** | Sem 23–33 | Libro Digital 11 sprints (ver `mejora-libro-novedades/`) |
| **v1.5 — F-03 Croquis** | Sem 23–32 | Parking interactivo (en paralelo con F-01) |
| **v1.5 — F-04 Reportes** | Sem 30–35 | Dashboard ejecutivo (depende de datos de F-01 y F-03) |
| **v2.0** | A definir | Firma digital avanzada, TSA, PWA, IoT |

---

## 🔗 Mapa de Dependencias entre Features

```mermaid
flowchart TD
    CORE["v1.0 Core\n(Visitantes, Carnets,\nAlertas, AuditLog)"]
    F02["F-02\nDesign System\n(Prerequisito visual)"]
    F01["F-01\nLibro Novedades"]
    F03["F-03\nCroquis Parking"]
    F04["F-04\nReportes Dashboard"]

    CORE --> F02
    F02 --> F01
    F02 --> F03
    F02 --> F04
    F01 --> F04
    F03 --> F04
    CORE --> F01
    CORE --> F03
    CORE --> F04
```

**F-02 (Design System) es prerequisito visual** de todas las demás features v1.5, ya que los componentes UI de F-01, F-03 y F-04 deben usar el sistema de tokens.

---

## 📂 Estructura de la Carpeta `features/`

```
features/
├── README.md                               ← Este archivo (mapa maestro)
├── plan_pwa_offline_first.md               ← F-05: PWA Local-First (elimina app móvil nativa)
├── plan_frontend_abc.md                    ← F-06: Plan Frontend ABC por tareas simples
├── feature_libro_novedades.md              ← F-01 completo (v2.0 con mejoras)
├── feature_diseno_temas.md                 ← F-02 completo
├── feature_croquis_estacionamiento.md      ← F-03 completo
├── feature_reportes_dashboard.md           ← F-04 completo
├── feature_security_events.md              ← Obsoleto (supersedido por F-01)
└── mejora-libro-novedades/                 ← Artefactos técnicos de F-01 v2.0
    ├── README.md                           ← Resumen mejoras (91→98/100)
    ├── 01-modelos-faltantes.py
    ├── 02-hash-service.py
    ├── 03-permissions.py
    ├── 04-celery-tasks.py
    ├── 05-tests-integridad.py
    ├── 06-notification-service.py
    ├── 07-pdf-service.py
    └── 08-feature-libro-novedades-v2.md
```

---

## ⚡ Quick Reference — Decisiones de Diseño Transversales

| Decisión | Aplica a | Justificación |
|----------|---------|---------------|
| **CSS Custom Properties + Tailwind** | F-02, F-01, F-03, F-04 | Sin recompilación; tema dinámico en runtime |
| **SHA-256 + HMAC + Merkle seal** | F-01 | ISO 27001 A.8.15, NIST AU-9, LMDFE Art.16 |
| **SELECT FOR UPDATE en asignaciones** | F-03 | Prevención de condición de carrera en puestos |
| **React SVG nativo (sin D3/Konva)** | F-03 | Sin lock-in, accesibilidad nativa, < 500 elementos |
| **API pública `/api/branding/active/`** | F-02 | El tema carga antes del primer render, con fallback |
| **Celery Beat para purga/retención** | F-01 | ISO 27002:2022 retención ≥ 3 años |
| **Redis cache 5 min para branding** | F-02 | Equilibrio entre actualización y rendimiento |
| **Zustand para estado global** | F-02, F-03, F-04 | Ya instalado en el proyecto, sin overhead |
| **weasyprint para PDF** | F-01, F-04 | Python-native, sin dependencias JS/Node |
| **PostgreSQL full-text search** | F-01, F-04 | Sin Elasticsearch; stack existente |

---

*Documento de referencia del equipo. Actualizar al iniciar cada sprint de cada feature.*
