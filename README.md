# 🏢 Sistema de Control y Gestión de Visitantes (SCGV)
### Plataforma Multi-Entidad con Aislamiento RLS, Captura Facial y Alertas WhatsApp
**Organización Piloto:** Hidroven  
**Versión:** 2.0 (Consolidado)  
**Marco Normativo:** Constitución VE (Art. 60) · Ley Especial contra Delitos Informáticos · ISO/IEC 27001 (A.7.2) · ISO/IEC 27701 · ISO 31000 · ISO 22301 · ISO/IEC 25010  

---

## 📌 Descripción General

El **SCGV** es una solución integral diseñada para gobernar el ciclo completo de visitas (pre-registro, check-in, captura de imagen facial, asignación de credenciales físicas, control vehicular, check-out y recuperación de carnets) en instituciones con múltiples sedes físicas geográficamente distribuidas.

La plataforma implementa un modelo jerárquico de tres niveles (**Organización → Sede → Departamento**) donde una única instancia centralizada atiende a toda la institución, garantizando el aislamiento estricto de datos entre sedes mediante **Defensa en Profundidad** (Middleware de aplicación + **PostgreSQL Row-Level Security**).

---

## ⚡ Características Principales

* **Aislamiento Multi-Tenant de Grado Bancario:** Cada consulta a base de datos se ejecuta bajo el contexto estricto de `X-Sede-Id`, respaldada por políticas RLS activas en el motor PostgreSQL que bloquean fugas de información inter-sede.
* **Captura Directa de Fotografía (Webcam y Tablet):** Integración nativa con `navigator.mediaDevices.getUserMedia` para capturar imágenes directamente desde **webcams USB en PC** o desde la **cámara integrada frontal/trasera de tablets**, con recorte y compresión a WebP (<75 KB) en el cliente antes de la subida.
* **Cifrado en Reposo AES-256-GCM:** Fotografías biométricas y datos sensibles almacenados fuera del webroot y cifrados con claves administradas.
* **Control Atómico de Carnets Físicos:** Prevención de condiciones de carrera (TOCTOU) mediante bloqueos pesimistas `SELECT FOR UPDATE` e índices únicos condicionales.
* **Automatización de Alertas en Rust:** Microservicio de alto rendimiento y bajo consumo en Rust (`tokio` + `redis-rs`) que detecta carnets no devueltos y despacha recordatorios oficiales por **Meta WhatsApp Cloud API** con reintentos exponenciales.
* **Auditoría Forense Inmutable:** Bitácora protegida a nivel de base de datos (`REVOKE UPDATE, DELETE`) que registra toda acción sobre datos personales.
* **Configuración Regional Oficial:**
  * **Zona Horaria:** `America/Caracas`.
  * **Formato de Hora:** **12 Horas con AM / PM** (`hh:mm A`).
  * **Idioma:** Español (`es-ve`).

---

## 🛠️ Stack Tecnológico

| Capa / Componente | Tecnología | Rol en la Plataforma |
| :--- | :--- | :--- |
| **Backend API** | Django 5 + Django REST Framework | Lógica de negocio, autenticación JWT, RBAC multi-sede y ORM. |
| **Frontend SPA** | React 18 + Vite + TypeScript | Interfaz táctil de recepción, modo kiosco, captura de cámara y paneles. |
| **Motor de Alertas** | Rust (Tokio runtime + reqwest) | Daemon asíncrono para consumo de colas Redis y despacho de WhatsApp. |
| **Persistencia Primaria** | PostgreSQL 16 | Base de datos relacional con Row-Level Security (RLS) habilitado. |
| **Caché y Colas** | Redis 7.2 | Colas prioritarias `ZSET`, caché por sede y revocación de JWT. |
| **Proxy Inverso** | Nginx 1.25 Alpine | Terminación TLS 1.3, compresión gzip, HSTS y Rate Limiting. |
| **Contenerización** | Docker Compose | Orquestación completa de 6 contenedores sin privilegios root. |

---

## 🚀 Inicio Rápido con Docker (Recomendado)

Toda la aplicación está 100% dockerizada y lista para arrancar sin instalar Python, Node ni Rust en el sistema anfitrión.

### 1. Clonar el repositorio y configurar variables de entorno
```bash
git clone <URL_DEL_REPOSITORIO>
cd SCV
cp .env.example .env
```
> Edita el archivo `.env` para asignar contraseñas seguras y llaves criptográficas.

### 2. Levantar el entorno de Producción / Staging
```bash
docker compose up -d --build
```

### 3. Levantar el entorno de Desarrollo (con Hot-Reload de React y Django)
```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build
```

