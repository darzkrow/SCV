# 📋 Especificación de Requerimientos de Software (SRS) y Alcance
## Sistema de Control y Gestión de Visitantes (SCGV)
**Organización Piloto:** Hidroven  
**Versión:** 2.0  
**Clasificación:** Confidencial / Técnico Operativo  

---

## 1. Introducción y Propósito

El presente documento formaliza los requerimientos funcionales, no funcionales, reglas de negocio y alcance del **Sistema de Control y Gestión de Visitantes (SCGV)**. La plataforma está orientada a gestionar el ciclo de vida completo de acceso físico (pre-registro, check-in, asignación de credenciales físicas, registro vehicular/estacionamiento, auditoría en tiempo real, check-out y recuperación de credenciales) en organizaciones geográficamente distribuidas con un modelo multi-entidad jerárquico.

---

## 2. Alcance del Sistema

### 2.1. Alcance Incluido (In-Scope v1.0)
1. **Gestión Jerárquica de Entidades:** Organización raíz, sedes operativas independientes y departamentos específicos por sede.
2. **Pre-registro y Agendamiento Web:** Generación de códigos únicos de visita, validación de DNI/cédula, captura de consentimiento expreso para tratamiento de datos y notificaciones.
3. **Módulo de Recepción (Kiosco / Desktop / Tablet):** Búsqueda rápida (<3s), validación de identidad en sitio, captura fotográfica vía cámara web (`getUserMedia`), registro de ingreso (peatonal, vehicular, acompañantes).
4. **Control de Estacionamiento:** Registro de ubicación física (zona, nivel, plaza) y auditoría temporal de permanencia del vehículo.
5. **Ciclo de Vida de Carnets / Credenciales Temporales:** Inventario físico por sede con numeración con prefijo (`CODIGO_SEDE-NUMERO`), control de colisiones de asignación concurrente, check-out obligatorio y reporte de extravíos.
6. **Motor Autónomo de Alertas por WhatsApp:** Microservicio en Rust para monitoreo de carnets retenidos post-visita o que superen el tiempo permitido, ejecutando recordatorios automáticos con backoff exponencial y multi-cuenta por sede.
7. **Gestión de Visitantes Recurrentes:** Ficha global de visitante a nivel organización, con historial de visitas estrictamente aislado por sede según privilegios del operador.
8. **Paneles Operativos:** Monitor de seguridad en tiempo real (personas y vehículos dentro), consola de alertas y auditoría forense.
9. **Seguridad y Privacidad por Diseño:** Row-Level Security (RLS) en base de datos, cifrado AES-256 de fotografías y datos sensibles, purga programada por retención legal.

### 2.2. Fuera de Alcance (Out-of-Scope v1.0)
1. **Biometría automatizada:** Motores de reconocimiento facial 1:N o lectura de huellas dactilares.
2. **Integración con hardware de acceso físico directo:** Accionamiento de torniquetes, talanqueras electromecánicas o cerraduras biométricas (la validación es procedimental por personal de recepción/seguridad).
3. **Cobro y Facturación de Estacionamiento:** No incluye pasarelas de pago, tarificación horaria ni tickets fiscales.
4. **Sincronización con Directorio Activo / LDAP / SAML:** Planificada para fases posteriores (v2.0). La autenticación en v1.0 se gestiona internamente vía JWT con RBAC por sede.
5. **Aplicaciones Móviles Nativas:** Se implementa una Single Page Application (SPA) responsive para escritorio y tabletas de recepción.

---

## 3. Matriz de Roles y Control de Acceso (RBAC Jerárquico)

