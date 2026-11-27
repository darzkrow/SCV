# 📐 Plan Maestro de Desarrollo Frontend — SCGV (Metodología ABC)

**Sistema:** Control y Gestión de Visitantes (SCGV)  
**Alcance exclusivo:** Directorio `/frontend` (React 18 + Vite + TypeScript + Tailwind CSS + Zustand)  
**Clasificación:** Guía de Ejecución y Arquitectura de Frontend  
**Fecha:** 2026-11-27  

---

## 1. Principios Rectores y Seguridad de Tokens

Para garantizar un desarrollo ágil y seguro sin comprometer credenciales ni exponer información confidencial:

### 1.1. Seguridad de Tokens (Zero-Leak Policy)
1. **Acceso al Token en Memoria (In-Memory Access Token):**  
   - El `access_token` de corta duración **nunca** se almacena en `localStorage` o `sessionStorage` para mitigar ataques XSS (Cross-Site Scripting).  
   - Se mantiene exclusivamente en el estado volátil de Zustand o variable de módulo de Axios.
2. **Rotación Silenciosa (Silent Refresh):**  
   - Al expirar el `access_token` (401), el interceptor de Axios pausa la cola de peticiones y solicita automáticamente un nuevo par de tokens a `/api/auth/refresh/`.  
   - Si el refresh falla, se limpian las credenciales de memoria y se redirige a `/login`.
3. **Variables de Entorno (`.env`):**  
   - Solo se exponen variables con prefijo `VITE_` estrictamente públicas (ej. `VITE_API_BASE_URL`).  
   - **Ningún API key privada, HMAC key o secreto de backend debe existir en el frontend**.
4. **Sanitización contra Inyecciones:**  
   - Todo input de usuario se escapa antes de renderizarse.  
   - Prohibido el uso de `dangerouslySetInnerHTML`.

---

## 2. Estructura de Directorios Modular

Se adopta una arquitectura orientada a características (*Feature-Driven*) con un núcleo común (*UI Kit*):

```
frontend/src/
├── api/                     # Configuración de Axios, interceptores y endpoints
│   ├── client.ts            # Instancia Axios con interceptores de seguridad
│   └── endpoints/           # Definición tipada de rutas de API
├── assets/                  # Logos e imágenes estáticas
├── components/              # Componentes visuales organizados por nivel
│   ├── ui/                  # Componentes base atómicos (Button, Input, Card, Badge, Modal)
│   ├── layout/              # Estructura visual global (AppHeader, Sidebar, AppLayout)
│   └── feedback/            # Alertas, modales de confirmación, spinners
├── context/                 # Contextos de React (ThemeContext, etc.)
├── features/                # Módulos funcionales de negocio
│   ├── auth/                # Login, selección de sede, guardias de ruta
│   ├── reception/           # Check-in, check-out, cámara web, captura DNI
│   ├── visitors/            # Fichas de visitantes, búsqueda
│   ├── badges/              # Inventario y entrega de carnets
│   ├── parking/             # Croquis vehicular y asignación de puestos
│   ├── novedades/           # Libro digital de novedades del vigilante
│   └── reports/             # Dashboard operativo y KPIs
├── hooks/                   # Hooks personalizados reutilizables
├── stores/                  # Estado global con Zustand (auth, sede activa, tema)
├── types/                   # Definición de interfaces TypeScript globales
└── utils/                   # Formateadores de fecha, moneda, validadores
```

---

## 3. Plan Paso a Paso por Fases (El "ABC" del Frontend)

Cada paso es atómico, comprobable e independiente.

---

### 🟢 FASE A: Cimientos, Tipado y Capa HTTP Segura

*Objetivo:* Configurar la comunicación con el backend sin almacenar tokens en discos o storages inseguros.

- [ ] **Paso A.1: Tipado Global (`src/types/index.ts`)**
  - Definir interfaces de usuario: `Usuario`, `RolGlobal`, `Sede`, `Visita`, `Carnet`.
  - Definir respuestas estándar de la API (`ApiResponse<T>`, `ApiError`).
