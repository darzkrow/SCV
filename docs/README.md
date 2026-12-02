# 📚 Documentación de Ingeniería y Arquitectura: SCGV
## Sistema de Control y Gestión de Visitantes
**Organización Piloto:** Hidroven  
**Versión:** 2.0 (Consolidado)  
**Stack Tecnológico:** Django 5 (DRF) · React 18 (Vite + TS) · Rust (Tokio) · Redis 7 · PostgreSQL 16 · WhatsApp Business API  
**Marco Normativo y Seguridad:** ISO/IEC 27001 (A.7.2) · ISO/IEC 27701 · ISO 31000 · ISO 22301 · ISO/IEC 25010 · Constitución VE (Art. 60) · Ley Especial contra Delitos Informáticos  

---

## 🗺️ Mapa de la Documentación

Esta carpeta `docs/` contiene el compendio técnico y operativo para la planificación, diseño de detalle, aseguramiento defensivo y ejecución del desarrollo del sistema:

| Documento | Descripción y Contenido Clave |
| :--- | :--- |
| **[01. Especificación de Requerimientos y Alcance](file:///c:/Users/Gfran/Desktop/SCV/docs/01-requerimientos-y-alcance.md)** | • Alcance detallado (In-Scope vs Out-of-Scope).<br>• Matriz de roles RBAC jerárquica (`super_admin`, `admin_sede`, `recepcion`, `seguridad`, etc.).<br>• 56 Requerimientos Funcionales (RF-01 a RF-56) estructurados en 9 módulos.<br>• 15 Requerimientos No Funcionales (RNF-01 a RNF-15) bajo norma ISO/IEC 25010 con métricas objetivas.<br>• 20 Reglas de Negocio (RN-01 a RN-20).<br>• Marco normativo nacional e internacional aplicable. |
| **[02. Diseño Técnico y Arquitectura](file:///c:/Users/Gfran/Desktop/SCV/docs/02-diseno-tecnico-y-arquitectura.md)** | • Diagrama C4 de Contenedores y Flujos de Comunicación.<br>• Modelo de Tenancy jerárquico de 3 niveles con doble aislamiento (`SedeMiddleware` + PostgreSQL RLS nativo).<br>• Diccionario de datos y esquema DDL completo (11 tablas con constraints e índices de rendimiento).<br>• Microservicio asíncrono Rust (`rust-alertas`) con Tokio y colas de retardo `ZSET` en Redis.<br>• **Subsistema Universal de Cámara**: Captura directa con Webcam USB o cámara integrada de Tablet (conmutación frontal/trasera `facingMode`), preview en vivo, recorte y compresión WebP en cliente.<br>• **Estrategia Completa de Dockerización**: Topología de 6 contenedores seguros sin root, healthchecks y volúmenes persistentes.<br>• Contratos de API REST con esquemas de request/response y manejo de errores. |
| **[03. Modelo de Amenazas y Seguridad Ofensiva ("Pensar como un Hacker")](file:///c:/Users/Gfran/Desktop/SCV/docs/03-modelo-amenazas-y-seguridad-ofensiva.md)** | • Análisis STRIDE y perfiles de adversarios (externo, visitante pícaro, operador desleal, espía de sede).<br>• **8 Vectores de Ataque Críticos detallados:**<br>&nbsp;&nbsp;1. BOLA / IDOR y evasión de tenant vía headers o pool poisoning.<br>&nbsp;&nbsp;2. Race conditions (TOCTOU) en carnets físicos.<br>&nbsp;&nbsp;3. RCE y polyglot exploits en subida de fotografías.<br>&nbsp;&nbsp;4. Fraude de peaje, spam y DoS en WhatsApp API.<br>&nbsp;&nbsp;5. Falsificación y secuestro de JWT con rotación RTR.<br>&nbsp;&nbsp;6. Fuga de terminal y escape de modo kiosco en mostrador.<br>&nbsp;&nbsp;7. Borrado y manipulación de auditoría forense.<br>&nbsp;&nbsp;8. Protección de fugas de variables de sesión en pooling de DB.<br>• Estrategia criptográfica (AES-256-GCM, Argon2id, Ed25519) y pipelines DevSecOps. |
| **[04. Planificación del Proyecto y WBS de Tareas con Limitantes](file:///c:/Users/Gfran/Desktop/SCV/docs/04-planificacion-y-wbs-tasks.md)** | • Roadmap en 4 Fases (Fase 0 a Fase 4) con duración estimada de 14 a 16 semanas (MVP en 7-9 sem).<br>• **Matriz de Limitantes Críticas:** Conectividad deficiente en sedes, hardware heterogéneo, costos de Meta API, marco legal venezolano de biometría.<br>• WBS detallada con tareas (`TASK-001` a `TASK-403`) incluyendo entregables, restricciones específicas y Definición de Terminado (DoD). |
| **[05. Matriz de Trazabilidad y Criterios de Aceptación](file:///c:/Users/Gfran/Desktop/SCV/docs/05-matriz-trazabilidad-y-criterios-aceptacion.md)** | • 14 Criterios de Aceptación verificables (`CA-01` a `CA-14`) para homologación en producción.<br>• Matriz de trazabilidad bidireccional conectando Reglas de Negocio ↔ Requerimientos ↔ Amenazas ↔ Tareas WBS ↔ Casos de Aceptación.<br>• Quality Gates de promoción entre fases del ciclo de desarrollo. |
| **[07. Manual de Flujos Operativos y Arquitectura MVP](file:///c:/Users/Gfran/Desktop/SCV/docs/07-flujos-operativos-mvp.md)** | • Diagramas Mermaid actualizados de todos los flujos verificados en producción/MVP.<br>• Pre-Registro + Pase QR, Recepción (Check-In/Out, Vehículos, Conductores sin carnet, VIP), Garita Offline-First + Outbox.<br>• Libro de Novedades con Editor Enriquecido, inventario automático de carnets y validación QR Ed25519.<br>• Reportes Globales y por Sede, Paginación global, Páginas de error personalizadas (400/403/404/500) y branding **DarzKrow Tech**. |

---

## ⚡ Principios Rectores de Implementación

1. **Security by Design:** El aislamiento de datos de cada sede no depende únicamente del código de aplicación, sino de políticas RLS aplicadas por el kernel de PostgreSQL y criptografía en reposo/tránsito.
2. **Defensa en Profundidad:** Cada capa (Proxy Nginx, Middleware Django, Lógica de Dominio, Base de Datos PostgreSQL, Worker Rust) valida de forma autónoma la autorización, integridad y límites de tasa.
3. **Optimización de Mostrador:** El recepcionista debe completar el check-in en menos de 4 toques/clics con tiempos de respuesta de backend p95 < 1.5s, minimizando colas físicas.
4. **Resiliencia Operativa:** Si la conectividad externa o servicios de mensajería fallan, la operación física de recepción continúa sin interrupciones mediante colas locales y planes manuales según ISO 22301.
