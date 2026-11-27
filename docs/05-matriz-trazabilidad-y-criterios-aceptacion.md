# ✅ Matriz de Trazabilidad y Criterios de Aceptación
## Sistema de Control y Gestión de Visitantes (SCGV)
**Versión:** 2.0  
**Enfoque de Calidad:** ISO/IEC 25010 · OWASP ASVS Nivel 2 · Criterios de Aceptación Cuantitativos  

---

## 1. Criterios de Aceptación Formales (Casos de Éxito y Borde)

Los siguientes criterios definen la condición de éxito para considerar el sistema apto para despliegue productivo:

| ID | Escenario Operativo / Criterio | Condiciones de Prueba | Resultado Esperado | Severidad de Fallo |
| :--- | :--- | :--- | :--- | :--- |
| **CA-01** | Búsqueda Inmediata en Mostrador | Ingreso de DNI o escaneo de código alfanumérico de visita pre-registrada. | Despliegue de los datos en pantalla en un tiempo p95 < 2.0 segundos. | Crítica |
| **CA-02** | Validación Mínima de Entrada | Recepcionista verifica identidad física (DNI, nombre, departamento y hora). | El sistema no permite el check-in si alguno de los cuatro parámetros es inválido o no coincide. | Crítica |
| **CA-03** | Captura y Cifrado Fotográfico | Captura de imagen facial mediante cámara web en recepción. | La imagen se re-encodifica a WebP (<100 KB), se cifra con AES-256-GCM y se almacena fuera del webroot. | Alta |
| **CA-04** | Exclusividad y Asignación de Carnet | Asignación de un carnet físico disponible (`CEN-042`). | El carnet pasa a estado `ASIGNADO`. Un intento simultáneo de asignarlo a otra visita es rechazado con error 409 Conflict. | Crítica |
| **CA-05** | Check-out y Devolución Física | Registro de salida de la visita con entrega del carnet. | Se audita la hora exacta de salida. El carnet cambia a `DISPONIBLE`. Si no se entrega, se exige marcar `EXTRAVIADO/DAÑADO/RETENIDO`. | Crítica |
| **CA-06** | Automatización de Alertas WhatsApp | Visita supera el tiempo límite configurado por la sede sin devolver el carnet. | El motor Rust detecta el atraso, verifica que el carnet siga sin devolverse y despacha el mensaje formal con plantilla aprobada. | Alta |
| **CA-07** | Bloqueo por Falta de Consentimiento | Intento de enviar recordatorio a un visitante con `consentimiento_datos = false`. | El sistema bloquea automáticamente la orden de envío y genera una alerta operativa en consola de seguridad. | Alta |
| **CA-08** | Reconocimiento de Visitante Recurrente | Ingreso de un DNI previamente registrado en otra sede de la organización. | El sistema precarga nombre, teléfono y foto anterior, agilizando el registro en < 1 minuto sin duplicar la ficha global. | Media |
| **CA-09** | Aislamiento Estricto entre Sedes | Operador de Sede Central intenta consultar visitas o carnets de Sede Mariperez (vía API directa o header manipulado). | La petición es rechazada con HTTP 403 Forbidden. La consulta a base de datos devuelve 0 registros debido a PostgreSQL RLS. | Crítica |
| **CA-10** | Coexistencia de Carnets Homónimos | Creación del carnet `042` en Sede Central y del carnet `042` en Sede Mariperez. | Ambos carnets coexisten sin colisión gracias a la restricción `UNIQUE(sede_id, numero)` y se muestran como `CEN-042` y `MAR-042`. | Alta |
| **CA-11** | Inmutabilidad de la Bitácora de Auditoría | Intento de `UPDATE` o `DELETE` sobre la tabla `auditoria` por parte de un usuario o administrador. | La base de datos aborta la transacción mediante un trigger de inmutabilidad y emite una excepción de violación de seguridad. | Crítica |
| **CA-12** | Rendimiento y Estrés Concurrente | Ejecución de prueba de carga con k6 simulando 30 operaciones simultáneas de check-in y búsqueda. | 100% de las respuestas completadas con p95 < 3.0 segundos y 0% de errores 5xx. | Alta |
| **CA-13** | Purga Automática por Retención Legal | Ejecución del job programado de purga sobre fotos con antigüedad mayor a los días configurados en la sede. | Las fotos son eliminadas físicamente del disco y la referencia en BD queda anonimizada; las visitas con incidentes legales se preservan. | Alta |
| **CA-14** | Consolidado Ejecutivo Cross-Sede | Usuario con rol `super_admin` o `auditor_global` solicita el reporte consolidado. | El reporte agrupa métricas de todas las sedes activas, registrando una entrada de auditoría con la IP y usuario que consultó. | Media |

---

## 2. Matriz de Trazabilidad Integral

Esta matriz vincula cada **Regla de Negocio (RN)** con los **Requerimientos Funcionales (RF)**, la **Mitigación de Amenazas (Vectores Hacker)**, las **Tareas de Desarrollo (WBS)** y los **Casos de Aceptación (CA)**:

