# 🛡️ Dossier de Presentación Ejecutiva — SCGV
## Sistema de Control y Gestión de Visitantes, Seguridad Perimetral y Activos Físicos

**Organización Piloto:** Hidroven  
**Versión de Presentación:** 2.0 Enterprise  
**Clasificación:** Confidencial / Material de Presentación y Pitch  
**Fecha:** Noviembre 2026  

---

## 1. Resumen Ejecutivo (El Pitch)

> **"El SCGV transforma el control de acceso tradicional y los libros físicos de vigilancia en un ecosistema digital de alta seguridad, inmutable, auditable y con validez legal probatoria, diseñado para infraestructuras críticas y organizaciones multi-sede."**

### El Problema en las Instalaciones Actuales:
- **Pérdida de trazabilidad:** Libros de novedades de papel que pueden ser adulterados, extraviados o destruidos sin dejar rastro forense.
- **Vulnerabilidad en accesos:** Sin verificación fotográfica instantánea ni control de retención de credenciales físicas (carnets).
- **Descontrol vehicular:** Plazas de estacionamiento asignadas a ciegas, sin croquis en tiempo real ni registro de permanencia.
- **Aislamiento de sedes:** Imposibilidad de que la directiva central supervise en tiempo real el estado de seguridad de múltiples plantas y edificios regionales.

### La Solución SCGV:
1. **Identidad Ciudadana Unificada:** Validación de DNI, registro con captura fotográfica en cliente cifrada en reposo (AES-256-GCM) y consentimiento legal explícito.
2. **Ciclo de Vida de Credenciales Físicas:** Control estricto de inventario por sede con alertas automáticas vía WhatsApp (motor autónomo en Rust) cuando un carnet no es devuelto.
3. **Croquis de Estacionamiento en Tiempo Real:** Mapa interactivo SVG para asignación atómica sin colisiones y control de vehículos en instalaciones.
4. **Libro Digital de Novedades (Inmutabilidad Criptográfica):** Sustituto legal del libro de folios manuscrito, con sellado tipo Merkle-tree (SHA-256 + HMAC) y código QR para validación forense offline según la Ley de Mensajes de Datos y Firmas Electrónicas (LMDFE).
5. **Arquitectura Multi-Tenant Aislada:** Row-Level Security (RLS) nativo en PostgreSQL para garantizar que cada sede opere como una caja fuerte estanca sin fuga de información cruzada.

---

## 2. Prompts Profesionales para Generación de Imágenes (AI Image Generation)

Utilice estos prompts en **Midjourney v6**, **DALL-E 3**, **Flux.1** o **Stable Diffusion XL** para generar renders fotográficos de nivel publicitario y maquetas corporativas:

---

### 📷 Prompt 1: Hero Shot — Centro de Comando y Recepción Tecnológica
> **Prompt (Inglés):**  
> `A cinematic, ultra-detailed wide photograph of a modern high-security reception and monitoring desk in an enterprise government facility. On the sleek clean desk: a high-end bezel-less 4K monitor displaying the "SCGV" visitor security dashboard with a dark-blue and slate enterprise interface, showing visitor photos, real-time access charts, and a glowing green/red parking spot grid. Next to it, an executive tablet showing a digital visitor badge. In the background, modern glass walls, subtle LED ambient lighting in corporate deep blue, a professional security officer in clean uniform standing calmly. Shot on 35mm lens, f/2.8, hyperrealistic, 8k resolution, product architectural photography --ar 16:9 --style raw --v 6.0`  
>  
> **Traducción:** Vista cinematográfica gran angular de un mostrador moderno de seguridad y recepción en una sede corporativa gubernamental con interfaz SCGV en pantalla.

---

### 📷 Prompt 2: Módulo de Recepción, Kiosco y Fotografía Facial
> **Prompt (Inglés):**  
> `A sleek, professional close-up product shot of a touchscreen security tablet mounted on a modern brushed aluminum desk stand at a corporate check-in counter. On the tablet screen, the SCGV reception interface is visible: live camera preview capturing a visitor's portrait photo, DNI verification field with green validated checkmark, and physical badge assignment dropdown. Next to the tablet sits an RFID physical visitor badge on a blue lanyard. Shallow depth of field, soft natural office morning lighting, crisp UI typography, UI/UX Behance showcase style, 8k, photorealistic --ar 16:9 --v 6.0`  
>  
> **Traducción:** Primer plano elegante de tablet de recepción con captura fotográfica facial de visitante y credencial física.