| Rol Técnico | Alcance de Datos | Permisos y Capacidades Clave | Restricciones de Seguridad |
| :--- | :--- | :--- | :--- |
| **`super_admin`** | Organización completa (Global) | Alta/baja de sedes, asignación de administradores de sede, configuración de políticas globales, reportes consolidados cross-sede, bypass de RLS auditado. | Requiere autenticación reforzada y MFA obligatorio. No realiza operaciones de recepción diaria. |
| **`admin_sede`** | Una sede específica | Gestión de usuarios de su sede, catálogos (departamentos, áreas de estacionamiento), inventario de carnets, configuración de tiempos de alerta y retención local. | Bloqueado terminantemente para consultar datos o configurar otras sedes. |
| **`recepcion`** | Sede(s) asignada(s) activa(s) | Pre-registro, búsqueda de visitantes, check-in, captura de fotos, asignación/devolución de carnets, check-out, registro de estacionamiento. | Solo visualiza historial local de la sede activa. No puede exportar bases de datos ni alterar configuraciones de sede. |
| **`seguridad`** | Sede(s) asignada(s) activa(s) | Panel en tiempo real de personas y vehículos dentro, lista de carnets pendientes, monitoreo de alertas, registro de incidentes, visualización de foto para validación. | Acceso de solo lectura operativo + creación de incidentes. Sin acceso a borrado ni modificación de fichas. |
| **`auditor`** | Sede asignada o Global | Acceso de solo lectura a logs de auditoría forense, estadísticas de visitas y reportes históricos. | Bloqueado para cualquier operación de escritura (CREATE, UPDATE, DELETE). Acceso a fotos encriptadas solo con justificación de ticket. |
| **`anfitrion`** | Su departamento | Registro anticipado de pre-visitas para su departamento y consulta del estado de sus invitados agendados. | No ve visitas de otros anfitriones ni accede a recepción. |

---

## 4. Requerimientos Funcionales (RF)

### M1. Pre-registro y Agendamiento
* **RF-01:** El sistema debe permitir registrar una visita anticipada indicando: nombre completo, DNI/cédula, número telefónico internacional (formato E.164), sede destino, departamento, anfitrión, fecha y ventana horaria de la cita.
* **RF-02:** El sistema debe generar un código alfanumérico único no secuencial (UUID corto o hash de 8 caracteres en mayúsculas) asociado a cada pre-registro.
* **RF-03:** El sistema debe permitir la búsqueda inmediata de una visita pre-registrada a través del DNI o del código único de visita.
* **RF-04:** El sistema debe validar el formato sintáctico del DNI (según normativa nacional V/E/J/G) e impedir pre-registros duplicados activos para el mismo visitante en la misma fecha y sede.
* **RF-05:** El sistema debe requerir y registrar de forma obligatoria la aceptación del consentimiento informado para el tratamiento de datos personales y la recepción de notificaciones vía WhatsApp (fecha, hora, versión del texto legal e IP del registro).
* **RF-06:** El anfitrión o el personal de recepción debe poder modificar la hora de cita o cancelar el pre-registro antes de que se ejecute el check-in.

### M2. Recepción y Check-in
* **RF-07:** El módulo de recepción debe permitir localizar visitas pre-registradas mediante escaneo de código o ingreso de DNI en menos de 2 segundos.
* **RF-08:** En el punto de entrada, el recepcionista debe confirmar la identidad del visitante validando exclusivamente: nombre, DNI físico, departamento de destino y hora de cita pactada.
* **RF-09:** El sistema debe capturar automáticamente el timestamp de entrada con precisión de segundos (hora del servidor sincronizada vía NTP).
* **RF-10:** El sistema debe capturar la fotografía facial del visitante de forma directa y nativa, admitiendo tanto **webcam USB (en PCs de escritorio)** como la **cámara integrada en tabletas o laptops** (con soporte para conmutar dinámicamente entre cámara frontal `user` y trasera `environment` mediante `navigator.mediaDevices.getUserMedia`), ofreciendo previsualización en vivo en `<video>`, captura y recorte en `<canvas>`, compresión optimizada en el cliente a WebP (<75 KB) y fallback automático a `<input type="file" capture="user">` si se deniegan permisos.
* **RF-11:** El sistema debe registrar la modalidad de ingreso: Peatonal, Vehicular, o Acompañado (registrando cantidad y nombres de acompañantes si aplica).
* **RF-12:** Si el ingreso es vehicular, el sistema debe solicitar: tipo de vehículo, marca, modelo, color y placa/matrícula.
* **RF-13:** El sistema debe asociar de manera obligatoria el departamento de destino y la persona anfitriona dentro de la sede activa.
* **RF-14:** El sistema debe permitir anexar observaciones de recepción o notas de seguridad confidenciales asociadas al registro de entrada.

