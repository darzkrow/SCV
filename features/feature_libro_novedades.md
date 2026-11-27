# 📒 Feature: Libro Digital de Novedades y Eventos del Personal de Seguridad

**Sistema:** Control y Gestión de Visitantes (SCGV)  
**Versión del Documento:** 1.0  
**Fecha:** 2026-11-27  
**Clasificación:** Confidencial / Técnico Operativo  
**Autor:** Equipo de Arquitectura SCGV  
**Estado:** Propuesta para revisión

---

## Tabla de Contenidos

1. [Contexto y Justificación](#1-contexto-y-justificación)
2. [Definición del Problema](#2-definición-del-problema)
3. [Alcance de la Feature](#3-alcance-de-la-feature)
4. [Marco Normativo y Legal Aplicable](#4-marco-normativo-y-legal-aplicable)
5. [Actores y Roles del Sistema](#5-actores-y-roles-del-sistema)
6. [Requerimientos Funcionales](#6-requerimientos-funcionales)
7. [Requerimientos No Funcionales](#7-requerimientos-no-funcionales)
8. [Modelo de Datos](#8-modelo-de-datos)
9. [Flujo de Trabajo Completo](#9-flujo-de-trabajo-completo)
10. [Arquitectura e Integración](#10-arquitectura-e-integración)
11. [Seguridad e Integridad de los Registros](#11-seguridad-e-integridad-de-los-registros)
12. [Trazabilidad y Auditoría](#12-trazabilidad-y-auditoría)
13. [API REST — Endpoints](#13-api-rest--endpoints)
14. [Interfaz de Usuario (UI/UX)](#14-interfaz-de-usuario-uiux)
15. [Generación de Documento Oficial Imprimible](#15-generación-de-documento-oficial-imprimible)
16. [Plan de Implementación (Sprints)](#16-plan-de-implementación-sprints)
17. [Criterios de Aceptación](#17-criterios-de-aceptación)
18. [Riesgos y Mitigaciones](#18-riesgos-y-mitigaciones)
19. [Dependencias Técnicas](#19-dependencias-técnicas)
20. [Mejoras Futuras (Roadmap)](#20-mejoras-futuras-roadmap)

---

## 1. Contexto y Justificación

El personal de seguridad de cualquier instalación crítica (plantas, sedes corporativas, instalaciones de Hidroven) está obligado por procedimiento operativo estándar y por normativas nacionales e internacionales a llevar un **Libro de Novedades y Eventos**. Este libro es el instrumento legal y operativo donde se asienta cronológicamente:

- Novedades del turno (relevo de guardia, incidencias menores, observaciones).
- Eventos e incidentes (incidentes de seguridad, accesos no autorizados, averías, visitas no programadas).
- Acciones tomadas por el personal de guardia.
- Comunicaciones con supervisores o cuerpos externos de seguridad.

Hoy este libro existe en formato físico (folios de papel numerados, encuadernados), lo que genera:

| Problema | Consecuencia |
|----------|-------------|
| Sin trazabilidad digital | Imposible auditar quién escribió qué y cuándo sin revisar físicamente el folio |
| Búsqueda manual | Localizar un evento histórico requiere revisar folios uno a uno |
| Riesgo de pérdida / alteración | El papel se puede perder, mojar, quemar o alterar sin dejar rastro |
| Sin integración con el SCGV | Los eventos del libro no se cruzan con visitas registradas en el sistema |
| Sin firma criptográfica | Imposible probar en sede judicial la inmutabilidad del registro |

Esta feature transforma el Libro de Novedades en un **registro digital inmutable, trazable, auditable y legalmente válido**, integrado al SCGV y alineado con el marco normativo aplicable.

---

## 2. Definición del Problema

> **¿Cómo garantizar que cada evento o novedad registrado por un guardia de seguridad sea auténtico, cronológicamente preciso, inalterable e integrado al ecosistema del SCGV?**

El sistema debe replicar la estructura lógica de un libro físico de folios pero dotarlo de:

1. **Autoría identificada:** Cada entrada está firmada por el guardia que la realizó (autenticado en el sistema).
2. **Sellado de tiempo:** Timestamp del servidor (NTP) que no puede ser modificado por el usuario.
3. **Folio digital secuencial:** Numeración correlativa por sede y turno, equivalente al folio físico.
4. **Inmutabilidad post-cierre:** Una vez cerrado el turno o confirmada la entrada, no es editable; sólo se puede agregar una fe de erratas.
5. **Integración contextual:** Vinculación opcional con visitas, vehículos, carnets o alertas ya registradas en el SCGV.
6. **Documento oficial imprimible:** Generación de PDF/markdown con código QR y hash de integridad para validación offline o presentación a autoridades.

---

## 3. Alcance de la Feature

### 3.1. Dentro del Alcance (In-Scope)

- Módulo `novedades` (app Django) integrado al backend del SCGV.
- Modelo de datos `EntradaNovedad` con campos normalizados, folio digital, turno, guardia y hash de integridad.
- API REST completa (CRUD parcial: Create + Read; sin Delete ni Update libre).
- Panel UI (React) para registrar y consultar novedades en tiempo real.
- Cierre de turno con firma del supervisor y sellado criptográfico.
- Generación de documento oficial en PDF imprimible con:
  - Código QR que codifica el hash de integridad.
  - Metadatos del turno (guardia, sede, fecha, turno).
  - Lista de novedades del día/turno seleccionado.
- Validación offline del QR contra la API.
- Integración con `AuditLog` existente del SCGV (toda acción queda en el log de auditoría).
- Aislamiento multi-sede: cada sede ve exclusivamente sus propias novedades (RLS + middleware Django).
- Control de acceso RBAC: sólo roles `seguridad`, `admin_sede` y `super_admin` pueden operar este módulo.
- Retención configurable y purga programada (Celery).

### 3.2. Fuera del Alcance (Out-of-Scope v1.0)

- Integración con cámaras IP de circuito cerrado (CCTV).
- Firma electrónica avanzada con certificado emitido por CA pública (planificada para v2.0).
- Reconocimiento de voz para dictar novedades.
- Aplicación móvil nativa offline.
- Integración con sistemas externos de policía o fuerzas de seguridad del Estado.

---

## 4. Marco Normativo y Legal Aplicable

> [!IMPORTANT]
> El diseño de esta feature debe cumplir con todas las normativas listadas. Cada decisión técnica está fundamentada en al menos una de ellas.

### 4.1. Normativas Nacionales (Venezuela)

| Norma | Relevancia |
|-------|-----------|
| **Constitución CRBV Art. 60** | Protección de datos personales; consentimiento para tratamiento de información de los guardias. |
| **Ley Orgánica de Telecomunicaciones (LOT)** | Aplica a sistemas de registro electrónico con transmisión de datos. |
| **Ley de Mensajes de Datos y Firmas Electrónicas (LMDFE)** | Reconoce los mensajes de datos como equivalentes al documento físico si tienen integridad verificable. Art. 16: valor probatorio equivalente al documento manuscrito. |
| **Decreto 3390 (Software Libre)** | Preferencia de tecnologías abiertas en organismos públicos; justifica el stack Django/PostgreSQL/Python. |
| **Normas COVENIN de Seguridad Física** | Estándares de protección física en instalaciones industriales; el Libro de Novedades es parte del protocolo COVENIN. |

### 4.2. Estándares Internacionales

| Estándar | Relevancia Técnica |
|----------|--------------------|
| **ISO/IEC 27001:2022** | SGSI — Control A.8.15 (Logging), A.8.17 (Clock synchronization), A.5.33 (Protection of records). El Libro de Novedades es un **registro de seguridad** que debe cumplir los controles de esta norma. |
| **ISO/IEC 27002:2022** | Guía de implementación: inmutabilidad de logs, gestión de roles de acceso, retención de registros de seguridad (mínimo 1 año, recomendado 3 años). |
| **ISO 22301:2019** | Business Continuity: el Libro de Novedades es evidencia para análisis post-incidente. Debe estar disponible incluso en contingencias. |
| **NIST SP 800-92** | Guide to Computer Security Log Management: define campos mínimos de un registro de evento (timestamp, actor, acción, resultado, severidad). |
| **NIST SP 800-53 (Rev. 5)** | Control AU-9 (Protection of Audit Information), AU-11 (Audit Record Retention), AU-12 (Audit Record Generation). |
| **IEC 62443-2-1** | Requisitos de seguridad para sistemas de control industrial (aplica a sedes tipo planta de Hidroven). |
| **RFC 3161** | Internet X.509 PKI Timestamping Protocol — referencia para sellado de tiempo confiable. |

### 4.3. Principios de Diseño Derivados de las Normativas

1. **Inmutabilidad post-creación:** Ningún registro puede ser modificado tras ser confirmado (ISO 27001 A.8.15, NIST AU-9).
2. **Sellado de tiempo confiable:** El timestamp es del servidor sincronizado via NTP, no del cliente (ISO 27001 A.8.17, NIST SP 800-92).
3. **Identificación del autor:** Cada entrada está ligada al `Usuario` autenticado en el sistema (NIST AU-12).
4. **Retención mínima de 3 años:** Configurable, por defecto 1095 días (ISO 27002:2022, LMDFE).
5. **Hash de integridad SHA-256 + HMAC:** Para detectar cualquier alteración a nivel de base de datos (NIST AU-9).
6. **Control de acceso basado en roles:** Solo roles autorizados pueden crear o ver novedades (ISO 27001 A.5.15).
7. **Trazabilidad de auditoría de auditoría:** Toda acción sobre el módulo queda en el `AuditLog` del SCGV.

---

## 5. Actores y Roles del Sistema

| Rol SCGV | Permisos sobre Novedades | Restricciones |
|----------|--------------------------|---------------|
| `seguridad` | Crear entradas, ver turno activo y turno anterior de su sede | No puede cerrar turno, no puede ver otras sedes, no puede borrar |
| `admin_sede` | Todo lo anterior + cerrar turno, ver histórico completo de su sede, exportar PDF | No puede alterar entradas ya confirmadas |
| `super_admin` | Acceso de lectura global cross-sede + configuración de retención | No puede crear novedades operativas |
| `auditor` | Lectura y exportación de registros de su sede asignada | Solo lectura, sin escritura de ningún tipo |
| `recepcion` | Sin acceso | El módulo de novedades no es función de recepción |
| `anfitrion` | Sin acceso | Dato confidencial del personal de seguridad |

---

## 6. Requerimientos Funcionales

### RF-NV-01 — Gestión del Turno

- El sistema debe gestionar turnos de guardia (mañana, tarde, noche u horario personalizado por sede).
- El inicio de turno crea un **Folio de Turno** digital con número secuencial único por sede (ej. `SEDE-01 / FOLIO-2026-00847`).
- El cierre de turno requiere confirmación del supervisor (`admin_sede`) y sella el folio criptográficamente.
- Si el turno no se cierra manualmente, Celery lo cierra automáticamente al vencer el horario configurado.

### RF-NV-02 — Registro de Entrada de Novedad

- El guardia autenticado debe poder crear una entrada de novedad indicando:
  - **Tipo de novedad** (selección de catálogo): Relevo, Incidente, Acceso no autorizado, Comunicación, Avería, Visita imprevista, Ronda de vigilancia, Otra.
  - **Severidad:** Informativo, Leve, Moderado, Crítico.
  - **Descripción libre** (texto entre 10 y 2000 caracteres).
  - **Ubicación dentro de la sede** (selector del catálogo de zonas/áreas de la sede).
  - **Acciones tomadas** (texto opcional, máx. 1000 caracteres).
  - **Vinculación opcional** con visita activa, vehículo registrado o alerta del sistema.
  - **Adjuntos:** hasta 3 imágenes (JPG/PNG, máx. 2 MB c/u, almacenadas cifradas).
- El timestamp de creación es **exclusivo del servidor** (campo `created_at` auto-generado, no editable por el cliente).
- El número de folio es **auto-asignado y secuencial** dentro del turno.

### RF-NV-03 — Inmutabilidad

- Una entrada confirmada **no puede ser editada ni eliminada** por ningún rol.
- Si hay un error en una entrada, el guardia o supervisor puede agregar una **Fe de Erratas** vinculada al registro original, que queda como entrada separada marcada con tipo `Fe de Erratas` y referencia al registro corregido.
- El campo `is_locked` se establece en `True` automáticamente al confirmar la entrada.

### RF-NV-04 — Firma y Cierre de Turno

- El supervisor (`admin_sede`) cierra el turno firmando digitalmente el folio completo.
- La firma consiste en:
  - Autenticación del supervisor (token JWT válido).
  - Cálculo de un **hash SHA-256 acumulado** de todas las entradas del turno en orden de folio.
  - Almacenamiento del hash resultante en el campo `seal_hash` del `FolioTurno`.
  - Registro en `AuditLog` de la acción de cierre con identidad del supervisor.

### RF-NV-05 — Consulta y Búsqueda

- El sistema debe permitir consultar novedades con filtros combinables:
  - Por rango de fechas.
  - Por turno.
  - Por tipo de novedad.
  - Por severidad.
  - Por guardia que realizó el registro.
  - Por texto libre (búsqueda en descripción, full-text search en PostgreSQL).
  - Por vinculación con visita o vehículo.
- Los resultados deben paginarse (máx. 50 por página).

### RF-NV-06 — Generación de Documento Oficial

- El sistema debe generar bajo demanda un **Documento Oficial** del Libro de Novedades para un turno o rango de fechas seleccionado.
- El documento debe incluir:
  - Encabezado institucional (nombre de la organización, sede, fecha/hora de generación).
  - Tabla de novedades con: N° de folio, fecha/hora, tipo, severidad, guardia, ubicación, descripción, acciones.
  - Sección de cierre de turno con firma del supervisor y hash de integridad.
  - **Código QR** que codifica: `{folio_id, sede_id, fecha, seal_hash}` para validación offline.
  - Pie de página con la leyenda legal: "Documento generado electrónicamente con valor equivalente al manuscrito según Ley de Mensajes de Datos y Firmas Electrónicas (LMDFE)".
- Formato: PDF exportable e imprimible, con opción de descarga.

### RF-NV-07 — Validación del Código QR

- El sistema debe exponer un endpoint público (sin autenticación) para validar la integridad de un documento por su QR.
- La validación compara el `seal_hash` del QR contra el almacenado en base de datos y retorna:
  - `VÁLIDO`: El documento es auténtico e inalterado.
  - `INVÁLIDO`: El hash no coincide; el documento puede haber sido alterado.
  - `NO ENCONTRADO`: El folio no existe en el sistema.

### RF-NV-08 — Panel de Monitor en Tiempo Real

- El rol `seguridad` y `admin_sede` deben tener acceso a un panel que muestre:
  - Novedades del turno activo en tiempo real (actualización automática cada 30 segundos o mediante WebSocket).
  - Resumen estadístico: total de entradas, distribución por tipo y severidad.
  - Indicador visual de folios sin cerrar de turnos anteriores.

### RF-NV-09 — Alertas Automáticas para Eventos Críticos

- Cuando se registre una novedad con `severidad = Crítico`, el sistema debe:
  - Notificar automáticamente al `admin_sede` mediante el canal de alertas configurado (WhatsApp via Rust worker o email).
  - Registrar la notificación enviada en el `AuditLog`.

### RF-NV-10 — Retención y Purga

- El sistema debe respetar una política de retención configurable por sede (`NOVEDADES_RETENTION_DAYS`, por defecto 1095 días = 3 años).
- Un job de Celery ejecuta la purga periódica de registros que superaron el período de retención.
- La purga se registra en `AuditLog` con detalle de cuántos registros fueron eliminados.
- **Restricción normativa:** Los registros de incidentes con `severidad = Crítico` nunca son purgados automáticamente; requieren confirmación manual del `super_admin`.

---

## 7. Requerimientos No Funcionales

| ID | Categoría | Requisito |
|----|-----------|-----------|
| **RNF-01** | Rendimiento | La creación de una novedad debe responder en < 500 ms (p95). La generación de PDF en < 3 segundos. |
| **RNF-02** | Disponibilidad | El módulo debe funcionar aunque los microservicios de alertas (Rust) estén caídos; las alertas se encolan en Redis. |
| **RNF-03** | Seguridad | Todos los endpoints requieren JWT válido excepto el de validación QR. Los adjuntos se almacenan cifrados AES-256-GCM. |
| **RNF-04** | Aislamiento multi-sede | Las consultas aplican Row-Level Security de PostgreSQL y el middleware `SedeMiddleware` de Django. Es imposible cruzar datos de sedes. |
| **RNF-05** | Auditabilidad | El 100% de las acciones (create, read, export, close_shift) quedan en `AuditLog`. |
| **RNF-06** | Integridad | Cada entrada tiene un `entry_hash` SHA-256 calculado sobre sus campos. El folio tiene un `seal_hash` acumulado. |
| **RNF-07** | Usabilidad | El guardia debe poder registrar una novedad en < 2 minutos desde el panel. Formulario en español, sin tecnicismos. |
| **RNF-08** | Compatibilidad | La UI funciona en Chrome/Edge moderno y en tablets de recepción/garita (resolución mínima 768px). |
| **RNF-09** | Retención legal | Mínimo 3 años de retención, configurable. Registros críticos con retención indefinida hasta aprobación manual. |
| **RNF-10** | Sincronización horaria | El timestamp de cada registro se toma del servidor sincronizado con NTP; el cliente no puede influir en la hora registrada. |

---

## 8. Modelo de Datos

### 8.1. Entidades Principales

```python
# backend/apps/novedades/models.py

class TurnoGuardia(models.Model):
    """Folio de turno — equivalente al folio físico del libro."""
    TURNOS = [
        ('manana', 'Mañana (06:00–14:00)'),
        ('tarde', 'Tarde (14:00–22:00)'),
        ('noche', 'Noche (22:00–06:00)'),
        ('personalizado', 'Personalizado'),
    ]
    
    id            = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sede          = models.ForeignKey('tenants.Sede', on_delete=models.PROTECT)
    numero_folio  = models.CharField(max_length=30)   # ej. SEDE01-2026-00847
    turno         = models.CharField(max_length=20, choices=TURNOS)
    fecha         = models.DateField()
    hora_inicio   = models.DateTimeField(auto_now_add=True)
    hora_fin      = models.DateTimeField(null=True, blank=True)
    
    guardia_relevo = models.ForeignKey(
        'core.Usuario', on_delete=models.PROTECT,
        related_name='turnos_guardia'
    )
    supervisor_cierre = models.ForeignKey(
        'core.Usuario', on_delete=models.PROTECT,
        null=True, blank=True,
        related_name='turnos_supervisados'
    )
    
    is_closed     = models.BooleanField(default=False)
    seal_hash     = models.CharField(max_length=64, blank=True)  # SHA-256 acumulado
    observaciones = models.TextField(blank=True)
    
    class Meta:
        unique_together = [('sede', 'numero_folio')]
        indexes = [
            models.Index(fields=['sede', 'fecha']),
            models.Index(fields=['sede', 'is_closed']),
        ]


class EntradaNovedad(models.Model):
    """Entrada individual en el libro de novedades — equivalente a una línea del folio."""
    TIPOS = [
        ('relevo',          'Relevo de Guardia'),
        ('incidente',       'Incidente de Seguridad'),
        ('acceso_no_auth',  'Acceso No Autorizado'),
        ('comunicacion',    'Comunicación / Reporte'),
        ('averia',          'Avería o Falla Técnica'),
        ('visita_imprevista','Visita Imprevista'),
        ('ronda',           'Ronda de Vigilancia'),
        ('fe_erratas',      'Fe de Erratas'),
        ('otra',            'Otra Novedad'),
    ]
    SEVERIDADES = [
        ('info',     'Informativo'),
        ('leve',     'Leve'),
        ('moderado', 'Moderado'),
        ('critico',  'Crítico'),
    ]
    
    id              = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    turno           = models.ForeignKey(TurnoGuardia, on_delete=models.PROTECT,
                                        related_name='entradas')
    numero_entrada  = models.PositiveIntegerField()   # secuencial dentro del turno
    tipo            = models.CharField(max_length=20, choices=TIPOS)
    severidad       = models.CharField(max_length=10, choices=SEVERIDADES, default='info')
    
    # Autoría y tiempo — INMUTABLES tras creación
    guardia         = models.ForeignKey('core.Usuario', on_delete=models.PROTECT,
                                        related_name='novedades_registradas')
    created_at      = models.DateTimeField(auto_now_add=True)   # Timestamp del servidor, NO editable
    
    # Contenido
    descripcion     = models.TextField()                         # 10–2000 chars
    acciones_tomadas= models.TextField(blank=True)
    ubicacion       = models.ForeignKey('tenants.AreaSede', on_delete=models.PROTECT,
                                        null=True, blank=True)
    
    # Vinculación contextual opcional
    visita_ref      = models.ForeignKey('visitors.Visita', on_delete=models.SET_NULL,
                                        null=True, blank=True)
    vehiculo_ref    = models.ForeignKey('visitors.Vehiculo', on_delete=models.SET_NULL,
                                        null=True, blank=True)
    alerta_ref      = models.ForeignKey('alerts.Alerta', on_delete=models.SET_NULL,
                                        null=True, blank=True)
    
    # Fe de Erratas
    corrige_a       = models.ForeignKey('self', on_delete=models.PROTECT,
                                        null=True, blank=True,
                                        related_name='fe_erratas')
    
    # Integridad
    is_locked       = models.BooleanField(default=False)
    entry_hash      = models.CharField(max_length=64)   # SHA-256 de los campos de contenido
    
    class Meta:
        unique_together = [('turno', 'numero_entrada')]
        indexes = [
            models.Index(fields=['turno', 'numero_entrada']),
            models.Index(fields=['severidad', 'created_at']),
        ]
        ordering = ['turno', 'numero_entrada']
    
    def compute_hash(self) -> str:
        """Calcula SHA-256 sobre campos de contenido para detectar alteraciones."""
        payload = (
            f"{self.turno_id}|{self.numero_entrada}|{self.tipo}|"
            f"{self.severidad}|{str(self.guardia_id)}|"
            f"{self.created_at.isoformat()}|{self.descripcion}"
        )
        return hashlib.sha256(payload.encode()).hexdigest()


class AdjuntoNovedad(models.Model):
    """Imágenes adjuntas a una entrada de novedad (cifradas)."""
    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    entrada     = models.ForeignKey(EntradaNovedad, on_delete=models.PROTECT,
                                    related_name='adjuntos')
    archivo     = models.FileField(upload_to='novedades/adjuntos/')  # AES-256 via django-storages
    mime_type   = models.CharField(max_length=50)
    tamano_bytes= models.PositiveIntegerField()
    created_at  = models.DateTimeField(auto_now_add=True)
    checksum    = models.CharField(max_length=64)   # SHA-256 del archivo original
```

### 8.2. Diagrama Entidad-Relación

```mermaid
erDiagram
    Sede ||--o{ TurnoGuardia : "tiene turnos"
    TurnoGuardia ||--|{ EntradaNovedad : "contiene"
    EntradaNovedad ||--o{ AdjuntoNovedad : "puede tener adjuntos"
    EntradaNovedad }o--o| EntradaNovedad : "corrige_a (Fe de Erratas)"
    EntradaNovedad }o--o| Visita : "visita_ref (opcional)"
    EntradaNovedad }o--o| Vehiculo : "vehiculo_ref (opcional)"
    EntradaNovedad }o--o| Alerta : "alerta_ref (opcional)"
    TurnoGuardia }o--|| Usuario : "guardia_relevo"
    TurnoGuardia }o--o| Usuario : "supervisor_cierre"
    EntradaNovedad }o--|| Usuario : "guardia autor"
    EntradaNovedad }o--o| AreaSede : "ubicacion"
```

---

## 9. Flujo de Trabajo Completo

```mermaid
flowchart TD
    A["👷 Guardia inicia sesión\nen el SCGV"] --> B{"¿Existe turno\nabierto para su sede?"}
    B -- No --> C["Sistema crea TurnoGuardia\nauto-asigna número de folio"]
    B -- Sí --> D["Guardia accede al\npanel de novedades activo"]
    C --> D
    D --> E["Guardia crea EntradaNovedad\n(tipo, severidad, descripción,\nubicación, acciones, adjuntos)"]
    E --> F["Backend valida los datos\ny calcula entry_hash SHA-256"]
    F --> G["Entrada se guarda en BD\nis_locked=True, timestamp del servidor"]
    G --> H{"¿Severidad = Crítico?"}
    H -- Sí --> I["Rust Worker notifica\nal admin_sede vía WhatsApp/email\nAuditLog registra notificación"]
    H -- No --> J["Panel se actualiza\nen tiempo real"]
    I --> J
    J --> K{"¿Cierre de turno?"}
    K -- No, sigue el turno --> E
    K -- Sí --> L["Supervisor admin_sede\nrevisa todas las entradas"]
    L --> M["Supervisor confirma cierre:\nse calcula seal_hash acumulado\nFolioTurno.is_closed=True"]
    M --> N["AuditLog registra el cierre\ncon identidad del supervisor"]
    N --> O["Documento PDF disponible\ncon QR de integridad"]
    O --> P{"¿Necesita impresión\no archivo digital?"}
    P -- Imprime --> Q["Guardia/Supervisor\nimprime el PDF"]
    P -- Digital --> R["PDF almacenado en\nStorage cifrado AES-256"]
```

---

## 10. Arquitectura e Integración

### 10.1. Posición del Módulo en el Stack

```mermaid
flowchart LR
    FE["React Frontend\n(Panel Novedades)"] -- "HTTPS /api/novedades/" --> NGINX["Nginx\nProxy + TLS"]
    NGINX --> DJN["Django DRF\napp: novedades"]
    DJN -- "INSERT/SELECT con RLS" --> PG[("PostgreSQL 16\nTablas: TurnoGuardia\nEntradaNovedad\nAdjuntoNovedad")]
    DJN -- "Enqueue critical alert" --> REDIS[("Redis 7\nCola ZSET")]
    REDIS --> RUST["Rust Worker\nNotificaciones WhatsApp"]
    DJN -- "AuditLog write" --> AUDIT[("AuditLog\n(app: audit)")]
    DJN -- "PDF/QR generation" --> CELERY["Celery Worker\nGeneración de PDF\nPurga de retención"]
    CELERY --> STORAGE["Storage\nAES-256-GCM\nAdjuntos + PDFs"]
    FE -- "Scan QR" --> VALAPI["/api/novedades/validate/\n(endpoint público)"]
    VALAPI --> DJN
```

### 10.2. Integración con Módulos Existentes

| Módulo SCGV | Integración |
|-------------|------------|
| **audit** | Toda acción sobre novedades se escribe en `AuditLog` usando el decorador `@audit_action` del módulo `core.audit`. |
| **alerts** | Si existe una alerta activa relacionada al momento de crear la novedad, el guardia puede vincularla (`alerta_ref`). La creación de un evento Crítico puede generar una nueva alerta. |
| **visitors** | El guardia puede vincular una visita activa o un vehículo registrado a la novedad, creando trazabilidad bidireccional. |
| **badges** | Si el incidente involucra un carnet, se puede referenciar el badge en el campo de descripción o en la vinculación de la visita. |
| **tenants** | El aislamiento multi-sede se hereda del middleware `SedeMiddleware`. El campo `sede` de `TurnoGuardia` es mandatorio y se inyecta desde el contexto de la request. |

---

## 11. Seguridad e Integridad de los Registros

### 11.1. Hash de Integridad por Entrada

Cada `EntradaNovedad` tiene un `entry_hash` SHA-256 calculado sobre:

```
entry_hash = SHA256(
  turno_id | numero_entrada | tipo | severidad |
  guardia_id | created_at (ISO 8601) | descripcion
)
```

Esto permite detectar alteraciones directas a la base de datos (ej. un DBA que edite un campo).

### 11.2. Sello Acumulado del Turno (Merkle-like)

Al cerrar el turno, el sistema calcula un `seal_hash` acumulado tipo cadena:

```
seal_hash_0 = entry_hash[0]
seal_hash_i = SHA256(seal_hash_{i-1} + entry_hash[i])
seal_hash_final → TurnoGuardia.seal_hash
```

Este mecanismo garantiza que si cualquier entrada intermedia es alterada, el `seal_hash` final cambia y la validación del QR falla.

### 11.3. Código QR de Validación

El QR codifica el siguiente payload JSON:

```json
{
  "v": 1,
  "folio": "SEDE01-2026-00847",
  "sede_id": "uuid-sede",
  "fecha": "2026-11-27",
  "seal": "a3f9...c12e",
  "ts": "2026-11-27T22:05:00-04:00"
}
```

La validación offline puede hacerse escaneando el QR y comparando el `seal` con el almacenado en la API de validación pública.

### 11.4. HMAC para PDFs

Los PDFs generados incluyen un HMAC-SHA256 del contenido serializado, firmado con la clave `NOVEDADES_HMAC_KEY` (variable de entorno, rotación cada 6 meses). Esto permite validar que el PDF no fue modificado después de generado.

### 11.5. Adjuntos Cifrados

Los adjuntos (imágenes) se almacenan en el backend cifrados con AES-256-GCM, coherente con el enfoque ya aplicado a las fotografías de visitantes en el SCGV. La clave deriva del `MEDIA_ENCRYPTION_KEY` del entorno.

### 11.6. Control de Acceso (RBAC)

```python
# Vista protegida — solo roles autorizados
class EntradaNovedadViewSet(SedeScopedViewSet):
    permission_classes = [IsAuthenticated, HasRoleIn(['seguridad', 'admin_sede', 'super_admin', 'auditor'])]
    
    def get_queryset(self):
        # RLS de PostgreSQL + filtro de sede via middleware
        return EntradaNovedad.objects.filter(turno__sede=self.request.sede)
    
    def create(self, request, *args, **kwargs):
        # Solo seguridad y admin_sede pueden crear
        if request.user.role not in ('seguridad', 'admin_sede'):
            raise PermissionDenied()
        ...
```

---

## 12. Trazabilidad y Auditoría

### 12.1. Eventos Registrados en AuditLog

| Acción | Actor | Campos registrados |
|--------|-------|-------------------|
| `novedad.turno.abierto` | guardia / sistema | sede, numero_folio, turno, timestamp |
| `novedad.entrada.creada` | guardia | turno_id, entrada_id, tipo, severidad, entry_hash |
| `novedad.entrada.read` | cualquier rol autorizado | entrada_id, rol, timestamp |
| `novedad.adjunto.subido` | guardia | entrada_id, adjunto_id, checksum |
| `novedad.turno.cerrado` | supervisor | turno_id, seal_hash, supervisor_id |
| `novedad.pdf.generado` | admin_sede / auditor | turno_id, timestamp de generación |
| `novedad.qr.validado` | anónimo (endpoint público) | folio, resultado (VÁLIDO/INVÁLIDO), ip_origen |
| `novedad.purga.ejecutada` | Celery (sistema) | registros_eliminados, rango_fechas |

### 12.2. Flujo de Trazabilidad Completa

Dado un incidente, el sistema permite responder:

- **¿Qué pasó?** → `descripcion` + `tipo` de la `EntradaNovedad`.
- **¿Cuándo pasó?** → `created_at` (timestamp servidor NTP).
- **¿Quién lo registró?** → `guardia` (Usuario autenticado).
- **¿En qué turno?** → `TurnoGuardia.numero_folio` + `turno`.
- **¿Dónde?** → `ubicacion` (área de la sede).
- **¿Qué se hizo?** → `acciones_tomadas`.
- **¿Con qué visita o alerta se relaciona?** → `visita_ref`, `alerta_ref`.
- **¿Se alteró el registro?** → Validar `entry_hash` y `seal_hash`.
- **¿Fue auditado el sistema?** → `AuditLog` con todas las lecturas y exportaciones.

---

## 13. API REST — Endpoints

| Método | Endpoint | Rol mínimo | Descripción |
|--------|----------|-----------|-------------|
| `POST` | `/api/novedades/turnos/` | `seguridad` | Iniciar un nuevo turno |
| `GET` | `/api/novedades/turnos/` | `seguridad` | Listar turnos de la sede activa |
| `GET` | `/api/novedades/turnos/{id}/` | `seguridad` | Detalle de un turno |
| `PATCH` | `/api/novedades/turnos/{id}/cerrar/` | `admin_sede` | Cerrar turno (calcula seal_hash) |
| `POST` | `/api/novedades/entradas/` | `seguridad` | Crear nueva entrada de novedad |
| `GET` | `/api/novedades/entradas/` | `seguridad` | Listar entradas (con filtros) |
| `GET` | `/api/novedades/entradas/{id}/` | `seguridad` | Detalle de una entrada |
| `POST` | `/api/novedades/entradas/{id}/adjuntos/` | `seguridad` | Subir adjunto a una entrada |
| `GET` | `/api/novedades/turnos/{id}/pdf/` | `admin_sede` | Generar y descargar PDF del turno |
| `GET` | `/api/novedades/validate/{folio}/` | Público (sin auth) | Validar integridad via hash del folio |
| `GET` | `/api/novedades/estadisticas/` | `admin_sede` | Resumen estadístico por sede y rango de fechas |

> [!NOTE]
> No existe endpoint `DELETE` para ninguna entidad de este módulo. La eliminación de registros es exclusiva del job de purga de retención, ejecutado por Celery y registrado en AuditLog.

---

## 14. Interfaz de Usuario (UI/UX)

### 14.1. Panel Principal de Novedades (Rol: `seguridad`)

```
┌─────────────────────────────────────────────────────────────┐
│  📒 LIBRO DE NOVEDADES   Sede: HV-Central   Turno: Noche    │
│  Folio: HVC-2026-00847   Inicio: 22:00  Guardia: J. Pérez   │
├─────────────────────────────────────────────────────────────┤
│  [+ NUEVA NOVEDAD]                   [🔍 Buscar]            │
├──────┬──────────┬──────────┬──────────┬──────────────────── │
│ N°   │ Hora     │ Tipo     │ Severidad│ Descripción          │
├──────┼──────────┼──────────┼──────────┼──────────────────── │
│ 001  │ 22:05    │ Relevo   │ Info     │ Relevo recibido...   │
│ 002  │ 22:47    │ Ronda    │ Info     │ Ronda perimetral...  │
│ 003  │ 23:30    │ Incidente│ Moderado │ Persona sospechosa...│
└──────┴──────────┴──────────┴──────────┴──────────────────── │
│  Total: 3 novedades    [Incidentes: 1]   [Críticos: 0]      │
└─────────────────────────────────────────────────────────────┘
```

### 14.2. Formulario de Nueva Novedad

- Selector de tipo (dropdown con iconos).
- Selector de severidad (badges de color: verde / amarillo / naranja / rojo).
- Área de texto para descripción (contador de caracteres).
- Área de texto para acciones tomadas (opcional).
- Selector de área/zona de la sede (dropdown).
- Vinculación opcional con visita activa (búsqueda por DNI o código).
- Carga de adjuntos (máx. 3 imágenes, drag & drop).
- Botón **CONFIRMAR** (sin posibilidad de edición posterior).

### 14.3. Vista del Supervisor para Cierre de Turno

- Lista de todas las entradas del turno con resumen.
- Botón **CERRAR TURNO Y FIRMAR** (requiere confirmación modal).
- Vista previa del PDF antes de confirmar.
- Descarga y/o impresión del PDF oficial.

---

## 15. Generación de Documento Oficial Imprimible

El documento PDF generado tiene la siguiente estructura:

```
╔══════════════════════════════════════════════════════╗
║          LIBRO DE NOVEDADES DEL PERSONAL            ║
║                  DE SEGURIDAD                       ║
║  Organización: Hidroven                             ║
║  Sede: HV-Central   Turno: Noche   Fecha: 2026-11-27║
╠══════════════════════════════════════════════════════╣
║  N°  │ Hora  │ Tipo      │ Sev. │ Guardia │ Descrip. ║
╠══════════════════════════════════════════════════════╣
║  001 │ 22:05 │ Relevo    │ Info │ J.Pérez │ ...      ║
║  002 │ 22:47 │ Ronda     │ Info │ J.Pérez │ ...      ║
╠══════════════════════════════════════════════════════╣
║  Cierre de turno:                                   ║
║  Supervisor: M. García   Firmado el: 2026-11-28     ║
║  Hash de integridad: a3f9...c12e                    ║
║  [   CÓDIGO QR DE VALIDACIÓN   ]                    ║
╠══════════════════════════════════════════════════════╣
║  Documento válido según LMDFE Art. 16.              ║
║  Verificar en: https://scgv.hidroven.gob.ve/validate║
╚══════════════════════════════════════════════════════╝
```

**Tecnología:** `weasyprint` (Python) para generación de PDF desde plantillas HTML/CSS o `reportlab` si se requiere más control. El QR se genera con la librería `qrcode[pil]`.

---

## 16. Plan de Implementación (Sprints)

| Sprint | Duración | Entregables | Prioridad |
|--------|----------|-------------|-----------|
| **S-1: Modelo y API Base** | 2 semanas | Modelos `TurnoGuardia`, `EntradaNovedad`, `AdjuntoNovedad`. Migraciones. API básica (create, read). Tests unitarios. | 🔴 Alta |
| **S-2: Lógica de Integridad** | 1 semana | `entry_hash`, `seal_hash` acumulado, endpoint de cierre de turno, validación de inmutabilidad. | 🔴 Alta |
| **S-3: UI React** | 2 semanas | Panel de novedades activas, formulario de nueva novedad, vista del supervisor, panel de búsqueda. | 🔴 Alta |
| **S-4: PDF + QR** | 1 semana | Generación de PDF con `weasyprint`, código QR de validación, endpoint público `/validate/`. | 🟠 Media |
| **S-5: Alertas Críticas** | 1 semana | Integración con Rust Worker para notificación de eventos Críticos. Cola Redis. | 🟠 Media |
| **S-6: Retención y Purga** | 1 semana | Job Celery de purga por retención. Configuración `NOVEDADES_RETENTION_DAYS`. Registro en AuditLog. | 🟠 Media |
| **S-7: Hardening y Pruebas** | 1 semana | Pen-testing del módulo, tests de integración, revisión Bandit, documentación de usuario. | 🟡 Baja |
| **S-8: Piloto y Ajustes** | 1 semana | Despliegue en staging con datos reales del personal de seguridad. Capacitación. Ajustes finales. | 🟡 Baja |

**Duración total estimada:** 10 semanas.  
**MVP funcional (S-1 a S-3):** 5 semanas.

---

## 17. Criterios de Aceptación

### CA-01 — Registro de Novedad
> ✅ **Dado** que un guardia autenticado con rol `seguridad` accede al panel de novedades,  
> **cuando** completa el formulario con tipo, severidad, descripción y confirma,  
> **entonces** el sistema crea la `EntradaNovedad` con timestamp del servidor, `entry_hash` calculado, `is_locked=True` y retorna HTTP 201.

### CA-02 — Inmutabilidad
> ✅ **Dado** que existe una `EntradaNovedad` con `is_locked=True`,  
> **cuando** cualquier usuario intenta modificarla via API,  
> **entonces** el sistema retorna HTTP 403 y registra el intento en `AuditLog`.

### CA-03 — Cierre de Turno
> ✅ **Dado** que un supervisor cierra un turno,  
> **cuando** la operación se confirma,  
> **entonces** `TurnoGuardia.seal_hash` contiene el hash acumulado correcto, `is_closed=True` y el `AuditLog` registra la acción con la identidad del supervisor.

### CA-04 — Validación de QR
> ✅ **Dado** que existe un folio cerrado con `seal_hash`,  
> **cuando** se llama a `/api/novedades/validate/{folio}/` con el hash del QR,  
> **entonces** el sistema responde `{"status": "VÁLIDO"}` si coincide o `{"status": "INVÁLIDO"}` si difiere.

### CA-05 — Alerta Crítica
> ✅ **Dado** que se crea una novedad con `severidad = Crítico`,  
> **cuando** la entrada se guarda en BD,  
> **entonces** en < 60 segundos el `admin_sede` recibe una notificación (WhatsApp o email) y el envío queda en `AuditLog`.

### CA-06 — Aislamiento Multi-Sede
> ✅ **Dado** que un guardia de la Sede A consulta las novedades,  
> **cuando** realiza cualquier request al módulo,  
> **entonces** nunca recibe registros de la Sede B, aunque tenga el JWT correcto.

### CA-07 — Generación de PDF
> ✅ **Dado** que el turno está cerrado,  
> **cuando** el supervisor descarga el PDF,  
> **entonces** el PDF contiene el QR de validación, el hash de integridad, todas las entradas del turno y la leyenda legal LMDFE.

---

## 18. Riesgos y Mitigaciones

| Riesgo | Probabilidad | Impacto | Mitigación |
|--------|-------------|---------|-----------|
| **Guardia no adopta la herramienta digital** | Media | Alto | Formulario en español, flujo < 2 minutos, capacitación práctica, mantener la opción de impresión para los que prefieren papel como transición. |
| **Pérdida de conectividad en garita** | Alta (sedes remotas) | Medio | Implementar Service Worker (PWA) para modo offline parcial en S-7+; los datos se sincronizan cuando recupera conexión. |
| **Alteración de registros a nivel de BD** | Baja | Muy Alto | `entry_hash` y `seal_hash` detectan cualquier alteración. Alertas de monitoreo de integridad en Celery Beat. |
| **Clave HMAC/NOVEDADES_HMAC_KEY comprometida** | Baja | Alto | Almacenada solo en `.env` y `git-crypt`; rotación programada cada 6 meses; los hashes históricos se re-calculan con clave nueva en mantenimiento planificado. |
| **PDF con QR ilegible** | Baja | Medio | Generar QR con nivel de corrección de errores `Q` (25%); probar con 5 lectores distintos en QA. |
| **Acumulación masiva de adjuntos** | Media | Medio | Límite de 3 adjuntos por entrada y 2 MB c/u; purga de adjuntos en job de retención; monitoreo de uso de storage. |
| **Uso del módulo para registros falsos o injustificados** | Baja | Alto | Toda acción en AuditLog; revisión periódica del supervisor; alerta si se crean > N entradas por hora en el mismo turno. |

---

## 19. Dependencias Técnicas

### 19.1. Backend Python (agregar a `requirements.txt`)

```
qrcode[pil]==8.x          # Generación de QR
weasyprint==62.x          # PDF desde HTML/CSS
Pillow>=10.0              # Procesamiento de imágenes (ya puede existir)
django-filter>=23.x       # Filtros avanzados en DRF
```

### 19.2. Variables de Entorno (agregar a `.env` y `.env.example`)

```env
# Libro de Novedades
NOVEDADES_HMAC_KEY=base64:xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
NOVEDADES_RETENTION_DAYS=1095
NOVEDADES_ADJUNTOS_MAX_SIZE_MB=2
NOVEDADES_QR_VALIDATE_BASE_URL=https://scgv.hidroven.gob.ve/api/novedades/validate/
```

### 19.3. Nueva App Django

```
backend/apps/novedades/
├── __init__.py
├── admin.py
├── apps.py
├── filters.py
├── migrations/
│   └── 0001_initial.py
├── models.py
├── permissions.py
├── serializers.py
├── services/
│   ├── hash_service.py     # Lógica SHA-256 / HMAC
│   ├── pdf_service.py      # Generación PDF + QR
│   └── turno_service.py    # Apertura/cierre de turno
├── tasks.py                # Celery tasks (purga, alertas)
├── tests/
│   ├── test_models.py
│   ├── test_api.py
│   ├── test_hash_service.py
│   └── test_pdf_service.py
├── urls.py
└── views.py
```

---

## 20. Mejoras Futuras (Roadmap)

| ID | Mejora | Justificación | Versión Sugerida |
|----|--------|--------------|-----------------|
| **MF-01** | **Firma electrónica avanzada con certificado CA pública** | Elevar el valor probatorio del documento a nivel de firma digital avanzada (LMDFE Art. 21). Integración con SUSCERTE u otra CA reconocida. | v2.0 |
| **MF-02** | **Sellado de tiempo RFC 3161 (TSA externa)** | Timestamp emitido por una Autoridad de Sellado de Tiempo externa, irrefutable en sede judicial. | v2.0 |
| **MF-03** | **Modo offline / PWA para garitas sin conexión** | Personal de seguridad en sedes remotas puede registrar sin conexión; sincronización al recuperar red. | v1.5 |
| **MF-04** | **Integración con CCTV / cámaras IP** | Al registrar un incidente, el sistema captura automáticamente el frame de la cámara más cercana a la zona del evento. | v2.0 |
| **MF-05** | **Dashboard analítico de tendencias** | Gráficos de incidentes por zona, turno, tipo y severidad a lo largo del tiempo. Detección de patrones anómalos. | v1.5 |
| **MF-06** | **Exportación a formato COBIT / ISO 27001 Annex A** | Generación automática de reportes en formato compatible con auditorías de certificación ISO 27001. | v2.0 |
| **MF-07** | **Notificaciones en tiempo real via WebSocket** | Reemplazar el polling de 30 segundos del panel por WebSocket para actualización instantánea. | v1.5 |
| **MF-08** | **Vinculación bidireccional con el AuditLog** | Desde cualquier entrada del AuditLog, poder navegar al Libro de Novedades relacionado y viceversa. | v1.5 |
| **MF-09** | **API de reportes para supervisores regionales** | Reporte consolidado cross-sede para `super_admin`, con métricas por región/sede para Hidroven central. | v1.5 |
| **MF-10** | **Reconocimiento de voz para dictar novedades** | El guardia puede dictar la descripción por micrófono, útil en situaciones de emergencia o baja iluminación. | v3.0 |

---

## Referencias Normativas

- ISO/IEC 27001:2022 — Information Security Management Systems
- ISO/IEC 27002:2022 — Information Security Controls
- ISO 22301:2019 — Business Continuity Management
- NIST SP 800-92 — Guide to Computer Security Log Management
- NIST SP 800-53 Rev. 5 — Security and Privacy Controls
- IEC 62443-2-1 — Industrial Automation and Control Systems Security
- RFC 3161 — Internet X.509 PKI Time-Stamp Protocol (TSP)
- Ley de Mensajes de Datos y Firmas Electrónicas (LMDFE) — Venezuela
- Constitución CRBV Art. 60 — Protección de datos personales
- Normas COVENIN de Seguridad Física en Instalaciones Industriales

---

*Documento generado el 2026-11-27. Este archivo es la fuente de verdad para el diseño e implementación del Libro Digital de Novedades del SCGV.*