| Regla de Negocio | Requerimientos Asociados | Vector de Amenaza Mitigado | Tarea WBS Encargada | Caso de Aceptación |
| :--- | :--- | :--- | :--- | :--- |
| **RN-01** (Unicidad de visita activa) | RF-04, RF-08, RF-09 | Vector 1 (Inyección de registros duplicados) | `TASK-103`, `TASK-105` | `CA-02` |
| **RN-02** (Exclusividad de carnet) | RF-19, RF-20, RF-21 | Vector 2 (Race condition / TOCTOU) | `TASK-002`, `TASK-105` | `CA-04` |
| **RN-03** (Salida condicionada a carnet) | RF-22, RF-23, RF-24 | Vector 2 (Evasión de inventario físico) | `TASK-107` | `CA-05` |
| **RN-04** (Consentimiento WhatsApp) | RF-05, RF-27, RF-31 | Vector 4 (Fraude de peaje, spam, demandas) | `TASK-103`, `TASK-202` | `CA-07` |
| **RN-05** (Tiempo de gracia por sede) | RF-26, RF-32 | Vector 4 (Agotamiento prematuro de cuota API) | `TASK-101`, `TASK-201` | `CA-06` |
| **RN-06** (Validación obligatoria en mostrador)| RF-08, RF-09, RF-10 | Vector 6 (Suplantación de identidad física) | `TASK-104`, `TASK-106` | `CA-01`, `CA-02` |
| **RN-07** (Reutilización de ficha global) | RF-34, RF-35, RF-37 | Vector 1 (Fuga de historiales entre sedes) | `TASK-002`, `TASK-103` | `CA-08` |
| **RN-08** (Acceso restringido a fotos) | RF-43, RF-50 | Vector 3, Vector 5 (Extracción de biometría) | `TASK-104`, `TASK-301` | `CA-03` |
| **RN-09** (Purga automática de fotos) | RF-39, RF-52 | Vector 7 (Incumplimiento legal Art. 60) | `TASK-302` | `CA-13` |
| **RN-10** (Check-out con carnet asignado) | RF-22, RF-25 | Vector 2 (Descontrol de visitas dentro) | `TASK-107` | `CA-05` |
| **RN-11** (Caducidad de pre-registros) | RF-06 | Vector 4 (Acumulación de pre-registros zombis)| `TASK-103`, `TASK-201` | `CA-01` |
| **RN-12** (Pertenencia estricta a una sede) | RF-45, RF-54 | Vector 1 (BOLA / Fuga cross-tenant) | `TASK-002`, `TASK-101` | `CA-09` |
| **RN-13** (Unicidad de DNI en organización) | RF-04, RF-34 | Vector 1 (Colisión de identidades) | `TASK-002`, `TASK-103` | `CA-08` |
| **RN-14** (Formato de carnet `SEDE-NUM`) | RF-20, RF-47 | Vector 2 (Confusión de credenciales físicas) | `TASK-002`, `TASK-105` | `CA-10` |
| **RN-15** (Contexto activo en `X-Sede-Id`) | RF-45, RF-55 | Vector 1 (Escalamiento de privilegios) | `TASK-101`, `TASK-102` | `CA-09` |
| **RN-16** (Aislamiento de recepción local) | RF-36, RF-53 | Vector 1 (Espionaje inter-sede) | `TASK-002`, `TASK-101` | `CA-09` |
| **RN-17** (Privilegio cross-sede auditado) | RF-53, RF-56 | Vector 5, Vector 7 (Abuso de superusuario) | `TASK-101`, `TASK-301` | `CA-14` |
| **RN-18** (Herencia de configuración) | RF-48 | Vector 1 (Sobrescritura ilícita de config) | `TASK-002`, `TASK-101` | `CA-06` |
| **RN-19** (Preservación de sedes inactivas)| RF-54 | Vector 7 (Destrucción de evidencia histórica) | `TASK-002`, `TASK-301` | `CA-14` |
| **RN-20** (Departamentos estancos por sede)| RF-46 | Vector 1 (Corrupción de catálogos) | `TASK-002`, `TASK-101` | `CA-02` |

---

## 3. Protocolo de Aprobación y Gates de Calidad (Quality Gates)

Para promover el sistema entre fases, se deben validar formalmente los siguientes checkpoints:

```mermaid
flowchart LR
    G0["Gate 0: Seguridad Base\n- RLS verificado\n- SAST/SCA en verde\n- Docker listo"] --> G1["Gate 1: MVP Operativo\n- Check-in < 3s\n- Foto cifrada AES\n- Lock pesimista carnet"]
    G1 --> G2["Gate 2: Alertas Rust\n- ZSET consumo OK\n- Meta WhatsApp OK\n- Cero memory leaks"]
    G2 --> G3["Gate 3: Hardening\n- Pentest superado\n- Carga k6 p95 < 1.5s\n- Purga legal testeada"]
    G3 --> G4["Gate 4: Despliegue Piloto\n- Manuales de usuario\n- Plan de contingencia\n- Aprobación Hidroven"]
```