- [ ] **Paso A.2: Cliente Axios Seguro (`src/api/client.ts`)**
  - Instanciar Axios con timeout de 10s y baseURL dinámico.
  - Implementar interceptor de petición: inyectar `Authorization: Bearer <token>` (desde la memoria de Zustand) y cabecera `X-Sede-Id: <uuid>`.
  - Implementar interceptor de respuesta: captura de errores 401 para reintento automático mediante `/api/auth/refresh/`.
- [ ] **Paso A.3: Store de Autenticación en Memoria (`src/stores/authStore.ts`)**
  - Estado Zustand para: `accessToken`, `user`, `sedesAutorizadas`, `sedeActiva`.
  - Acciones: `setTokens(access, refresh)`, `clearAuth()`, `setSedeActiva(sede)`.

---

### 🟢 FASE B: Design Tokens y Sistema de Temas Personalizable

*Objetivo:* Eliminar estilos y colores hardcodeados para permitir personalización por sede.

- [ ] **Paso B.1: Tokens de Diseño y Variables CSS (`src/index.css`)**
  - Declarar las variables CSS en `:root`: `--color-primary`, `--color-primary-dark`, `--color-surface`, etc.
  - Configurar `tailwind.config.js` para consumir `var(--color-primary)`.
- [ ] **Paso B.2: Motor de Aplicación de Tema (`src/stores/themeStore.ts`)**
  - Cargar valores por defecto institucionales.
  - Función `applyTheme(tokens)` que inyecta variables dinámicamente en el DOM sin recargar la aplicación.

---

### 🟢 FASE C: Componentes UI Atómicos (UI Kit)

*Objetivo:* Construir bloques visuales consistentes, accesibles y testeados.

- [ ] **Paso C.1: Botón (`src/components/ui/Button.tsx`)**
  - Variantes: `primary`, `secondary`, `danger`, `ghost`, `outline`.
  - Estados: `loading` con spinner, `disabled`.
- [ ] **Paso C.2: Inputs y Selects (`src/components/ui/Input.tsx`, `Select.tsx`)**
  - Soporte para etiquetas accesibles, mensajes de error y estilos de foco visibles.
- [ ] **Paso C.3: Tarjetas y Badges (`src/components/ui/Card.tsx`, `Badge.tsx`)**
  - Contenedores limpios con borde sutil y etiquetas de estado (Activo, Retenido, Alerta).
- [ ] **Paso C.4: Modal y Diálogo (`src/components/ui/Modal.tsx`)**
  - Ventana modal con bloqueo de scroll, cierre con tecla ESC y foco accesible.

---

### 🟢 FASE D: Layout Principal y Navegación

*Objetivo:* Proveer el marco estructural en el cual conviven todas las pantallas operativas.

- [ ] **Paso D.1: Barra Superior (`src/components/layout/AppHeader.tsx`)**
  - Mostrar logo dinámico, selector de sede activa, reloj oficial (zona Caracas) y menú de usuario.
- [ ] **Paso D.2: Barra Lateral (`src/components/layout/Sidebar.tsx`)**
  - Menú de navegación que muestra opciones según el rol del usuario (`recepcion`, `seguridad`, `admin_sede`, `super_admin`).
- [ ] **Paso D.3: Layout Envolvente (`src/components/layout/AppLayout.tsx`)**
  - Conectar Header + Sidebar + Contenedor dinámico de rutas hijas (`<Outlet />`).

---

### 🟢 FASE E: Módulo de Acceso y Sesión (Auth)

*Objetivo:* Permitir el ingreso seguro y la selección de la sede de trabajo.

- [ ] **Paso E.1: Pantalla de Login (`src/features/auth/LoginPage.tsx`)**
  - Formulario de credenciales (usuario/contraseña).
  - Manejo de estados de error (credenciales inválidas, cuenta bloqueada).
- [ ] **Paso E.2: Selector de Sede (`src/features/auth/SedeSelectorModal.tsx`)**
  - Si el usuario tiene acceso a más de una sede, permitir seleccionarla antes de entrar al panel.
- [ ] **Paso E.3: Guardias de Rutas (`src/features/auth/ProtectedRoute.tsx`)**
  - Redirigir a `/login` si no hay sesión activa.
  - Bloquear vistas si el rol actual no cuenta con privilegios suficientes.