### M3. Estacionamiento y Control Vehicular
* **RF-15:** El sistema debe permitir marcar la bandera de uso de estacionamiento en el check-in.
* **RF-16:** El sistema debe registrar la ubicación exacta del vehículo asignando zona, nivel y número de plaza/cajón disponible.
* **RF-17:** El sistema debe auditar la hora exacta de ingreso y liberación de la plaza de estacionamiento (coordinado con el check-out de la visita).
* **RF-18:** El personal de seguridad debe disponer de una vista de "Vehículos en Instalaciones" con filtro por tiempo de permanencia y ubicación.

### M4. Control y Ciclo de Vida de Carnets Físicos
* **RF-19:** Durante el check-in, el sistema debe desplegar la lista de carnets físicos disponibles para la sede activa y permitir asignar uno.
* **RF-20:** El sistema debe registrar la relación biunívoca entre la visita activa y el carnet asignado, grabando la hora exacta de entrega.
* **RF-21:** El sistema debe garantizar a nivel transaccional y mediante restricciones de integridad en base de datos que un carnet en estado `ASIGNADO` no pueda ser reasignado a ninguna otra visita.
* **RF-22:** En el check-out, el sistema debe exigir la confirmación física de la devolución del carnet para cambiar su estado a `DISPONIBLE`.
* **RF-23:** El sistema debe registrar de forma diferenciada la hora de salida física del visitante y la hora real de devolución del carnet.
* **RF-24:** En caso de no entrega, el operador debe poder marcar el carnet como `EXTRAVIADO`, `DAÑADO` o `RETENIDO_POR_SEGURIDAD`, disparando la apertura de un incidente de seguridad.
* **RF-25:** El sistema debe proveer una lista en tiempo real de "Carnets Pendientes de Devolución" visible en recepción y seguridad.

### M5. Automatización y Alertas WhatsApp (Motor Rust)
* **RF-26:** El sistema debe detectar automáticamente cuando una visita con carnet asignado supera el tiempo límite configurado para la sede sin haber completado el check-out o la entrega del carnet.
* **RF-27:** El motor de alertas debe despachar un mensaje formal por WhatsApp Business API al teléfono del visitante cuando se active la condición de atraso.
* **RF-28:** El mensaje debe utilizar una plantilla pre-aprobada por Meta (categoría Utility) interpolando: Nombre del visitante, Número de carnet y Datos de contacto de la sede.
* **RF-29:** El sistema debe registrar en base de datos el historial de cada notificación: fecha/hora, número destino, identificador de mensaje de WhatsApp, estado (`PENDIENTE`, `ENVIADO`, `ENTREGADO`, `FALLIDO`) y cantidad de reintentos.
* **RF-30:** Ante fallas de conexión o límites de tasa (HTTP 429 / 5xx) con la API de WhatsApp, el microservicio Rust debe reintentar el despacho hasta un máximo de 3 veces con retroceso exponencial (5 min, 15 min, 60 min).
* **RF-31:** El sistema debe bloquear terminantemente cualquier intento de envío de mensaje si el registro del visitante no cuenta con la bandera de consentimiento explícito (`consentimiento = true`).
* **RF-32:** El tiempo de gracia antes del disparo de la alerta debe ser configurable de manera independiente para cada sede (por ejemplo, 30 min, 60 min o al cierre de la jornada).
* **RF-33:** El personal de seguridad o recepción debe poder marcar manualmente una alerta como `RESUELTA` en caso de regularización física inmediata.