* **Frontend Web:** [https://localhost](https://localhost) (o [http://localhost:5173](http://localhost:5173) en desarrollo)
* **Backend API Health:** [https://localhost/api/health/](https://localhost/api/health/)
* **Documentación Swagger / OpenAPI:** [https://localhost/api/docs/](https://localhost/api/docs/)

---

## 💻 Desarrollo Local (Sin Docker)

### Requisitos Previos
* Python 3.12+
* Node.js 20+ y npm
* Rust 1.78+ y Cargo
* PostgreSQL 16 y Redis 7

### Backend (Django)
```bash
# 1. Crear y activar entorno virtual
python -m venv .venv
# En Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# En Linux/macOS:
source .venv/bin/activate

# 2. Instalar dependencias
pip install -r backend/requirements.txt

# 3. Aplicar migraciones y verificar el sistema
python backend/manage.py migrate
python backend/manage.py check

# 4. Iniciar servidor de desarrollo
python backend/manage.py runserver 0.0.0.0:8000
```

### Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev
```

### Servicio de Alertas (Rust)
```bash
cd rust-alertas
cargo run
```

---

## 📂 Estructura del Proyecto

```text
SCV/
├── .env.example                  # Plantilla de configuración de entorno
├── .gitattributes               # Control estricto de saltos de línea (LF)
├── .gitignore                   # Exclusiones de Git (secretos, venv, node_modules)
├── docker-compose.yml           # Orquestación de contenedores para producción
├── docker-compose.dev.yml       # Overrides de desarrollo con Hot-Reload
├── pyrightconfig.json           # Configuración de tipado estricto Python / Django
├── README.md                    # Documento principal del repositorio
│
├── backend/                     # API Central Django REST Framework
│   ├── apps/
│   │   ├── core/                # Modelos base, RLS middleware, crypto AES-256
│   │   ├── tenants/             # Organización, Sedes, Departamentos, Usuarios JWT
│   │   ├── visitors/            # Ficha de Visitante global e historial de Visitas
│   │   ├── badges/              # Inventario y estados de carnets físicos
│   │   ├── parking/             # Registro y ocupación vehicular
│   │   ├── alerts/              # Alertas de WhatsApp programadas y estados
│   │   └── audit/               # Auditoría forense inmutable e incidentes
│   ├── config/                  # Settings (Caracas / 12h), URLs, WSGI, ASGI
│   ├── manage.py
│   └── requirements.txt
│
├── frontend/                    # Single Page Application (React 18 + TS + Vite)
│   ├── src/
│   │   ├── App.tsx              # Componente principal con reloj 12h Caracas
│   │   ├── main.tsx
│   │   └── index.css            # Estilos base con Tailwind CSS
│   ├── package.json
│   ├── tsconfig.json
│   └── vite.config.ts
│
├── rust-alertas/                # Microservicio Worker de Alertas (Tokio + Redis)
│   ├── src/
│   │   └── main.rs              # Daemon con backoff exponencial y multi-cuenta
│   ├── Cargo.toml
│   └── Cargo.lock
│
├── docker/                      # Configuraciones de empaquetado y proxy
│   ├── backend/                 # Dockerfile y entrypoint.sh con migraciones
│   ├── frontend/                # Dockerfile y nginx.conf para la SPA
│   ├── rust-alertas/            # Dockerfile multi-stage en Alpine
│   ├── nginx/                   # Proxy inverso Nginx con TLS 1.3 y HSTS
│   └── postgres/                # Script SQL de inicialización con RLS
│
└── docs/                        # Documentación Técnica Exhaustiva
    ├── README.md                # Índice maestro de documentación
    ├── 01-requerimientos-y-alcance.md
    ├── 02-diseno-tecnico-y-arquitectura.md
    ├── 03-modelo-amenazas-y-seguridad-ofensiva.md
    ├── 04-planificacion-y-wbs-tasks.md
    └── 05-matriz-trazabilidad-y-criterios-aceptacion.md
```

---

## 📚 Documentación Técnica Detallada

Para consultar las especificaciones completas de arquitectura, seguridad y planificación, visita la carpeta [`docs/`](docs/):

1. **[Especificación de Requerimientos y Alcance (SRS)](docs/01-requerimientos-y-alcance.md):** 56 Requerimientos Funcionales, 15 No Funcionales (ISO 25010), 20 Reglas de Negocio y Matriz de Roles RBAC.
2. **[Diseño Técnico y Arquitectura de Software](docs/02-diseno-tecnico-y-arquitectura.md):** Diagramas C4, aislamiento RLS en PostgreSQL, esquema DDL relacional, contratos de API REST y arquitectura de cámara.
3. **[Modelo de Amenazas y Seguridad Ofensiva ("Pensar como un Hacker")](docs/03-modelo-amenazas-y-seguridad-ofensiva.md):** Mitigación de BOLA/IDOR, Race conditions en carnets, protección anti-RCE en subida de imágenes, prevención de fraude en WhatsApp y auditoría inviolable.
4. **[Planificación del Proyecto y WBS de Tareas](docs/04-planificacion-y-wbs-tasks.md):** Roadmap de 4 fases (14-16 semanas), matriz de limitantes críticas y tareas detalladas (`TASK-001` a `TASK-403`) con Definiciones de Terminado (DoD).
5. **[Matriz de Trazabilidad y Criterios de Aceptación](docs/05-matriz-trazabilidad-y-criterios-aceptacion.md):** 14 Criterios de Aceptación cuantitativos y matriz bidireccional de cobertura.

---

## 🔒 Consideraciones de Seguridad (DevSecOps)

* **Sin Contenedores Root:** Todos los servicios Docker se ejecutan bajo cuentas no privilegiadas (`django:10001`, `rustworker:10002`, `nginx:101`).
* **Red Aislada:** Ni PostgreSQL ni Redis exponen puertos al exterior; la comunicación interna ocurre en la red bridge privada `scgv_internal`.
* **Cero Secretos en el Repositorio:** El archivo `.gitignore` prohíbe de forma estricta subir archivos `.env`, certificados TLS (`*.pem`, `*.key`) o bases de datos SQLite locales.

---

## 📄 Licencia y Derechos

Propiedad de **Hidroven (Casa Matriz del Sector Agua Potable y Saneamiento)**. Desarrollado con las mejores prácticas de seguridad, soberanía tecnológica y defensa en profundidad.
