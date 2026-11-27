# 📊 Feature: Reportes y Dashboard Ejecutivo

**Sistema:** Control y Gestión de Visitantes (SCGV)  
**Versión del Documento:** 1.0  
**Fecha:** 2026-11-27  
**Clasificación:** Técnico — Analítica de Negocio  
**Versión de producto:** v1.5  
**Estado:** Propuesta para revisión

---

## Tabla de Contenidos

1. [Contexto y Justificación](#1-contexto-y-justificación)
2. [Definición del Problema](#2-definición-del-problema)
3. [Alcance de la Feature](#3-alcance-de-la-feature)
4. [Actores y Casos de Uso](#4-actores-y-casos-de-uso)
5. [Catálogo de Reportes](#5-catálogo-de-reportes)
6. [Requerimientos Funcionales](#6-requerimientos-funcionales)
7. [Requerimientos No Funcionales](#7-requerimientos-no-funcionales)
8. [Arquitectura del Módulo](#8-arquitectura-del-módulo)
9. [Modelo de Datos — Vistas y Agregados](#9-modelo-de-datos--vistas-y-agregados)
10. [Dashboard Visual — Componentes](#10-dashboard-visual--componentes)
11. [API REST — Endpoints](#11-api-rest--endpoints)
12. [Exportación de Reportes](#12-exportación-de-reportes)
13. [Plan de Implementación (Sprints)](#13-plan-de-implementación-sprints)
14. [Criterios de Aceptación](#14-criterios-de-aceptación)
15. [Riesgos y Mitigaciones](#15-riesgos-y-mitigaciones)
16. [Dependencias Técnicas](#16-dependencias-técnicas)
17. [Mejoras Futuras (Roadmap)](#17-mejoras-futuras-roadmap)

---

## 1. Contexto y Justificación

El SCGV acumula diariamente datos operativos de alto valor en sus módulos:

| Módulo | Datos generados |
|--------|----------------|
| **Visitantes** | Visitas diarias, horarios pico, departamentos más visitados, visitantes recurrentes |
| **Carnets** | Carnets asignados, extraviados, tiempo promedio de retención, alertas |
| **Estacionamiento** | Ocupación por zona, tiempo de permanencia, puestos más usados |
| **Novedades** | Incidentes por tipo/severidad/turno/guardia, tendencias de seguridad |
| **AuditLog** | Acciones del sistema, intentos de acceso, operaciones críticas |

Hoy estos datos existen en la base de datos pero **no hay ninguna interfaz que los consolide, agregue y presente** de forma útil para quien toma decisiones: el `super_admin` de Hidroven o el `admin_sede` de cada instalación.

El RF-56 del SRS establece:
> *"Generación de reportes ejecutivos consolidados a nivel organizacional con segmentación por sede."*

Esta feature lo implementa.

---

## 2. Definición del Problema

> **¿Cómo convertir los datos operativos distribuidos en múltiples módulos del SCGV en información útil, visual y exportable para los administradores y la dirección, sin impactar el rendimiento del sistema operativo?**

La respuesta es un **módulo de reportes** basado en:
1. **Vistas materializadas en PostgreSQL** que pre-agregan los datos para no afectar las queries operativas.
2. **Dashboard React** con gráficos interactivos usando una librería ligera del stack ya disponible.
3. **API de reportes** con caché Redis para consultas repetidas.
4. **Exportación a PDF y Excel/CSV** para presentación a la dirección.
5. **Reportes programados** vía Celery que se envían por email de forma periódica.

> [!NOTE]
> Esta feature **consume datos** de los otros módulos (Visitantes, Carnets, Novedades, Estacionamiento). No genera datos propios. Por eso depende lógicamente de que los módulos fuente estén implementados.

---

## 3. Alcance de la Feature

### 3.1. Dentro del Alcance (In-Scope v1.5)

- **Dashboard operativo** (actualización cada 5 minutos): métricas del día en curso para `admin_sede`.
- **Dashboard ejecutivo** (datos históricos): vistas de semana/mes/año para `super_admin`.
- **8 reportes estándar** (ver catálogo en sección 5) con filtros por sede, período y categoría.
- **Exportación** de cualquier reporte a **PDF** (imprimible) y **CSV/Excel**.
- **Reportes programados**: el `admin_sede` puede suscribirse a un reporte semanal automático por email.
- **Integración con el Design System** (F-02): los gráficos usan los colores del tema de la organización/sede.
- **Segmentación por sede**: el `super_admin` ve datos consolidados cross-sede; el `admin_sede` solo ve su sede.
- **Acceso a AuditLog resumido**: resumen de acciones del sistema (sin datos sensibles) para el `auditor`.

### 3.2. Fuera del Alcance (Out-of-Scope v1.5)

- Motor de BI embebido tipo Power BI, Metabase o Looker.
- Reportes ad-hoc con query builder (arrastrar campos, filtros libres).
- Alertas basadas en umbrales de los reportes (ej. "si visitas > 200/día, notificar").
- Integración con sistemas externos de BI o data warehouse.
- Análisis predictivo o machine learning.

---

## 4. Actores y Casos de Uso

| Actor | Acceso y Capacidades |
|-------|---------------------|
| `super_admin` | Dashboard ejecutivo global. Todos los reportes cross-sede. Exportación. Comparativas entre sedes. |
| `admin_sede` | Dashboard operativo de su sede. Reportes de su sede. Exportación. Suscripción a reportes automáticos. |
| `auditor` | Solo lectura de reportes de su sede asignada. Acceso al resumen de AuditLog. Sin exportación masiva. |
| `seguridad` | Solo el panel de "Seguridad Hoy": resumen de visitas activas, carnets pendientes y novedades del turno. |
| `recepcion` | Sin acceso a reportes. Solo los contadores operativos del módulo de recepción (en su propio módulo). |

---

## 5. Catálogo de Reportes

### R-01 — Visitas: Resumen Operativo Diario

**Propósito:** Fotografía del día para el `admin_sede`.  
**Período:** Hoy (actualizado cada 5 min durante el día operativo).  
**Métricas:**
- Total de visitas en el día.
- Distribución por estado: Pre-registradas, En instalaciones, Finalizadas, Canceladas.
- Visitas por hora del día (gráfico de barras: horario pico de entrada/salida).
- Top 5 departamentos más visitados.
- Tiempo promedio de permanencia.
- Visitantes con más de N horas sin check-out (alerta visual).

---

### R-02 — Visitas: Histórico por Período

**Propósito:** Análisis de tendencias para planificación operativa.  
**Período:** Semana / Mes / Trimestre / Año o rango personalizado.  
**Métricas:**
- Visitas totales por período con comparativa vs período anterior.
- Evolución diaria/semanal (gráfico de línea).
- Distribución por tipo de ingreso: Peatonal, Vehicular, Acompañado.
- Distribución por departamento de destino (gráfico de pastel).
- Visitantes nuevos vs recurrentes.
- Horas pico de la semana (mapa de calor día × hora).
- Top 10 visitantes más frecuentes (anonimizados para el `auditor`).

---

### R-03 — Carnets: Estado e Inventario

**Propósito:** Control del inventario físico de credenciales.  
**Período:** Tiempo real + histórico por mes.  
**Métricas:**
- Inventario actual: Disponibles / Asignados / Extraviados / Dañados / Retenidos.
- Histórico de extraviados por mes (tendencia).
- Tiempo promedio de retención de un carnet en una visita.
- Carnets con más tiempo asignado sin devolución (top 5 en alerta).
- Alertas de WhatsApp enviadas: total, exitosas, fallidas, por motivo.

---

### R-04 — Estacionamiento: Ocupación y Uso

**Propósito:** Gestión de capacidad del estacionamiento (disponible con F-03 activada).  
**Período:** Hoy / Semana / Mes.  
**Métricas:**
- Ocupación actual: libre / ocupado / reservado por zona.
- Curva de ocupación durante el día (% de puestos ocupados por hora).
- Tiempo promedio de permanencia por zona.
- Ranking de puestos más usados.
- Puestos con tiempo de permanencia excedido (historial).
- Eficiencia de uso por zona (% del tiempo ocupados en un período).

> [!NOTE]
> Este reporte activa sus métricas de croquis solo si la **F-03 (Croquis Estacionamiento)** está implementada. Sin F-03, muestra solo estadísticas básicas de texto.

---

### R-05 — Seguridad: Novedades y Eventos

**Propósito:** Análisis de incidentes para el área de seguridad y la dirección.  
**Período:** Turno / Día / Semana / Mes.  
**Métricas:**
- Total de novedades por tipo (Incidente, Acceso no autorizado, Ronda, etc.).
- Distribución por severidad: Informativo / Leve / Moderado / Crítico.
- Evolución temporal de incidentes (tendencia).
- Mapa de calor de incidentes por hora del día y día de la semana.
- Novedades por guardia (productividad de registro del personal).
- Novedades por zona/área de la sede.
- Eventos críticos en el período (tabla detallada con enlace al registro).
- Turnos con más incidentes registrados.

> [!NOTE]
> Este reporte requiere la **F-01 (Libro de Novedades)** implementada.

---

### R-06 — Comparativa Multi-Sede (solo super_admin)

**Propósito:** Vista ejecutiva de Hidroven sobre todas sus sedes.  
**Período:** Mes / Trimestre / Año.  
**Métricas:**
- Visitas totales por sede (gráfico de barras comparativo).
- Incidentes por sede y severidad.
- Ocupación promedio de estacionamiento por sede.
- Carnets extraviados por sede.
- Sedes con mayor actividad vs menor actividad.
- Alertas de WhatsApp enviadas/fallidas por sede.

---

### R-07 — Auditoría del Sistema (solo auditor / super_admin)

**Propósito:** Revisión de integridad operativa del sistema.  
**Período:** Semana / Mes.  
**Métricas:**
- Acciones del AuditLog agrupadas por tipo de acción y actor.
- Intentos fallidos de acceso (login inválido) por IP.
- Operaciones inusuales: acceso a datos fuera de horario, bypass de RLS detectado.
- Cambios de configuración de sede/organización.
- Purgas de retención ejecutadas (novedades, fotos, etc.).
- Resumen de exportaciones realizadas (quién exportó qué y cuándo).

---

### R-08 — Reporte Ejecutivo Mensual (PDF automático)

**Propósito:** Informe consolidado para la dirección, generado automáticamente el 1° de cada mes.  
**Contenido:** Resumen de R-01 a R-06 del mes anterior en un PDF oficial con:
- Logo e identidad visual de la organización (Design System F-02).
- Una página por sección.
- Gráficos renderizados como imágenes SVG/PNG.
- Tabla de incidentes críticos del mes.
- Firma del sistema con hash de integridad.
- QR de validación del documento.

---

## 6. Requerimientos Funcionales

### RF-RPT-01 — Dashboard Operativo en Tiempo Real

- El `admin_sede` dispone de un dashboard con los KPIs del día en curso.
- Los datos se actualizan automáticamente cada 5 minutos sin recargar la página.
- El dashboard muestra:
  - Contador de visitas: en instalaciones / finalizadas hoy / pre-registradas pendientes.
  - Carnets actualmente asignados vs disponibles.
  - Estado del estacionamiento: libre/ocupado/reservado.
  - Últimas 5 novedades registradas hoy.
  - Alertas activas (carnets sin devolver, vehículos con tiempo excedido).

### RF-RPT-02 — Acceso a Reportes Históricos

- El usuario accede a los reportes desde el menú `Reportes` del sidebar.
- Cada reporte tiene:
  - Selector de período (Hoy / Semana / Mes / Trimestre / Año / Rango personalizado).
  - Filtros secundarios según el reporte (sede, departamento, tipo de incidente, etc.).
  - Botón **GENERAR** que llama a la API y renderiza los resultados.
  - Botón **EXPORTAR** (PDF / CSV).
- El resultado se muestra en la misma página (no abre una nueva ventana).

### RF-RPT-03 — Comparativa Multi-Sede

- Solo accesible para `super_admin`.
- Permite seleccionar 2 o más sedes para comparar sus métricas lado a lado.
- Los datos están siempre segmentados por sede; el `super_admin` puede ver el agregado de todas o filtrar.

### RF-RPT-04 — Exportación a PDF

- Cualquier reporte generado puede exportarse a PDF.
- El PDF incluye:
  - Encabezado con logo e identidad visual (tokens del Design System).
  - Título del reporte, período y fecha/hora de generación.
  - Gráficos renderizados como imágenes PNG (generados en el servidor).
  - Tablas de datos detallados.
  - Pie de página con hash de integridad del documento.
- La generación de PDF es asíncrona (Celery): el usuario recibe el PDF cuando esté listo o lo descarga desde un enlace.

### RF-RPT-05 — Exportación a CSV/Excel

- Los datos tabulares de cualquier reporte pueden exportarse a CSV.
- El CSV incluye todos los campos del reporte, incluyendo los que no se muestran en la vista resumida.
- El límite de filas por exportación es de 100.000 registros (configurable).

### RF-RPT-06 — Reportes Programados

- El `admin_sede` puede suscribirse a recibir un reporte por email con frecuencia:
  - Diaria (resumen del día anterior, enviado a las 07:00).
  - Semanal (resumen de la semana, enviado los lunes a las 08:00).
  - Mensual (reporte R-08, enviado el 1° del mes).
- La suscripción se configura desde `Configuración → Reportes Automáticos`.
- El email incluye el PDF adjunto y un resumen de los KPIs más importantes en el cuerpo del mensaje.

### RF-RPT-07 — Mapa de Calor de Visitas

- El reporte R-02 incluye un mapa de calor (tabla día × hora con intensidad de color) que muestra en qué días y horas se concentran las visitas.
- Los colores usan la escala de tokens del Design System (de `color-primary-light` a `color-primary`).

### RF-RPT-08 — Acceso desde el Panel de Seguridad

- El rol `seguridad` tiene acceso a un sub-conjunto del dashboard limitado a:
  - Visitas actualmente en instalaciones.
  - Carnets asignados sin devolver.
  - Novedades del turno actual.
  - Alertas activas.
- Sin acceso a reportes históricos ni exportación.

---

## 7. Requerimientos No Funcionales

| ID | Categoría | Requisito |
|----|-----------|-----------|
| **RNF-RPT-01** | Rendimiento | Los datos del dashboard operativo responden en < 1 s (servidos desde caché Redis). Los reportes históricos complejos responden en < 5 s. |
| **RNF-RPT-02** | Aislamiento | El `admin_sede` nunca ve datos de otra sede. El `super_admin` puede ver cross-sede pero las queries siempre identifican la sede origen. |
| **RNF-RPT-03** | No impacta operaciones | Las queries de reportes usan **vistas materializadas** o **réplica de lectura** (read replica de PostgreSQL) para no competir con las queries operativas. |
| **RNF-RPT-04** | Caché | Los resultados de reportes históricos se cachean en Redis por 15 minutos con clave compuesta de `{reporte_id, sede_id, período}`. |
| **RNF-RPT-05** | Auditabilidad | Cada exportación (PDF, CSV) queda registrada en `AuditLog` con: actor, tipo de reporte, período, sede, timestamp. |
| **RNF-RPT-06** | Seguridad de exportaciones | Los CSV/PDF generados no contienen datos de fotos ni información sensible cifrada. Las fotos nunca se exportan. Los DNI en exportaciones del `auditor` se enmascaran (`V-***5678`). |
| **RNF-RPT-07** | Compatibilidad | Los gráficos SVG/Canvas funcionan en Chrome/Edge moderno. El PDF es compatible con Adobe Acrobat Reader. El CSV usa punto y coma (`;`) como separador (estándar español). |

---

## 8. Arquitectura del Módulo

```mermaid
flowchart TD
    subgraph FE["Frontend React"]
        DASH["DashboardOperativo.tsx\n(KPIs del día, polling 5min)"]
        REPORT_PAGE["ReportePage.tsx\n(Selector período + filtros)"]
        CHARTS["Componentes de Gráficos\n(Recharts / Nativo SVG)"]
        EXPORT_BTN["Botón Exportar\n(PDF / CSV)"]
    end

    subgraph API["Django API — app: reportes"]
        DASHBOARD_API["/api/reportes/dashboard/\n(caché Redis 5min)"]
        REPORT_API["/api/reportes/{tipo}/\n(caché Redis 15min)"]
        EXPORT_API["/api/reportes/{tipo}/export/\n(Celery async)"]
    end

    subgraph DB["PostgreSQL"]
        VISTAS[("Vistas Materializadas\nvisitas_diarias_mv\ncarnets_estado_mv\nnovedades_resumen_mv")]
        TABLAS[("Tablas Operativas\nVisita, Carnet,\nNovedades, AuditLog")]
    end

    REDIS[("Redis\nCaché de reportes\nTTL 5–15 min")]
    CELERY["Celery Worker\nGeneración PDF\nReportes programados"]
    EMAIL["Email SMTP\nReportes automáticos"]
    STORAGE["Storage\nPDFs generados"]

    DASH --> DASHBOARD_API
    REPORT_PAGE --> REPORT_API
    EXPORT_BTN --> EXPORT_API
    DASHBOARD_API --> REDIS
    REPORT_API --> REDIS
    REDIS -->|MISS| VISTAS
    VISTAS --> TABLAS
    EXPORT_API --> CELERY
    CELERY --> VISTAS
    CELERY --> STORAGE
    CELERY --> EMAIL
    CHARTS -.->|"renderiza datos de"| REPORT_API
```

### 8.1. Vistas Materializadas en PostgreSQL

```sql
-- Vista materializada: resumen diario de visitas por sede
CREATE MATERIALIZED VIEW visitas_diarias_mv AS
SELECT
    sede_id,
    DATE(hora_entrada)              AS fecha,
    COUNT(*)                        AS total_visitas,
    COUNT(*) FILTER (WHERE estado = 'EN_INSTALACIONES')  AS en_instalaciones,
    COUNT(*) FILTER (WHERE estado = 'FINALIZADA')        AS finalizadas,
    COUNT(*) FILTER (WHERE tipo_ingreso = 'VEHICULAR')   AS vehiculares,
    AVG(EXTRACT(EPOCH FROM (hora_salida - hora_entrada))/60)
                                    AS duracion_promedio_minutos,
    EXTRACT(HOUR FROM hora_entrada) AS hora_entrada_num
FROM visita
WHERE hora_entrada IS NOT NULL
GROUP BY sede_id, DATE(hora_entrada), EXTRACT(HOUR FROM hora_entrada)
WITH DATA;

-- Índices para la vista
CREATE UNIQUE INDEX ON visitas_diarias_mv (sede_id, fecha, hora_entrada_num);
CREATE INDEX ON visitas_diarias_mv (sede_id, fecha);

-- Job Celery que refresca las vistas cada 5 minutos
-- (o mediante REFRESH MATERIALIZED VIEW CONCURRENTLY en PostgreSQL 9.4+)
```

---

## 9. Modelo de Datos — Vistas y Agregados

El módulo de reportes **no crea tablas propias de datos**. Usa las tablas existentes a través de:

1. **Vistas Materializadas** (pre-agregados en PostgreSQL) para reportes históricos frecuentes.
2. **Queries ORM de Django con annotate/aggregate** para reportes menos frecuentes.
3. **Caché Redis** con TTL diferenciado por tipo de reporte.

### 9.1. Configuración de Reportes Programados

```python
# backend/apps/reportes/models.py

class SuscripcionReporte(SedeModelBase):
    """Configuración de un reporte automático por email."""
    TIPOS = [
        ('R01', 'Visitas: Resumen Diario'),
        ('R02', 'Visitas: Histórico'),
        ('R03', 'Carnets: Estado e Inventario'),
        ('R05', 'Seguridad: Novedades y Eventos'),
        ('R08', 'Reporte Ejecutivo Mensual'),
    ]
    FRECUENCIAS = [
        ('diario',   'Diario (07:00)'),
        ('semanal',  'Semanal (Lunes 08:00)'),
        ('mensual',  'Mensual (Día 1, 08:00)'),
    ]
    
    usuario         = models.ForeignKey('core.Usuario', on_delete=models.CASCADE,
                                        related_name='suscripciones_reporte')
    tipo_reporte    = models.CharField(max_length=5, choices=TIPOS)
    frecuencia      = models.CharField(max_length=10, choices=FRECUENCIAS)
    email_destino   = models.EmailField()
    activa          = models.BooleanField(default=True)
    ultimo_envio    = models.DateTimeField(null=True, blank=True)
    
    class Meta(SedeModelBase.Meta):
        db_table = 'suscripcion_reporte'
        unique_together = [('usuario', 'tipo_reporte', 'frecuencia')]
```

---

## 10. Dashboard Visual — Componentes

### 10.1. Dashboard Operativo (admin_sede)

```
┌──────────────────────────────────────────────────────────────────────┐
│  📊 DASHBOARD — Sede HV-Central   Hoy: Jueves 27/11/2026  16:48     │
├──────────────┬───────────────┬───────────────┬───────────────────────┤
│  VISITAS HOY │  EN INSTALA.  │  CARNETS ASI. │  ESTACION. OCUPADO   │
│    ████ 47   │    ████ 12   │    ████  8   │     ████ 14/22       │
│  +12% ayer   │  🕐 máx: 4h  │  ⚠️ 2 vencid │  🟢 Libre: 8        │
├──────────────┴───────────────┴───────────────┴───────────────────────┤
│  VISITAS POR HORA HOY                                                │
│  25 ┤                                                                │
│  20 ┤        ████                                                    │
│  15 ┤   ██   ████  ██                                               │
│  10 ┤   ██   ████  ████  ██                                         │
│   5 ┤██ ██   ████  ████  ████  ██  ██                              │
│   0 └─────────────────────────────────────────                      │
│      07  08  09  10  11  12  13  14  15  16                         │
├──────────────────────────────────────────────────────────────────────┤
│  ALERTAS ACTIVAS                     │  ÚLTIMAS NOVEDADES           │
│  ⚠️  Carnet SEDE01-042 sin devolver  │  16:40 Ronda perimetral     │
│  🔴 Vehículo ABC-1234: 5h 20min     │  15:55 Acceso no autorizado  │
│  ℹ️  2 visitas pre-reg. para mañana  │  15:30 Comunicación          │
└──────────────────────────────────────────────────────────────────────┘
```

### 10.2. Reporte Histórico — R02 Visitas por Período

```
┌──────────────────────────────────────────────────────────────────────┐
│  📈 VISITAS — Noviembre 2026   Sede: HV-Central   [PDF] [CSV]       │
├─────────────────────────────────────────────────────────────────────-┤
│  Total: 1,247 visitas    Promedio diario: 56.7    vs Oct: +8.3%     │
│                                                                      │
│  EVOLUCIÓN DIARIA (gráfico de línea)                                 │
│  80 ┤                    ·····                                       │
│  60 ┤         ·····  ····     ····                                   │
│  40 ┤  ·····                      ·····                             │
│  20 ┤                                                                │
│      01  05  10  15  20  25  30                                      │
│                                                                      │
│  MAPA DE CALOR: Día × Hora        DEPARTAMENTOS                      │
│         L   M   X   J   V         RRHH      ████████ 312           │
│  08-09  🔴 🔴  🟡  🔴  🟡         Gerencia  ██████   245           │
│  09-10  🔴 🔴  🔴  🔴  🔴         Legal     ████     198           │
│  10-11  🟡 🟡  🟡  🟡  🟡         Sistemas  ████     187           │
│  12-13  🟢 🟢  🟡  🟢  🟢         Otros     ████     305           │
└──────────────────────────────────────────────────────────────────────┘
```

### 10.3. Librería de Gráficos

Se elige **Recharts** por las siguientes razones:
- Basada en React + D3 (internamente), con API declarativa en JSX.
- Compatible con Tailwind CSS y CSS Custom Properties.
- Ligera (~180 KB gzip), sin dependencias de Canvas.
- Responsive nativa.
- Tipos TypeScript incluidos.

```json
{
  "recharts": "^2.12.x"
}
```

---

## 11. API REST — Endpoints

| Método | Endpoint | Rol mínimo | Caché | Descripción |
|--------|----------|-----------|-------|-------------|
| `GET` | `/api/reportes/dashboard/` | `admin_sede` | 5 min | KPIs del día en curso |
| `GET` | `/api/reportes/seguridad-hoy/` | `seguridad` | 2 min | Vista del día para guardia |
| `GET` | `/api/reportes/visitas/resumen/` | `admin_sede` | 15 min | R-01: resumen diario |
| `GET` | `/api/reportes/visitas/historico/` | `admin_sede` | 15 min | R-02: histórico con período |
| `GET` | `/api/reportes/visitas/heatmap/` | `admin_sede` | 15 min | Mapa de calor día × hora |
| `GET` | `/api/reportes/carnets/` | `admin_sede` | 10 min | R-03: carnets e inventario |
| `GET` | `/api/reportes/estacionamiento/` | `admin_sede` | 10 min | R-04: ocupación parking |
| `GET` | `/api/reportes/novedades/` | `admin_sede` | 15 min | R-05: novedades y eventos |
| `GET` | `/api/reportes/multi-sede/` | `super_admin` | 30 min | R-06: comparativa sedes |
| `GET` | `/api/reportes/auditoria/` | `auditor` | 15 min | R-07: resumen audit log |
| `POST` | `/api/reportes/exportar/` | `admin_sede` | — | Genera PDF/CSV (async Celery) |
| `GET` | `/api/reportes/exportar/{job_id}/` | `admin_sede` | — | Descarga el archivo generado |
| `GET` | `/api/reportes/suscripciones/` | `admin_sede` | — | Listar suscripciones activas |
| `POST` | `/api/reportes/suscripciones/` | `admin_sede` | — | Crear suscripción de reporte |
| `DELETE` | `/api/reportes/suscripciones/{id}/` | `admin_sede` | — | Cancelar suscripción |

### 11.1. Parámetros comunes de query

```
?periodo=mes                   # hoy | semana | mes | trimestre | anio
?fecha_inicio=2026-11-01       # Rango personalizado (inicio)
?fecha_fin=2026-11-30          # Rango personalizado (fin)
?sede_id=uuid-sede             # Solo para super_admin multi-sede
?formato=json                  # json (default) | csv | pdf
```

---

## 12. Exportación de Reportes

### 12.1. Flujo de Exportación a PDF (Asíncrono)

```mermaid
sequenceDiagram
    participant U as Usuario
    participant FE as React
    participant API as Django
    participant CEL as Celery
    participant STORE as Storage

    U->>FE: Click "Exportar PDF"
    FE->>API: POST /api/reportes/exportar/\n{tipo, período, formato: "pdf"}
    API->>CEL: Encola tarea generate_report_pdf.delay()
    API-->>FE: 202 Accepted {job_id: "uuid"}
    FE->>FE: Muestra spinner "Generando PDF..."
    
    CEL->>CEL: Consulta datos (vistas materializadas)
    CEL->>CEL: Renderiza gráficos como SVG/PNG
    CEL->>CEL: Genera HTML con weasyprint → PDF
    CEL->>STORE: Guarda PDF (TTL 1 hora)
    CEL->>API: Marca job como LISTO

    FE->>API: GET /api/reportes/exportar/{job_id}/
    API-->>FE: 200 OK + URL firmada del PDF
    FE-->>U: Descarga automática del PDF
```

### 12.2. Contenido del PDF de Reporte

```
╔══════════════════════════════════════════════════════════╗
║  [LOGO]  REPORTE DE VISITAS — NOVIEMBRE 2026            ║
║          Sede: HV-Central   Generado: 2026-11-27 16:48  ║
╠══════════════════════════════════════════════════════════╣
║  RESUMEN EJECUTIVO                                       ║
║  Total visitas: 1,247  |  Promedio diario: 56.7         ║
║  Incremento vs mes anterior: +8.3%                      ║
╠══════════════════════════════════════════════════════════╣
║  [Gráfico de evolución diaria — imagen PNG]              ║
╠══════════════════════════════════════════════════════════╣
║  [Tabla de departamentos más visitados]                  ║
╠══════════════════════════════════════════════════════════╣
║  [Mapa de calor día × hora]                              ║
╠══════════════════════════════════════════════════════════╣
║  Integridad: SHA-256: a3f9...c12e                        ║
║  Este reporte fue generado por SCGV v1.5                 ║
╚══════════════════════════════════════════════════════════╝
```

---

## 13. Plan de Implementación (Sprints)

| Sprint | Duración | Entregables | Prioridad |
|--------|----------|-------------|-----------|
| **S-1: Vistas Materializadas + API base** | 1 semana | Vistas `visitas_diarias_mv`, `carnets_estado_mv`. Job Celery de refresh. API `/dashboard/` y `/visitas/resumen/` con caché Redis. | 🔴 Alta |
| **S-2: Dashboard Operativo (React)** | 1 semana | `DashboardOperativo.tsx`: 4 KPI cards, gráfico de visitas por hora, panel de alertas, novedades recientes. Polling 5 min. | 🔴 Alta |
| **S-3: Reportes Históricos R-02 y R-03** | 1 semana | Selector de período, queries históricas, gráfico de línea (Recharts), gráfico de pastel por departamento. R-03 carnets. | 🔴 Alta |
| **S-4: Mapa de Calor + Multi-Sede** | 1 semana | Componente `HeatmapChart.tsx`. API `/visitas/heatmap/`. Reporte R-06 multi-sede para `super_admin`. | 🟠 Media |
| **S-5: R-05 Novedades y R-04 Estacionamiento** | 1 semana | Reportes de Novedades (requiere F-01 activada) y Estacionamiento (requiere F-03 activada). Integración condicional. | 🟠 Media |
| **S-6: Exportación PDF y CSV** | 1 semana | Tarea Celery `generate_report_pdf`. PDF con gráficos renderizados. CSV con todos los campos. Job de limpieza de PDFs expirados. | 🟠 Media |
| **S-7: Reportes Programados** | 1 semana | Modelo `SuscripcionReporte`. Celery Beat tasks. Email con PDF adjunto. R-08 mensual automatizado. | 🟡 Baja |
| **S-8: Hardening y Pruebas** | 1 semana | Tests de rendimiento (caché, queries < 5s). Tests de aislamiento multi-sede. Revisión de exportaciones con datos sensibles. | 🟡 Baja |

**Duración total estimada:** 8 semanas.  
**MVP funcional (S-1 a S-3):** 3 semanas — dashboard operativo y reportes básicos de visitas y carnets.

---

## 14. Criterios de Aceptación

### CA-RPT-01 — Dashboard en Tiempo Real
> ✅ **Dado** que el `admin_sede` abre el dashboard a las 09:00,  
> **cuando** se registra una nueva visita a las 09:03,  
> **entonces** el contador del dashboard se actualiza automáticamente en máximo 5 minutos sin recargar la página.

### CA-RPT-02 — Aislamiento Multi-Sede
> ✅ **Dado** que el `admin_sede` de la Sede A consulta el reporte R-02,  
> **cuando** se ejecuta la query,  
> **entonces** los datos retornados pertenecen exclusivamente a la Sede A, aunque existan datos de otras sedes en la misma BD.

### CA-RPT-03 — Performance de Reportes
> ✅ **Dado** que el `admin_sede` solicita el reporte R-02 del mes anterior,  
> **cuando** la API responde,  
> **entonces** el tiempo de respuesta es < 5 segundos (p95), gracias a las vistas materializadas y caché Redis.

### CA-RPT-04 — Exportación PDF
> ✅ **Dado** que el usuario solicita exportar el reporte R-02 a PDF,  
> **cuando** Celery procesa la tarea,  
> **entonces** en < 30 segundos el PDF está disponible para descarga, contiene todos los gráficos, el hash de integridad y el logo de la organización.

### CA-RPT-05 — Reporte Programado
> ✅ **Dado** que el `admin_sede` tiene activa la suscripción "Reporte Semanal los Lunes",  
> **cuando** llega el lunes a las 08:00,  
> **entonces** recibe en su email el PDF del reporte de la semana anterior con asunto "[SCGV] Reporte Semanal — Sede HV-Central — Sem 48/2026".

### CA-RPT-06 — Datos Sensibles en Exportaciones
> ✅ **Dado** que el `auditor` exporta un CSV de visitas,  
> **cuando** abre el archivo,  
> **entonces** los DNI aparecen enmascarados (`V-***5678`) y no hay URLs de fotos de visitantes.

### CA-RPT-07 — Vista de Seguridad
> ✅ **Dado** que el `seguridad` abre el sistema,  
> **cuando** navega a su panel,  
> **entonces** ve exclusivamente: visitas en instalaciones, carnets asignados y las últimas novedades de su turno — sin acceso a reportes históricos ni exportación.

---

## 15. Riesgos y Mitigaciones

| Riesgo | Probabilidad | Impacto | Mitigación |
|--------|-------------|---------|-----------|
| **Queries de reportes degradan performance operativa** | Media | Alto | Vistas materializadas en PostgreSQL + caché Redis. Límite de concurrencia en Celery para generación de PDF. |
| **Vista materializada desactualizada** | Media | Medio | Job Celery que refresca `CONCURRENTLY` cada 5 minutos. El dashboard muestra el timestamp del último refresh. |
| **PDF con gráficos vacíos** | Baja | Medio | Si un módulo (Novedades, Parking) no está activo, el reporte omite esa sección con una nota: "Módulo no disponible". |
| **Exportaciones masivas sobrecargan el storage** | Baja | Bajo | TTL de 1 hora en los PDFs generados. Job de limpieza en Celery Beat. Límite de 100.000 filas en CSV. |
| **Recharts incompatible con weasyprint en PDF** | Media | Medio | El PDF usa gráficos renderizados en el servidor como imágenes PNG (Matplotlib o pygal), no el SVG de Recharts del frontend. |
| **Datos de otras sedes en reporte multi-sede** | Baja | Crítico | Todas las queries de reportes incluyen filtro por `sede_id` explícito inyectado desde el middleware Django; imposible omitirlo. |

---

## 16. Dependencias Técnicas

### 16.1. Frontend — nueva dependencia

```json
{
  "recharts": "^2.12.x"    // Librería de gráficos React
}
```

### 16.2. Backend Python

```
# Agregar a requirements.txt
matplotlib==3.9.x           # Renderizado de gráficos en el servidor para PDF
# weasyprint ya está en F-01 (Libro de Novedades)
# celery y django-celery-beat ya están en el proyecto
```

### 16.3. Variables de Entorno

```env
# Reportes
REPORTES_CACHE_TTL_DASHBOARD=300          # 5 minutos
REPORTES_CACHE_TTL_HISTORICO=900          # 15 minutos
REPORTES_PDF_TTL_SEGUNDOS=3600            # 1 hora (expiración del PDF generado)
REPORTES_CSV_MAX_FILAS=100000
REPORTES_EMAIL_REMITENTE=reportes@scgv.hidroven.gob.ve
REPORTES_MV_REFRESH_MINUTOS=5            # Frecuencia de refresh de vistas materializadas
```

### 16.4. Nueva App Django

```
backend/apps/reportes/
├── __init__.py
├── apps.py
├── migrations/
│   └── 0001_initial.py         ← Solo SuscripcionReporte
├── models.py
├── serializers.py
├── views.py
├── urls.py
├── permissions.py
├── cache.py                    ← Lógica de invalidación de caché Redis
├── queries/
│   ├── visitas.py              ← Queries ORM para reportes de visitas
│   ├── carnets.py
│   ├── novedades.py
│   ├── estacionamiento.py
│   └── auditoria.py
├── tasks.py                    ← Celery: generate_pdf, send_email, refresh_mv
├── pdf_renderer.py             ← Matplotlib + weasyprint para gráficos en PDF
└── tests/
    ├── test_queries.py
    ├── test_cache.py
    ├── test_pdf_renderer.py
    └── test_suscripciones.py
```

---

## 17. Mejoras Futuras (Roadmap)

| ID | Mejora | Justificación | Versión |
|----|--------|--------------|---------|
| **MF-RPT-01** | **Query builder (reportes ad-hoc)** | Permite a los usuarios construir sus propios reportes seleccionando campos, filtros y agrupaciones sin código. Convierte el módulo en un mini-BI. | v2.0 |
| **MF-RPT-02** | **Alertas basadas en umbrales** | Si visitas > umbral configurable, o incidentes críticos > N en la semana, el sistema notifica automáticamente al `admin_sede`. | v2.0 |
| **MF-RPT-03** | **Integración con herramientas BI externas** | API compatible con Power BI, Metabase o Grafana para consumir los datos del SCGV desde herramientas de BI corporativas. | v2.0 |
| **MF-RPT-04** | **Dashboard en pantalla de TV (modo kiosco)** | Vista de solo lectura optimizada para pantalla grande en la sala de seguridad, mostrando el croquis de estacionamiento + visitas activas + novedades. | v2.0 |
| **MF-RPT-05** | **Análisis predictivo de horarios pico** | Machine learning simple (regresión) para predecir el volumen de visitas del día siguiente y sugerir refuerzo de personal. | v3.0 |
| **MF-RPT-06** | **Réplica de lectura PostgreSQL** | Separar el tráfico de reportes en un nodo read-replica de PostgreSQL para garantizar cero impacto en las operaciones en producción de alta carga. | v2.0 |
| **MF-RPT-07** | **Exportación a formato XLSX** | Reporte en Excel con hojas múltiples, tablas formateadas y gráficos embebidos directamente en el archivo. | v1.5+ |

---

*Documento generado el 2026-11-27. Fuente de verdad para la implementación del módulo de Reportes y Dashboard Ejecutivo del SCGV. Depende de los módulos de Visitantes (v1.0), Carnets (v1.0), Libro de Novedades (F-01) y Croquis de Estacionamiento (F-03) como fuentes de datos.*
