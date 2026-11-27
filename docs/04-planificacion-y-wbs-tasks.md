# 📅 Planificación del Proyecto, WBS de Tareas y Limitantes Técnicas
## Sistema de Control y Gestión de Visitantes (SCGV)
**Metodología:** Agile / Scrumban con Gates de Seguridad (DevSecOps)  
**Duración Total Estimada:** 14 a 16 semanas  
**MVP Operativo (Fases 0 + 1):** 7 a 9 semanas  

---

## 1. Cronograma General y Roadmap por Fases

```mermaid
gantt
    title Cronograma de Implementación SCGV
    dateFormat  YYYY-MM-DD
    section Fase 0: Cimientos & Seguridad
    Arquitectura & RLS Base       :f0_1, 2026-12-01, 14d
    Threat Modeling & Docker Init :f0_2, after f0_1, 7d
    section Fase 1: MVP Multi-Tenant
    Backend Django Core & Tenancy :f1_1, after f0_2, 21d
    Frontend Recepción & Check-in :f1_2, after f0_2, 21d
    Integración Check-in + Foto   :f1_3, after f1_1, 14d
    section Fase 2: Automatización Rust
    Microservicio Rust Worker     :f2_1, after f1_3, 14d
    Meta WhatsApp API Cloud       :f2_2, after f2_1, 14d
    section Fase 3: Hardening & Pruebas
    Auditoría, Cifrado AES & E2E  :f3_1, after f2_2, 14d
    Pen-Testing & Carga (k6)      :f3_2, after f3_1, 7d
    section Fase 4: Despliegue Piloto
    Piloto en Sede Central        :f4_1, after f3_2, 14d
```

---

## 2. Análisis Transversal de Limitantes y Restricciones Críticas

Antes de desglosar las tareas, se identifican las **limitantes del proyecto** que condicionan cada decisión técnica:

| Tipo de Limitante | Restricción / Condición de Borde | Impacto en el Desarrollo | Mitigación Planificada |
| :--- | :--- | :--- | :--- |
| **Infraestructura de Red en Sedes** | Ancho de banda inestable o intermitente en sedes remotas (ej. plantas potabilizadoras o depósitos). | Latencia elevada al subir fotos pesadas; fallos de conexión en peticiones de check-in. | Compresión WebP en el navegador del cliente (<80 KB) antes del envío; timeouts tolerantes; cola de reintentos en cliente. |
| **Hardware de Recepción Heterogéneo** | Uso de computadoras de escritorio antiguas o tabletas de gama de entrada con cámaras web de baja resolución. | Errores en la inicialización de video por APIs no soportadas o rendimiento deficiente. | Fallback automático a `<input type="file" capture="environment">` si `getUserMedia` falla; resolución de captura fijada en 640x480. |
| **Políticas y Costos de WhatsApp (Meta)** | Costo por conversación iniciada por empresa (Utility template); riesgo de baneo de número por reportes de spam. | Imposibilidad de enviar mensajes de texto libre; dependencia de aprobación previa de plantillas por Meta. | Uso estricto de plantillas Utility verificadas; limitador de envíos (rate limiter); bloqueo si no existe consentimiento explícito. |
| **Marco Legal de Privacidad (Art. 60 CRBV)** | Prohibición de almacenamiento indefinido de datos personales y biométricos sin consentimiento informado. | Riesgo de demandas por retención ilícita de imágenes faciales. | Job cron de purga destructiva de fotos a los 365 días; tabla de consentimiento con trazabilidad de IP y fecha. |
| **Concurrencia en Mostrador Físico** | Horas pico (08:00 a 09:30 AM) con arribo masivo de visitantes simultáneos en recepción. | Cuellos de botella y colas físicas si la búsqueda o check-in tarda más de 3 segundos. | Pre-registro con código QR/alfanumérico; optimización de índices B-Tree en Postgres; respuesta de API p95 < 1.5s. |
| **Aislamiento Estricto Multi-Tenant** | Una sola base de datos aloja la información de todas las sedes de la organización. | Riesgo crítico de fuga de datos entre sedes si el filtrado falla. | Aislamiento forzoso por PostgreSQL Row-Level Security (RLS) que rechaza consultas sin contexto de sede. |