---

### 🟢 FASE F: Módulo de Recepción (Check-in & Visitantes)

*Objetivo:* Agilizar el ingreso peatonal y vehicular en garitas y escritorios.

- [ ] **Paso F.1: Panel Principal de Recepción (`src/features/reception/ReceptionDashboard.tsx`)**
  - Buscador predictivo por DNI o Código de Visita (`VIS-XXXX`).
  - Tarjetas rápidas con visitas agendadas para el día.
- [ ] **Paso F.2: Captura Fotográfica (`src/features/reception/WebcamCapture.tsx`)**
  - Conexión a cámara web mediante `getUserMedia`.
  - Selector entre cámara frontal y trasera en tablets.
  - Recorte y compresión en cliente a formato WebP (<75 KB).
- [ ] **Paso F.3: Asignación de Carnet y Check-in Completo**
  - Selección de credencial disponible en lista desplegable.
  - Registro de acompañantes y destino.

---

### 🟢 FASE G: Control de Carnets e Inventario

*Objetivo:* Control visual de carnets físicos disponibles y extraviados.

- [ ] **Paso G.1: Vista de Inventario (`src/features/badges/BadgesInventoryPage.tsx`)**
  - Tabla interactiva con filtro por estado: `DISPONIBLE`, `ASIGNADO`, `RETENIDO`.
- [ ] **Paso G.2: Registro de Lotes**
  - Formulario para dar de alta secuencias de carnets nuevos (ej. `CEN-001` a `CEN-050`).

---

### 🟢 FASE H: Acceso Vehicular y Croquis de Estacionamiento

*Objetivo:* Visualizar y reservar puestos de estacionamiento.

- [ ] **Paso H.1: Vista de Vehículos en Sitio (`src/features/parking/ParkingLivePage.tsx`)**
  - Monitoreo en tiempo real de vehículos dentro de las instalaciones.
- [ ] **Paso H.2: Croquis SVG Interactivo (`src/features/parking/CroquisEstacionamiento.tsx`)**
  - Representación visual SVG con puestos coloreados según estado (Verde = Libre, Rojo = Ocupado, Amarillo = Reservado).
  - Selección de puesto con un click durante el check-in.

---

### 🟢 FASE I: Libro Digital de Novedades del Personal de Seguridad

*Objetivo:* Digitalizar los reportes diarios de vigilancia con trazabilidad.

- [ ] **Paso I.1: Bitácora del Turno (`src/features/novedades/LibroNovedadesPage.tsx`)**
  - Lista cronológica del turno activo.
- [ ] **Paso I.2: Formulario de Nueva Novedad (`src/features/novedades/NuevaNovedadModal.tsx`)**
  - Registro inmediato con selector de severidad (Info, Leve, Moderado, Crítico).
  - Cierre y firma del turno por el supervisor.

---

### 🟢 FASE J: Métricas y Dashboard Operativo

*Objetivo:* Resumen gerencial en tiempo real.

- [ ] **Paso J.1: Dashboard Principal (`src/features/reports/DashboardPage.tsx`)**
  - Tarjetas métricas de visitas activas, vehículos y carnets en uso.
  - Gráficos claros de flujo por hora.

---

## 4. Medidas de Protección y Buenas Prácticas Técnicas

| Aspecto | Regla Obligatoria |
|---|---|
| **Almacenamiento de Tokens** | Solo en memoria (Zustand). Jamás en `localStorage` ni en cookies sin bandera `HttpOnly`. |
| **Cabeceras de Red** | Todo request a `/api/sedes/...` debe contener `X-Sede-Id` y `X-Request-Id`. |
| **Gestión de Errores** | Los mensajes de error de la API se normalizan; nunca se expone un trace de backend al usuario. |
| **Rendimiento** | Código dividido mediante carga diferida (`React.lazy` y `Suspense`) por cada ruta principal. |
| **Limpieza de Código** | Cero estilos inline con valores arbitrarios; uso consistente de tokens semánticos de Tailwind. |

---

*Este plan establece la ruta de implementación estricta para el frontend sin modificar el backend.*