### M6. Visitantes Recurrentes e Historial Organizacional
* **RF-34:** Al ingresar un DNI en pre-registro o recepción, el sistema debe consultar si el visitante existe en la base central de la organización.
* **RF-35:** Si existe, el sistema debe precargar sus datos demográficos (nombre, teléfono) y fotografía previa, agilizando el check-in a menos de 1 minuto.
* **RF-36:** El sistema debe permitir consultar el historial cronológico de visitas previas: fechas, horas de entrada/salida, departamento y persona visitada.
* **RF-37:** El sistema debe ofrecer búsqueda predictiva de visitantes por nombre parcial, DNI o número telefónico.
* **RF-38:** El módulo de reportes debe permitir filtrar historiales por rangos de fecha, sedes específicas o anfitriones.
* **RF-39:** El sistema debe ejecutar la política de retención y anonimización de datos históricos según los plazos legales y operativos parametrizados.
* **RF-53:** El historial cross-sede (visitas realizadas en sedes distintas a la activa) estará estrictamente restringido a roles `super_admin` o `auditor`, registrando una traza obligatoria de auditoría ante cada consulta.

### M7. Panel de Seguridad e Incidentes
* **RF-40:** Panel de control táctico para guardias de seguridad que liste en vivo todas las personas que permanecen dentro de las instalaciones por sede.
* **RF-41:** Widget de alertas críticas para carnets con tiempo excedido o visitantes que no registraron salida al cierre de la sede.
* **RF-42:** Tablero de estado de alertas WhatsApp enviadas, pendientes y no entregadas.
* **RF-43:** Visualización controlada y restringida de la fotografía del visitante para verificación visual en garitas o puntos de control interno.
* **RF-44:** Registro de incidentes de seguridad vinculados a la visita (ej. altercados, ingreso a zonas restringidas, daño a instalaciones o pérdida de credencial) con asignación de severidad (`BAJA`, `MEDIA`, `ALTA`, `CRITICA`).

### M8. Administración Multi-Entidad Jerárquica
* **RF-45:** Módulo de administración de usuarios locales, asignación de roles y control de credenciales por sede.
* **RF-46:** Mantenimiento de catálogo de departamentos y divisiones internas por sede.
* **RF-47:** Inventario y aprovisionamiento de lotes de carnets físicos por sede.
* **RF-48:** Parámetros de configuración por sede: tiempo máximo de permanencia, tolerancia de alerta, retención de fotos, credenciales de WhatsApp Business dedicadas.
* **RF-49:** Generación de reportes analíticos: afluencia horaria, tiempos medios de permanencia, visitantes frecuentes, incidentes y tasa de carnets extraviados.
* **RF-54:** Gestión de ciclo de vida de sedes físicas (creación, edición, suspensión temporal) exclusivo para `super_admin`.
* **RF-55:** Mapeo de usuarios a múltiples sedes (`UsuarioSede`), definiendo roles específicos para cada sede asignada.
* **RF-56:** Generación de reportes ejecutivos consolidados a nivel organizacional con segmentación por sede.

### M9. Privacidad, Cumplimiento y Auditoría Forense
* **RF-50:** Registro inmutable de auditoría para cada transacción: usuario, sede, IP origen, User-Agent, entidad afectada, tipo de acción (`INSERT`, `UPDATE`, `DELETE`, `VIEW_SENSITIVE`) y payload de cambios.
* **RF-51:** Módulo para la atención de solicitudes de derechos ARCO (Acceso, Rectificación, Cancelación y Oposición / Derecho al Olvido), permitiendo anonimizar registros a solicitud fundada.
* **RF-52:** Tarea programada automatizada para purga y eliminación criptográfica de fotografías faciales y datos temporales al expirar la ventana de retención (ej. 365 días).

---

## 5. Requerimientos No Funcionales (RNF) - Marco ISO/IEC 25010