---

## 3. Estructura de Desglose de Trabajo (WBS / Tasks)

---

### FASE 0: Cimientos de Infraestructura, Seguridad y Modelo de Tenancy
**Objetivo:** Disponer del entorno contenerizado, la persistencia con RLS activo y el pipeline de pruebas de seguridad antes de escribir lógica de negocio.

#### `TASK-001`: Dockerización Completa de la Plataforma y Orquestación de Servicios Base
* **Descripción:** Implementar la arquitectura 100% contenerizada con `docker-compose.yml`, `docker-compose.dev.yml`, y `Dockerfiles` multi-stage para PostgreSQL 16 (con extensiones UUID y RLS), Redis 7.2 (con persistencia AOF y contraseña), Backend Django (Gunicorn + Python 3.12 no-root), Microservicio Rust (compilado en Alpine minimal), Frontend React (build optimizado servido en Nginx) y Proxy Inverso Nginx con terminación TLS 1.3, rate limiting y cabeceras de seguridad HSTS.
* **Entregables:** Stack Docker completo, archivo `.env.example`, scripts de inicio (`entrypoint.sh`), configuración Nginx y volúmenes persistentes (`scgv_pg_data`, `scgv_fotos_cifradas`).
* **Limitantes:** Contenedores estrictamente sin privilegios root; consumo contenido para hardware estándar (mínimo 4 GB RAM); redes internas aisladas sin puertos expuestos al host excepto Nginx 80/443.
* **Definición de Terminado (DoD):** `docker compose up -d` despliega los 6 contenedores en estado `healthy` en < 45 segundos, superando los healthchecks de base de datos, caché y web.

#### `TASK-002`: Implementación del Esquema Relacional y Políticas RLS en PostgreSQL
* **Descripción:** Escribir los scripts DDL de base de datos con tablas particionadas por clave foránea, triggers de auditoría y políticas de Row-Level Security (`app.current_sede_id`).
* **Entregables:** Migraciones iniciales y script SQL de verificación de aislamiento.
* **Limitantes:** RLS añade una pequeña sobrecarga de CPU por query (~2-5%). Requiere índices precisos en `sede_id`.
* **Definición de Terminado (DoD):** Test automatizado donde una consulta directa `SELECT * FROM visita` sin setear la variable de sesión devuelve exactamente 0 filas.

#### `TASK-003`: Configuración de Pipeline de Seguridad CI/CD (SAST/SCA)
* **Descripción:** Integrar linters de seguridad (`bandit`, `pip-audit`, `cargo clippy`, `eslint-plugin-security`) en GitHub Actions / GitLab CI.
* **Entregables:** Workflow automatizado de CI que bloquea PRs con vulnerabilidades conocidas.
* **Limitantes:** Falsos positivos en dependencias secundarias; requiere configuración de excepciones justificadas.
* **Definición de Terminado (DoD):** Ejecución exitosa del pipeline con 0 alertas críticas o altas.

---

### FASE 1: Núcleo Multi-Tenant y Módulo Operativo de Recepción (MVP)
**Objetivo:** Lograr el flujo operativo completo: pre-registro, check-in en mostrador con foto y carnet, y check-out con devolución.

#### `TASK-101`: Middleware de Contexto y Scoped QuerySets en Django
* **Descripción:** Crear `SedeMiddleware` para interceptar `X-Sede-Id`, validar privilegios de usuario y ejecutar `SET LOCAL app.current_sede_id` en la conexión de base de datos.
* **Entregables:** Middleware, clase base `SedeModelBase` y manager `SedeScopedManager`.
* **Limitantes:** Bloqueo de peticiones si falta la cabecera en rutas operativas.
* **Definición de Terminado (DoD):** Cobertura de pruebas unitarias al 100% para el middleware con usuarios multi-sede y monos-sede.

