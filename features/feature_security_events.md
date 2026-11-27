# 📦 Feature: Gestión de Eventos de Seguridad y Libro de Novedades

## 1. Resumen de los artefacts existentes
| Archivo | Tema principal | Puntos clave |
|---------|----------------|--------------|
| **07‑audit‑log‑plan.md** | Registro técnico (audit log) del backend. | - Tabla `AuditLog` en PostgreSQL.<br>- Persistencia inmutable con hash de integridad.<br>- Retención configurable, exportación y alertas en tiempo real.<br>- Integrado con Celery y CI/CD. |
| **08‑libro‑novedades.md** | Plantilla manual para que el personal de seguridad registre incidentes. | - Formato markdown con campos (fecha, turno, guardia, etc.).<br>- Flujo: registro → validación supervisor → escaneo → commit en rama `security‑log`.<br>- Seguridad: acceso limitado, posible cifrado `git‑crypt`, retención 2 años. |
| **09‑requerimiento‑libro‑novedades.md** | Descripción formal del requerimiento del libro de novedades. | - Justificación de trazabilidad y cumplimiento normativo.<br>- Criterios de aceptación y dependencias con otros artefacts. |
| **10‑event‑registration‑qrcode.md** | Propuesta de digitalización: guardar eventos en BD, generar markdown con QR y HMAC. | - Modelo `SecurityEvent` con hash HMAC.
- API para crear eventos y obtener markdown.
- QR incluye `{id, hash, timestamp}` para validación offline.
- Integración con `git‑crypt` y pipelines CI. |

## 2. Análisis de la arquitectura actual
1. **Persistencia** – Existe una solución de audit‑log (07) para eventos de sistema y una solución manual (08) para guardias.
2. **Duplicación** – Los guardias siguen trabajando con una hoja física → markdown → commit.  La propuesta (10) elimina la duplicación almacenando el evento directamente en la BD y generando la plantilla automáticamente.
3. **Seguridad** – Se contemplan varios niveles: HMAC, QR, `git‑crypt` y control de acceso Django.  Todo encaja con los requisitos de ISO/IEC 27001.
4. **Automatización** – Con Celery y CI podemos:
   - Crear eventos desde UI o CLI.
   - Generar y validar QR.
   - Expirar registros automáticamente.
   - Asegurar que los archivos markdown versionados son siempre consistentes con la BD.

## 3. Funcionalidades a desarrollar (Roadmap)
| # | Funcionalidad | Descripción breve | Prioridad |
|---|----------------|-------------------|----------|
| **F‑01** | Modelo `SecurityEvent` y migración DB | Tablas con campos de guardia, turno, ubicación, tipo, descripción, acciones, adjuntos y método `integrity_hash`. | Alta |
| **F‑02** | API REST: crear evento & obtener markdown | `POST /api/security/events/` y `GET /api/security/events/<id>/markdown/`. | Alta |
| **F‑03** | Generación automática de QR + HMAC | Utiliza `qrcode` y `hmac` para crear imagen base64 incluida en markdown. | Alta |
| **F‑04** | UI (React) para captura de eventos | Formulario que envía al endpoint y muestra vista previa printable (PDF). | Media |
| **F‑05** | CLI / script de generación local (para guardias sin UI) | `security-event-cli create …` que escribe markdown y hace `git add/commit` usando `git‑crypt`. | Media |
| **F‑06** | Integración con `git‑crypt` | Configurar `.gitattributes` para `docs/eventos/**` y automatizar `unlock/lock` en CI. | Media |
| **F‑07** | Job Celery de retención / purge | Elimina eventos > `SECURITY_EVENT_RETENTION_DAYS` y archivos markdown asociados. | Media |
| **F‑08** | Validación QR offline | Herramienta (`validate_event.py`) que decodifica QR, consulta API y compara hash. | Baja |
| **F‑09** | Alertas en Slack/Telegram para eventos críticos | Celery beat task que publica al webhook cuando `event_type='Incidente'` y `severity='Alta'`. | Baja |
| **F‑10** | Documentación y SOP | Guías de uso, entrenamiento, diagramas de flujo. | Alta |