| ID | Requerimiento / Atributo | Categoría ISO 25010 | Métrica Cuantitativa / Criterio de Éxito | Método de Verificación |
| :--- | :--- | :--- | :--- | :--- |
| **RNF-01** | Cifrado en Tránsito Completo | Seguridad / Confidencialidad | 100% del tráfico sobre HTTPS con TLS 1.3 (fallback TLS 1.2 estricto), certificados válidos y cabecera HSTS activa (`max-age=31536000; includeSubDomains`). Cifrado interno Redis con TLS y PostgreSQL con `sslmode=verify-full`. | SSL Labs Scan (calificación A+) y linters de red. |
| **RNF-02** | Cifrado en Reposo de Datos Sensibles | Seguridad / Confidencialidad | Cifrado AES-256-GCM para fotos en disco y campos PII críticos (DNI, teléfonos, tokens de WhatsApp). Llaves gestionadas vía KMS / variables protegidas con rotación anual. | Análisis de código estático y auditoría de dumps de DB / filesystem. |
| **RNF-03** | Auditoría Exhaustiva de Accesos | Seguridad / Trazabilidad | 100% de consultas a fotos, historiales cross-sede y modificaciones operativas registradas en tabla de auditoría con latencia de persistencia < 50ms. | Test suite de auditoría y revisión de logs. |
| **RNF-04** | Autenticación y Ciclo de Vida de Sesión | Seguridad / Integridad | Tokens JWT firmados con RSA-256 o Ed25519; access tokens con expiración de 15 minutos, refresh tokens con expiración de 8 horas y rotación por uso único. Revocación inmediata en Redis Blacklist. | Tests automatizados de expiración y reuso de tokens. |
| **RNF-05** | Tiempo de Respuesta en Recepción | Eficiencia de Desempeño | Búsqueda de visitante y ejecución de check-in con respuesta de backend p95 < 1.5 segundos; renderizado completo de UI p95 < 3.0 segundos bajo carga nominal. | Pruebas de carga con k6 simulando 30 recepciones simultáneas. |
| **RNF-06** | Disponibilidad Operativa del Sistema | Confiabilidad / Disponibilidad | Disponibilidad ≥ 99.5% durante el horario operativo hábil de las sedes (06:00 a 20:00). Ventanas de mantenimiento fuera de horario comercial. | Monitoreo sintético con Uptime Kuma / Prometheus Blackbox. |
| **RNF-07** | Ergonomía y Usabilidad en Mostrador | Usabilidad / Operabilidad | Flujo de check-in operable en un máximo de 4 clics/interacciones en interfaces táctiles (tablets ≥ 10") y desktop; botones primarios con área táctil ≥ 48x48 px. | Pruebas de usabilidad con recepcionistas reales y métricas de error. |
| **RNF-08** | Diseño Responsivo y Compatibilidad | Portabilidad / Compatibilidad | Soporte fluido en Chrome ≥ 110, Firefox ≥ 115, Edge ≥ 110 y Safari Mobile en resoluciones desde 768px (tablets verticales) hasta 4K (monitores de seguridad). | Pruebas multi-browser con Playwright cross-device. |
| **RNF-09** | Continuidad y Recuperación ante Desastres | Confiabilidad / Recuperabilidad | RPO (Recovery Point Objective) ≤ 1 hora (vía WAL archiving de PostgreSQL); RTO (Recovery Time Objective) ≤ 2 horas. Plan manual de contingencia en papel según ISO 22301. | Simulacro semestral de restauración completa de backup. |
| **RNF-10** | Retención y Centralización de Logs | Mantenibilidad / Trazabilidad | Logs estructurados en JSON con correlación `request_id`, centralizados con retención mínima de 365 días sin incluir contraseñas, números de tarjeta ni llaves privadas. | Auditoría de pipelines de logs (Vector / Loki / ELK). |
| **RNF-11** | Escalabilidad del Motor de Alertas | Capacidad / Escalabilidad | El microservicio en Rust debe ser 100% stateless, capaz de procesar 500 alertas concurrentes por segundo con consumo de memoria inferior a 64 MB por instancia. | Benchmarks de Rust con mock server de WhatsApp. |
| **RNF-12** | Localización Lingüística y Regional | Usabilidad / Conformidad | Interfaz completa y mensajes predeterminados en Español neutro; formateo de fechas en DD/MM/YYYY y horas en formato 24h conforme a usos y costumbres locales. | Pruebas i18n con suite de pruebas de interfaz. |
| **RNF-13** | Aislamiento Multi-Tenant Verificable | Seguridad / Aislamiento | Cero fugas de información inter-sede: 100% de consultas SQL operativas deben filtrar por `sede_id` respaldadas por PostgreSQL Row-Level Security (RLS) activo. | Test unitario de penetración ejecutando queries directas con RLS activo sin sede seteada. |
| **RNF-14** | Resistencia a Inundaciones de Tráfico | Confiabilidad / Resiliencia | Rate limiting dinámico: máx 5 intentos/minuto en `/api/auth/login`, máx 20 pre-registros/minuto por IP pública. Respuestas 429 con cabecera `Retry-After`. | Test de penetración y carga con k6 / OWASP ZAP. |
| **RNF-15** | Consumo Eficiente de Recursos en Cliente | Eficiencia / Recursos | El bundle del frontend no debe superar los 350 KB gzip en carga inicial; uso de memoria en navegador en recepción continuada < 150 MB tras 8 horas de operación. | Auditoría Lighthouse y profiling de memoria en Chrome DevTools. |

---

## 6. Reglas de Negocio (RN)

* **RN-01 (Unicidad de Visita Activa):** Un visitante no puede poseer dos registros de visita en estado `EN_INSTALACIONES` de manera simultánea en la misma sede física.
* **RN-02 (Exclusividad del Carnet):** Un carnet físico solo puede estar asociado a una única visita activa a la vez. Si el carnet figura `ASIGNADO`, el sistema bloquea cualquier reasignación.
* **RN-03 (Condición de Salida Fina):** No es posible procesar el `check-out` de una visita sin antes definir explícitamente el estado del carnet (`DEVUELTO`, `EXTRAVIADO`, `DAÑADO` o `RETENIDO`).
* **RN-04 (Consentimiento Requerido para Mensajería):** Ninguna alerta automatizada de WhatsApp se despachará si el visitante no tiene registrado el consentimiento explícito (`consentimiento = true`) y un número válido con código de país.
* **RN-05 (Tiempo de Gracia Parametrizable):** El umbral temporal para declarar un carnet como "no devuelto" es parametrizable por cada sede (ejemplo: 4 horas continuas de permanencia o 30 minutos tras la hora pactada de fin de cita).
* **RN-06 (Validación Mínima Obligatoria en Mostrador):** Para autorizar el ingreso físico en recepción, es mandatorio validar cuatro parámetros: Identidad verificada contra DNI físico, Coincidencia de nombre, Departamento de destino válido y Hora autorizada.
* **RN-07 (Reutilización de Identidad Global):** Si un visitante ya existe en la organización (mismo DNI), el sistema reutiliza su ficha maestra para evitar duplicados, pero genera un nuevo registro de visita estrictamente acotado a la sede del evento.
* **RN-08 (Restricción de Acceso a Biometría/Foto):** La fotografía del visitante solo puede ser visualizada por personal con roles `recepcion`, `seguridad`, `admin_sede` o `super_admin` con justificación en auditoría. Está prohibido el acceso público a endpoints de fotos.
* **RN-09 (Purga Automática de Archivos Biométricos):** Al cumplirse el período de retención legal configurado en la sede (ej. 365 días), el binario de la fotografía debe ser destruido físicamente del almacenamiento y su campo en base de datos anonimizado.
* **RN-10 (Check-out Condicionado a Carnet):** Si una visita ingresó como peatón con carnet asignado, el check-out no se consolida hasta que el operador certifique en pantalla la recepción del carnet.
* **RN-11 (Caducidad de Pre-registros):** Un pre-registro no ejecutado caduca automáticamente a las 23:59:59 del día agendado (o tras X horas configurables por sede), pasando a estado `EXPIRADO`.
* **RN-12 (Pertenencia Estricta de Datos Operativos):** Todo registro de visita, estacionamiento, carnet, incidente y configuración pertenece a una y solo una sede (`sede_id NOT NULL`).
* **RN-13 (Unicidad de DNI por Organización):** El documento de identidad (DNI/Cédula) es la clave natural única de cada visitante dentro del tenant raíz (Organización).
* **RN-14 (Nomenclatura y Formato de Carnet):** Cada carnet físico posee un código visible compuesto por el código mnemónico de la sede y el correlativo numérico (ej. `CEN-001`, `MAR-042`).
* **RN-15 (Contexto de Sede Activa por Petición):** Aunque un usuario tenga privilegios en múltiples sedes, cada solicitud HTTP a la API debe operar bajo un único contexto explícito transmitido mediante la cabecera `X-Sede-Id`.
* **RN-16 (Aislamiento Operativo de Recepción):** Un operador de recepción asignado a la Sede Central no tiene visibilidad ni privilegios sobre los visitantes, carnets ni reportes de la Sede Mariperez.
* **RN-17 (Privilegio Excepcional Cross-Sede):** Solo los usuarios con rol `super_admin` o `auditor` pueden consultar el consolidado multi-sede, dejando constancia obligatoria en la bitácora de auditoría.
* **RN-18 (Herencia y Sobrescritura de Parámetros):** Las configuraciones operativas se heredan de los valores predeterminados de la organización, pero cada sede puede sobrescribir sus propios límites de tiempo, plantillas de WhatsApp y períodos de retención.
* **RN-19 (Preservación de Sedes Inactivas):** La desactivación lógica de una sede impide nuevos registros, pero preserva la integridad referencial y el acceso de solo lectura para auditorías históricas.
* **RN-20 (Catálogo de Departamentos Estanco):** Los departamentos pertenecen exclusivamente a la sede donde fueron creados; no existen departamentos globales compartidos entre sedes con distintas estructuras físicas.

---

## 7. Marco Legal y Normativo

### 7.1. Legislación Venezolana Aplicable
* **Constitución de la República Bolivariana de Venezuela (Art. 60):** Garantiza la protección del honor, vida privada, intimidad, propia imagen y reputación. Fundamenta la necesidad de consentimiento explícito y proporcionalidad en la recolección de fotografías y números de contacto.
* **Ley Especial contra los Delitos Informáticos (G.O. 37.313/2001):**
  * *Art. 6 (Acceso Indebido):* Sanciona el acceso a sistemas sin debida autorización. Justifica el aislamiento multi-sede y la obligatoriedad de autenticación robusta.
  * *Art. 11 (Espionaje Informático) y Art. 20 (Violación de la Privacidad de la Data):* Obliga a la implementación de cifrado en reposo y en tránsito sobre datos de carácter privado.
  * *Art. 12 (Falsificación de Documentos):* Penaliza la alteración de registros informáticos; exige inmutabilidad en los logs de auditoría.
* **Reglamento de los Servicios de Vigilancia y Seguridad Privada (G.O. 6.364/2018):** Normativa que regula el registro y control físico de personas en instalaciones corporativas y públicas.

### 7.2. Estándares Internacionales ISO / COVENIN
* **ISO/IEC 27001 (Control A.7.2 - Entrada Física):** Exige autenticar identidades de visitantes, registrar horas de ingreso y salida, otorgar credenciales de acceso físico temporales y garantizar su restitución formal al salir.
* **ISO/IEC 27701 (Gestión de la Privacidad de la Información):** Marco rector para el tratamiento de PII (Personally Identifiable Information), minimización de datos, gestión de consentimiento y definición de ciclos de retención.
* **ISO 31000 (Gestión de Riesgos):** Metodología utilizada para la evaluación sistemática de riesgos operativos y de seguridad del proyecto.
* **ISO 22301 (Continuidad de Negocio):** Obliga a contemplar procedimientos manuales de contingencia (bitácoras en papel normalizadas) en caso de caída del fluido eléctrico o de la infraestructura tecnológica.
* **ISO/IEC 25010 (Calidad del Producto Software):** Estructuración de requerimientos no funcionales bajo métricas cuantificables de rendimiento, seguridad, usabilidad y mantenibilidad.