#### `TASK-102`: Módulo de Autenticación JWT y Control de Acceso por Sede (RBAC)
* **Descripción:** Implementar login con credenciales seguras (Argon2id), emisión de Access Token (15 min) y Refresh Token en Cookie segura, con lista de sedes autorizadas.
* **Entregables:** Endpoints `/api/auth/login`, `/api/auth/refresh`, `/api/auth/logout`.
* **Limitantes:** El token no debe ser manipulable; expiración rápida exige renovación transparente en el cliente.
* **Definición de Terminado (DoD):** Pruebas de expiración, rotación de refresh tokens y revocación en Redis JTI.

#### `TASK-103`: Módulo de Pre-registro y Consentimiento Legal
* **Descripción:** API y formulario público/privado para pre-registrar visitas con generación de código alfanumérico único no secuencial y captura de consentimiento informado.
* **Entregables:** Endpoints `/api/sedes/{id}/visitas/pre-registro/` y búsqueda predictiva por DNI.
* **Limitantes:** Validación de números telefónicos internacionales y prevención de pre-registros duplicados.
* **Definición de Terminado (DoD):** Pre-registro validado contra formato de DNI venezolano y teléfono E.164.

#### `TASK-104`: Captura de Fotografía, Sanitización y Cifrado AES-256-GCM
* **Descripción:** Servicio de subida de imágenes que toma el stream de la cámara, sanitiza los píxeles vía Pillow (destruyendo EXIF) y cifra el binario con AES-256-GCM antes de persistir.
* **Entregables:** Servicio criptográfico `ImageCryptoService` y endpoint seguro de consulta de foto.
* **Limitantes:** Impacto de CPU en el cifrado; debe ejecutarse en < 200 ms por imagen de 80 KB.
* **Definición de Terminado (DoD):** Foto inaccesible en disco sin la clave criptográfica; hash SHA-256 verificado en base de datos.

#### `TASK-105`: Asignación Atómica de Carnets con Bloqueo Pesimista
* **Descripción:** Lógica de asignación de carnets durante el check-in utilizando `select_for_update()` para impedir asignación simultánea del mismo carnet a dos visitas.
* **Entregables:** Endpoint `/api/sedes/{id}/visitas/{id}/check-in/` transaccional.
* **Limitantes:** Posibles bloqueos temporales de concurrencia; el timeout de lock de DB debe ser de máx 2 segundos.
* **Definición de Terminado (DoD):** Test de estrés con 20 hilos simultáneos asignando el mismo carnet: exactamente 1 tiene éxito y 19 reciben error 409 Conflict.

#### `TASK-106`: Interfaz Frontend de Recepción, Modo Kiosco y Módulo de Cámara (Webcam & Tablet)
* **Descripción:** Desarrollar las pantallas de recepción en React 18: búsqueda rápida de visitas, asignación de carnets, registro vehicular y el **subsistema universal de cámara**. Este subsistema debe detectar automáticamente cámaras conectadas (`enumerateDevices`), permitir alternar entre la cámara integrada frontal/trasera de la tablet (`facingMode: 'user' | 'environment'`) o webcam USB en PC de escritorio, renderizar stream en tiempo real en `<video>`, capturar snapshot a `<canvas>`, recortar y comprimir a WebP (<75 KB) en el cliente, y ofrecer fallback transparente a `<input type="file" accept="image/*" capture="user">` si se deniegan permisos.
* **Entregables:** Componentes `CameraCaptureModal.tsx`, hook `useCamera.ts`, interfaz táctil responsive con botones ≥48px y estado global en Zustand.
* **Limitantes:** Soporte de WebRTC `getUserMedia` sujeto a contexto HTTPS seguro; variabilidad de resoluciones en sensores de tablets comerciales.
* **Definición de Terminado (DoD):** Flujo de check-in operable en menos de 4 clics en pantalla táctil de tablet, capturando y previsualizando la foto facial en < 2 segundos sin recargar la página.