## 4. Arquitectura propuesta (diagrama textual)
```
+-------------------+        +-------------------+        +-------------------+
|   Frontend UI    | <----> |   Django API      | <----> | PostgreSQL (audit) |
| (React/Vite)     |        | (security/events) |        | + SecurityEvent    |
+-------------------+        +-------------------+        +-------------------+
        |                               |
        |  Celery Beat / Workers        |
        v                               v
+-------------------+        +-------------------+
|  Slack / Email    |        |  Git (repo)       |
|  Alert webhook    |        |  docs/eventos/**  |
+-------------------+        +-------------------+
```
- **Celery** ejecuta `purge_security_events` y `monitor_high_severity`.
- **Git‑crypt** protege la carpeta `docs/eventos/` dentro del repositorio.
- **GitHub Actions** verifica que los archivos en `docs/eventos/` estén cifrados y que el markdown sea válido (`markdownlint`).

## 5. Flujo de trabajo completo (guardia → registro → validación)
1. **Captura** – Guardia abre la UI o ejecuta CLI, introduce datos y pulsa *Enviar*.  
2. **Persistencia** – API crea `SecurityEvent`, genera HMAC y QR.  
3. **Generación de plantilla** – API devuelve markdown con QR embebido.  
4. **Impresión / descarga** – Guardía imprime o guarda PDF.  
5. **Commit** – CLI (o script en UI) guarda el markdown bajo `docs/eventos/` y `git‑add/commit` (repositorio protegido con `git‑crypt`).  
6. **Revisión** – Supervisor verifica la firma física o digital y, si está satisfecho, marca el commit como *approved* (pull‑request).  
7. **Retención** – Job Celery elimina automáticamente los registros y archivos al superar la política de retención.  
8. **Auditoría** – Cada acción (creación, validación, purge) queda registrada en `AuditLog` (07).  

## 6. Dependencias técnicas
- **Python**: `django`, `djangorestframework`, `qrcode[pil]`, `cryptography`, `celery`, `django‑celery‑beat`.
- **Frontend**: `react`, `vite`, `axios`, `react‑qr‑reader` (para escanear).
- **Git**: `git‑crypt` (instalar en contenedor dev y CI).
- **CI/CD**: GitHub Actions con steps de `markdownlint`, `git‑crypt unlock`, `pytest`.  
- **Entorno** (`.env`):
  ```
  SECURITY_EVENT_HMAC_KEY=base64:xxxxxxxxxxxx
  SECURITY_EVENT_RETENTION_DAYS=730
  SLACK_WEBHOOK_URL=...
  ```

## 7. Plan de implementación (sprints)
| Sprint | Duración | Entregables |
|--------|----------|-------------|
| **Sprint 1** | 2 sem | Modelo `SecurityEvent`, migración, API básica, pruebas unitarias. |
| **Sprint 2** | 2 sem | Generación QR + HMAC, endpoint markdown, CI lint + `git‑crypt` config. |
| **Sprint 3** | 1 sem | UI React (formulario + preview PDF), CLI simple, documentación inicial. |
| **Sprint 4** | 1 sem | Celery jobs de retención y alertas, integración Slack, pruebas de carga. |
| **Sprint 5** | 1 sem | SOP, entrenamiento al personal, revisión de seguridad (Bandit, OWASP). |
| **Sprint 6** | 1 sem | Deploy a staging, feedback y ajustes finales. |

## 8. Riesgos y mitigaciones
| Riesgo | Impacto | Mitigación |
|--------|---------|------------|
| **Clave HMAC expuesta** | Compromete integridad de todos los eventos. | Guardar `SECURITY_EVENT_HMAC_KEY` solo en `.env` y en `git‑crypt`; rotar cada 6 meses. |
| **Falta de adopción** | Guardias siguen usando papel. | Capacitación práctica, UI offline (CLI), impresión automática. |
| **Sobrecarga de BD** | Gran número de registros. | Índices en `tenant` y `timestamp`, particionado mensual, purge automático. |
| **Problemas de cifrado Git** | Bloqueo de commits. | Scripts de CI que verifican `git‑crypt status` antes de merge. |
| **QR ilegible** | No se puede validar. | Generar QR con `error_correction=Q` y probar con lectores comunes. |

---

## 9. Próximos pasos
1. Crear la carpeta `features` y el archivo consolidado.  
2. Abrir un **issue** en el repositorio con el nombre *Feature: Gestión de eventos de seguridad* y enlazar este documento.  
3. Iniciar el primer sprint (modelo y API).  

---

*Este archivo sirve como punto de partida para el desarrollo futuro y para alinear a todo el equipo sobre el alcance, la arquitectura y los entregables de la nueva funcionalidad.*