---

### 📷 Prompt 3: Croquis Interactivo de Estacionamiento y Control Vehicular
> **Prompt (Inglés):**  
> `An isometric 3D high-tech visualization of an enterprise building parking lot management system on a curved modern desktop monitor. The screen displays an interactive vector blueprint/schematic of parking zones (Zone A, VIP, Maintenance) with parking bays color-coded in vivid emerald green (available), crimson red (occupied with license plate tags), and amber yellow (reserved). Floating minimalist UI cards show vehicle details, dwell time counters, and security alerts. Clean dark UI with blue accents, Unreal Engine 5 tech presentation aesthetic, sharp details, octane render style --ar 16:9 --v 6.0`  
>  
> **Traducción:** Render isométrico 3D del croquis interactivo de estacionamiento con puestos en verde, rojo y amarillo.

---

### 📷 Prompt 4: Libro Digital de Novedades y Sello Criptográfico QR
> **Prompt (Inglés):**  
> `Editorial lifestyle macro photograph of a security guard supervisor's desk in a security control booth. On an iPad Pro screen: a crisp digital official security logbook ("Libro de Novedades") document with chronological incident entries, severity badges (Info, Critical in red), supervisor digital seal, and a sharp scannable QR verification code at the bottom. Next to the screen is an official printed paper document matching the screen with the exact same QR code, showing digital-to-physical traceability. Professional warm lighting, cinematic depth of field, 8k --ar 16:9 --v 6.0`  
>  
> **Traducción:** Foto editorial de tablet con el Libro de Novedades digital inmutable y documento físico impreso con código QR de verificación.

---

### 📷 Prompt 5: Dashboard Ejecutivo Multi-Sede y Métricas Gerenciales
> **Prompt (Inglés):**  
> `Executive boardroom presentation mockup: an ultra-wide curved OLED display mounted on a wooden corporate wall showing the SCGV Enterprise Executive Analytics Dashboard. The screen features a map of regional facilities, visitor flow hourly bar charts, visitor status donut charts, active physical badge alerts, and security compliance KPIs. In the foreground, a dark mahogany conference table with soft ambient reflections. Elegant, minimalist, McKinsey/Gartner executive report style, hyper-detailed, 8k --ar 16:9 --v 6.0`  
>  
> **Traducción:** Pantalla de sala de juntas ejecutiva mostrando el dashboard multi-sede con mapas de calor y analítica corporativa.

---

## 3. Mockup Interactivo de Demostración de Uso (Paso a Paso)

Este flujo simula el recorrido operativo completo que puede presentarse a clientes o evaluadores:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                       FLUJO OPERATIVO MAESTRO SCGV                          │
└─────────────────────────────────────────────────────────────────────────────┘
      │
      ▼
┌───────────────┐     1. Autenticación y Sede Activa
│   Paso 1      │  ──► Guardia/Recepcionista ingresa credenciales.
│     LOGIN     │      El sistema carga la sede asignada (ej. CEN - Central).
└───────┬───────┘      Tokens de acceso protegidos en memoria (Zero-Leak).
        │
        ▼
┌───────────────┐     2. Búsqueda y Validación de Visita
│   Paso 2      │  ──► Ingreso de DNI (V-18.452.981) o escaneo de código VIS-8K2A.
│  RECEPCIÓN    │      Captura de foto facial en cliente (<75 KB cifrado AES-256).
└───────┬───────┘      Confirmación del anfitrión y departamento destino.
        │
        ▼
┌───────────────┐     3. Asignación de Carnet Físico
│   Paso 3      │  ──► Entrega de credencial física correlativa (ej. CEN-014).
│   CARNETS     │      Bloqueo atómico: el carnet pasa a estado ASIGNADO.
└───────┬───────┘      Si no se devuelve al salir, se activan alertas automáticas.
        │
        ▼