#### `TASK-107`: Módulo de Check-out y Validación de Devolución de Carnet
* **Descripción:** Pantalla y endpoint de salida física donde se audita la hora exacta y se exige la confirmación del estado del carnet (devuelto, extraviado, retenido).
* **Entregables:** Endpoint `/api/sedes/{id}/visitas/{id}/check-out/` y cambio de estado de carnet a `DISPONIBLE`.
* **Limitantes:** RN-03: No se permite check-out sin definir el estado del carnet.
* **Definición de Terminado (DoD):** Intento de check-out con carnet en blanco es rechazado con 422 Unprocessable Entity.

---

### FASE 2: Motor Asíncrono de Alertas en Rust e Integración WhatsApp
**Objetivo:** Automatizar la detección de carnets no devueltos y despachar recordatorios mediante Meta WhatsApp Cloud API.

#### `TASK-201`: Construcción del Daemon Asíncrono en Rust (`rust-alertas`)
* **Descripción:** Desarrollar el servicio en Rust con `tokio` y `redis-rs` para consumir eventos programados en `ZSET` de Redis (`ZRANGEBYSCORE`).
* **Entregables:** Proyecto `rust-alertas/` con binario compilado optimizado (`--release`).
* **Limitantes:** Consumo de memoria estricto (< 64 MB RAM) y tolerancia a desconexiones de Redis.
* **Definición de Terminado (DoD):** Worker ejecutando polling continuo con 0 leaks de memoria tras 24 horas de prueba.

#### `TASK-202`: Cliente de WhatsApp Business Cloud API con Reintentos Exponenciales
* **Descripción:** Implementar el cliente HTTP con `reqwest` en Rust para comunicarse con la API de Meta, soportando múltiples cuentas por sede y plantillas Utility.
* **Entregables:** Módulo `whatsapp_client.rs` con lógica de reintentos (5 min, 15 min, 60 min).
* **Limitantes:** Manejo estricto de códigos HTTP 429 (Rate Limit de Meta) y protección de tokens en memoria.
* **Definición de Terminado (DoD):** Simulador con mock server de Meta validando el backoff exponencial y registro de intentos.

#### `TASK-203`: Sincronización Bidireccional Django-Rust y Marcado Manual de Resolución
* **Descripción:** Endpoints internos con autenticación por token de servicio (`mTLS` o `Bearer Service Token`) para que Rust consulte si el carnet ya fue devuelto antes de enviar.
* **Entregables:** Endpoints de consulta rápida y resolución manual de alertas por seguridad.
* **Limitantes:** Latencia de verificación interna < 10 ms para no retrasar el bucle de eventos.
* **Definición de Terminado (DoD):** Si un carnet se devuelve antes del vencimiento del tiempo de gracia, la alerta se cancela y no se envía mensaje.

---

### FASE 3: Endurecimiento (Hardening), Auditoría Forense y Pruebas
**Objetivo:** Validar la seguridad integral, la inmutabilidad de logs, la resistencia a ataques y la estabilidad bajo carga.

#### `TASK-301`: Implementación de Bitácora de Auditoría Forense Inmutable
* **Descripción:** Creación de triggers y roles en PostgreSQL para garantizar que la tabla `auditoria` sea estrictamente de solo inserción (Append-Only), auditando accesos a fotos e historiales.
* **Entregables:** Triggers PL/pgSQL y vistas de auditoría para el rol `auditor`.
* **Limitantes:** Crecimiento acelerado de almacenamiento en base de datos; requiere estrategia de particionamiento mensual.
* **Definición de Terminado (DoD):** Intentos de `UPDATE` o `DELETE` sobre la tabla de auditoría lanzan excepciones de seguridad inmediatas.

#### `TASK-302`: Tarea Automatizada de Cumplimiento Legal y Purga de Fotos
* **Descripción:** Script cron / Celery beat que detecta fotos cuya fecha de creación supere los días de retención de la sede (ej. 365 días), ejecutando sobreescritura física y borrado de DB.
* **Entregables:** Comando de gestión Django `purge_expired_photos` y logs de destrucción legal.
* **Limitantes:** Evitar borrado accidental de registros en litigio o incidentes abiertos.
* **Definición de Terminado (DoD):** Ejecución en entorno de test que elimina fotos expiradas y preserva fotos de visitas con incidentes activos.

#### `TASK-303`: Pruebas de Carga y Concurrencia con k6
* **Descripción:** Diseñar scripts de prueba con k6 que simulen 30 recepciones simultáneas haciendo check-in, subida de foto y consulta de panel de seguridad.
* **Entregables:** Reporte de desempeño con percentiles p90, p95 y p99.
* **Limitantes:** Límites de ancho de banda del entorno de staging.
* **Definición de Terminado (DoD):** p95 en check-in < 1.5 s y tasa de error < 0.1% a 50 RPS.

#### `TASK-304`: Pruebas de Penetración Ofensiva (Red Teaming / Pentest)
* **Descripción:** Ejecutar pruebas manuales y con OWASP ZAP intentando explotar: bypass de RLS alterando `X-Sede-Id`, inyección de fotos ejecutables, asignación concurrente de carnets y extracción de JWT.
* **Entregables:** Informe de evaluación de vulnerabilidades y matriz de remediación.
* **Limitantes:** Debe ejecutarse en ambiente aislado sin afectar números reales de WhatsApp.
* **Definición de Terminado (DoD):** 0 vulnerabilidades de criticidad Alta o Crítica pendientes.

---

### FASE 4: Despliegue Piloto, Operación y Capacitación
**Objetivo:** Puesta en marcha en la Sede Central de Hidroven, validación con usuarios reales y soporte continuo.

#### `TASK-401`: Aprovisionamiento de Infraestructura y Configuración de Nginx TLS
* **Descripción:** Configuración del servidor de producción con Nginx, certificados SSL/TLS emitidos automáticamente, cortafuegos UFW y endurecimiento del kernel Linux.
* **Entregables:** Servidor configurado con Ansible / scripts de automatización y SSL calificación A+.
* **Limitantes:** Requisitos mínimos de servidor: 4 vCPU, 8 GB RAM, 100 GB SSD.
* **Definición de Terminado (DoD):** Configuración auditada contra CIS Benchmarks.

#### `TASK-402`: Plan de Contingencia Manual y Recuperación ante Desastres (ISO 22301)
* **Descripción:** Documentar e imprimir el kit de contingencia en papel (formatos de control manual de visitas con numeración correlativa) y configurar backups automáticos diarios a almacenamiento secundario.
* **Entregables:** Manual de contingencia operativa y scripts de respaldo `pg_dump` cifrado.
* **Limitantes:** El personal debe estar capacitado para operar en papel si ocurre un corte eléctrico prolongado.
* **Definición de Terminado (DoD):** Simulacro exitoso de restauración de backup en < 1 hora.

#### `TASK-403`: Capacitación y Despliegue Piloto en Sede Central
* **Descripción:** Capacitación a recepcionistas y personal de vigilancia, despliegue del sistema en tabletas de mostrador y acompañamiento presencial durante los primeros 5 días hábiles.
* **Entregables:** Acta de recepción conforme de la fase piloto y manuales de usuario.
* **Limitantes:** Resistencia inicial al cambio del personal acostumbrado a libros físicos.
* **Definición de Terminado (DoD):** 100% de los ingresos de la sede piloto procesados en el sistema durante una semana completa sin interrupciones.