┌───────────────┐     4. Asignación Vehicular en Croquis Interactivo
│   Paso 4      │  ──► Recepcionista abre el mapa interactivo SVG del estacionamiento.
│   PARKING     │      Hace click en el Puesto A-04 (Verde/Libre).
└───────┬───────┘      Puesto cambia a Rojo (Ocupado con placa y hora de ingreso).
        │
        ▼
┌───────────────┐     5. Registro en el Libro Digital de Novedades
│   Paso 5      │  ──► En cualquier evento (ej. ingreso fuera de hora o incidente),
│   NOVEDADES   │      el guardia asienta la entrada: Tipo, Severidad, Descripción.
└───────┬───────┘      Timestamp inmutable del servidor + Hash SHA-256 acumulado.
        │
        ▼
┌───────────────┐     6. Cierre de Turno y Salida (Check-out)
│   Paso 6      │  ──► En check-out: devolución confirmada del carnet (pasa a LIBRE),
│   CHECK-OUT   │      liberación del puesto vehicular en el croquis (pasa a Verde).
└───────────────┘      Supervisor sella el folio del turno y genera el PDF con QR legal.
```

---

## 4. Matriz de Cumplimiento Normativo y Legal

| Norma / Ley | Exigencia | Cómo lo Resuelve el SCGV |
|---|---|---|
| **LMDFE (Venezuela, Art. 16)** | Valor probatorio equivalente al documento manuscrito si se garantiza la integridad. | Hash acumulado SHA-256 tipo Merkle, firma HMAC con clave de entorno y verificación pública QR offline. |
| **ISO/IEC 27001:2022 (A.8.15)** | Registro inmutable de eventos de seguridad (Logging). | Tabla de auditoría protegida contra UPDATE/DELETE, registro de autoría, IP y correlation ID. |
| **ISO/IEC 27001:2022 (A.8.17)** | Sincronización precisa de relojes en logs. | Timestamp asignado exclusivamente por el servidor mediante NTP, sin confiar en el reloj del cliente. |
| **CRBV Art. 60** | Protección al honor, privacidad y datos personales. | Registro explícito de consentimiento informado de datos con IP y timestamp; purga programada a los 365 días. |
| **COVENIN Seguridad Física** | Protocolo de control de acceso e inspección de instalaciones críticas. | Libro digital de novedades por turno con folio correlativo único por sede e inspección de estacionamiento. |

---

## 5. Arquitectura Técnica de Respaldo

```mermaid
graph TB
    subgraph Frontend["Frontend SPA (React 18 + Vite + Tailwind)"]
        UI_Login["Pantalla Login (Auth en Memoria)"]
        UI_Dash["Dashboard Multi-Métrica"]
        UI_Recep["Recepción & Webcam WebP"]
        UI_Park["Croquis SVG de Estacionamiento"]
        UI_Nov["Libro de Novedades & QR"]
    end

    subgraph Perimetro["Seguridad Perimetral"]
        NginxProxy["Nginx TLS 1.3 / HSTS / Rate Limit"]
    end

    subgraph BackendCore["Backend Django 5 REST"]
        API_Tenants["Multi-Tenant RLS Manager"]
        API_Visitors["Motor de Visitantes & Cifrado AES-256"]
        API_Badges["Inventario & Colisiones de Carnets"]
        API_Parking["Asignación Atómica de Puestos"]
        API_Novedades["Cripto-Integridad Merkle / HMAC"]
        API_Audit["Bitácora Inmutable de Auditoría"]
    end

    subgraph WorkerRust["Microservicio Autónomo (Rust + Tokio)"]
        RustEngine["Motor de Alertas WhatsApp / Circuit Breaker"]
    end

    subgraph Persistencia["Almacenamiento de Alta Seguridad"]
        PostgresDB[("PostgreSQL 16\nRow-Level Security (RLS)")]
        RedisQueue[("Redis 7.2\nZSET Queues & Cache")]
        EncryptedStore[("Almacén Cifrado\nFotos AES-256-GCM")]
    end

    Frontend -->|HTTPS| NginxProxy
    NginxProxy --> BackendCore
    BackendCore --> PostgresDB
    BackendCore --> RedisQueue
    BackendCore --> EncryptedStore
    RustEngine --> RedisQueue
    RustEngine --> BackendCore
```

---

*Este documento constituye la base formal para presentaciones corporativas, licitaciones y auditorías de certificación del SCGV.*
