# 📱 Plan Maestro PWA & Arquitectura Offline-First (Local-First)
## Eliminación de la Necesidad de App Móvil Nativa en el SCGV

**Sistema:** Control y Gestión de Visitantes (SCGV)  
**Alcance:** Frontend Web/Mobile Unificado (`/frontend`)  
**Tecnología Base:** React 18 + Vite + `vite-plugin-pwa` + Workbox + IndexedDB (`idb`/Dexie)  
**Clasificación:** Estratégico — Arquitectura de Frontend y Operación en Campo  
**Fecha:** Noviembre 2026  

---

## 1. Justificación y Propuesta de Valor

### ¿Por qué una PWA Local-First en lugar de una App Móvil Nativa?

Desarrollar y mantener aplicaciones nativas separadas (Flutter, React Native o Kotlin/Swift) para garitas y vigilantes introduce:
- **Sobrecosto de desarrollo:** Doble o triple base de código para mantener.
- **Fricción de despliegue:** Necesidad de compilar APKs, firmar certificados, distribuirlos manualmente en cada teléfono o pagar cuentas de desarrollador en Google Play / App Store.
- **Incompatibilidad de hardware:** Las apps móviles no resuelven la computadora de escritorio de la garita principal; una PWA resuelve **PC, laptops, tablets y teléfonos móviles con exactamente el mismo código**.

### El Compromiso de la PWA del SCGV:
1. **Un solo código fuente:** La misma aplicación React 18 que corre en el navegador de la PC se instala como aplicación de escritorio en Windows/Linux y como aplicación móvil en tablets Android o iPhones.
2. **Instalación en 1 click:** El vigilante o recepcionista presiona *"Instalar SCGV"* en la barra del navegador y la app queda en el escritorio o en la pantalla de inicio del teléfono con su propio icono, pantalla completa y sin barra de direcciones.
3. **Operación 100% desconectada (Modo Avión / Sin Internet):** Si se corta la fibra óptica, falla el módem o la planta queda sin red por horas, el personal continúa registrando visitantes, tomando fotos y asentando novedades sin interrupciones.

---

## 2. Arquitectura Técnica Offline-First

```
┌──────────────────────────────────────────────────────────────────────────────────┐
│                         DISPOSITIVO (PC / TABLET / SMARTPHONE)                   │
│                                                                                  │
│   ┌──────────────────────────────────────────────────────────────────────────┐   │
│   │                         INTERFAZ REACT (SPA)                             │   │
│   │         UI Kit · Formularios · Cámara Web · Croquis · Novedades          │   │
│   └────────────────────────────────────┬─────────────────────────────────────┘   │
│                                        │                                         │
│                                        ▼                                         │
│   ┌──────────────────────────────────────────────────────────────────────────┐   │
│   │                      CAPA DE ABSTRACCIÓN DE DATOS                        │   │
│   │                    (Repository Pattern / Local-First)                    │   │
│   │                                                                          │   │
│   │   1. ¿Hay red?                                                           │   │
│   │      ├── SÍ  ──► Guarda en IndexedDB + Envía inmediatamente al Backend   │   │
│   │      └── NO  ──► Guarda en IndexedDB + Agrega a la Cola "Outbox"         │   │
│   └───────────────────┬──────────────────────────────────┬───────────────────┘   │
│                       │                                  │                       │
│                       ▼                                  ▼                       │
│   ┌──────────────────────────────┐    ┌──────────────────────────────────────┐   │
│   │        SERVICE WORKER        │    │         INDEXEDDB (Local DB)         │   │
│   │      (Workbox / Caching)     │    │                                      │   │
│   │  • Cachea HTML, CSS, JS      │    │  • tabla: visitas_locales            │   │
│   │  • Cachea fuentes y logos    │    │  • tabla: novedades_locales          │   │
│   │  • Intercepta peticiones     │    │  • tabla: carnets_inventario         │   │
│   │  • Background Sync Manager   │    │  • tabla: sync_outbox (cola envíos)  │   │
│   └──────────────────────────────┘    └──────────────────┬───────────────────┘   │
└──────────────────────────────────────────────────────────┼───────────────────────┘
                                                           │
                                             (Al restaurar conectividad)
                                                           │
                                                           ▼
                                            POST /api/sedes/{id}/sync/batch/
                                               [BACKEND CENTRAL DJANGO]
```

---

## 3. Componentes del Ecosistema PWA

### 3.1. Web App Manifest (`manifest.webmanifest`)
Permite que el navegador reconozca el SCGV como una aplicación instalable nativa:

```json
{
  "name": "Sistema de Control y Gestión de Visitantes",
  "short_name": "SCGV",
  "description": "Control de acceso perimetral, visitantes y libro de novedades",
  "start_url": "/dashboard",
  "display": "standalone",
  "background_color": "#0f172a",
  "theme_color": "#1e3a8a",
  "orientation": "any",
  "icons": [
    {
      "src": "/icons/icon-192x192.png",
      "sizes": "192x192",
      "type": "image/png"
    },
    {
      "src": "/icons/icon-512x512.png",
      "sizes": "512x512",
      "type": "image/png",
      "purpose": "any maskable"
    }
  ]
}
```

### 3.2. Estrategias de Caché con Service Worker (Workbox)

| Tipo de Recurso | Estrategia de Caché | Justificación |
|---|---|---|
| **Código del Frontend (HTML/JS/CSS)** | `StaleWhileRevalidate` | Carga instantánea desde el disco local; se actualiza en segundo plano cuando hay versión nueva. |
| **Fuentes e Iconos estáticos** | `CacheFirst` (TTL: 1 año) | Recursos inmutables; cero consumo de ancho de banda. |
| **Fotos de Visitantes** | `CacheFirst` (almacenadas cifradas) | Evita descargar la misma foto repetidas veces. |
| **Peticiones de Lectura a API** | `NetworkFirst` con fallback a IndexedDB | Si hay red, trae el dato fresco; si no hay red, lee la copia local. |
| **Peticiones de Escritura (POST/PUT)** | `NetworkOnly` interceptado por la Cola Outbox | Las mutaciones nunca fallan por red: se guardan en el Outbox local. |

### 3.3. Base de Datos Local en el Navegador (IndexedDB)

Utilizando la librería ligera `idb` (o `Dexie.js`, ~15 KB), se crea la base de datos `scgv_local_db`:

```typescript
// Estructura de tablas locales en la garita:
interface SCGVDatabase {
  // Visitas registradas localmente pendientes de sync
  visitas: {
    id: string; // UUID v4 generado en cliente
    visitante_dni: string;
    visitante_nombre: string;
    foto_blob?: Blob;
    carnet_numero: string;
    puesto_codigo?: string;
    hora_entrada: string;
    sync_status: 'PENDIENTE' | 'SINCRONIZADO' | 'ERROR';
  };

  // Novedades asentadas durante el turno
  novedades: {
    id: string;
    turno_id: string;
    tipo: string;
    severidad: string;
    descripcion: string;
    created_at: string;
    entry_hash: string;
    sync_status: 'PENDIENTE' | 'SINCRONIZADO';
  };

  // Catálogos precargados para uso offline
  catalogo_departamentos: { id: string; nombre: string; codigo: string };
  catalogo_carnets: { id: string; numero: string; estado: string };
  puestos_estacionamiento: { id: string; codigo: string; estado: string };

  // Cola de sincronización (Outbox)
  outbox: {
    id: string;
    endpoint: string;
    method: 'POST' | 'PUT' | 'PATCH';
    payload: any;
    timestamp: number;
    intentos: number;
  };
}
```

---

## 4. El Patrón "Outbox" y Sincronización sin Conflictos

### ¿Cómo registrar visitas sin colisiones cuando no hay internet?

1. **Generación de IDs en el Cliente:**
   - Como la base de datos de Django usa `UUIDField(primary_key=True)`, el navegador genera el ID usando `crypto.randomUUID()`.
   - **No hay riesgo de colisión de ID:** Dos garitas sin conexión pueden registrar 1,000 visitas al mismo tiempo y ninguno de los identificadores chocará jamás.

2. **Inventario de Carnets Pre-Particionado:**
   - La garita física ya posee un lote físico tangible (ej. carnets del 1 al 50).
   - No requiere consultar a un servidor para saber si el carnet que el vigilante tiene en la mano física existe.

3. **Flujo de la Cola de Sincronización:**
   ```
   1. Usuario presiona "Confirmar Entrada" (Sin Internet)
      ↓
   2. Frontend guarda la visita en IndexedDB (tabla visitas)
      ↓
   3. Frontend guarda la acción en la tabla 'outbox' con timestamp
      ↓
   4. UI muestra badge: "Guardado localmente · 1 pendiente de sync"
      ↓
   5. Hook 'useNetworkStatus' detecta evento window.addEventListener('online')
      ↓
   6. Worker procesa la cola FIFO: envía registros por lote al backend
      ↓
   7. Backend responde 200 OK: se marca sync_status = 'SINCRONIZADO'
   ```

---

## 5. Experiencia Adaptativa en Tablets y Teléfonos

Para que el personal de seguridad use tablets o smartphones con comodidad física:

### 5.1. Ergonomía Táctil (Touch Targets)
- Todos los botones principales tienen un alto mínimo de **48px** (estándar de accesibilidad táctil para dedos con guantes o en exteriores).
- Campos de texto amplios con teclado numérico automático (`inputMode="numeric"`) al teclear cédula/DNI.
- Sin menús desplegables diminutos: selección por tarjetas táctiles con iconos grandes.

### 5.2. Selector Dinámico de Cámara (Frontal / Trasera)
En tablets o teléfonos, el vigilante necesita alternar cámaras según el caso:
- **Cámara trasera (`environment`):** Para fotografiar el carnet de identidad o la placa del vehículo.
- **Cámara frontal (`user`):** Si la tablet está fija en un soporte apuntando al visitante para su foto facial.
- Implementado mediante `navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } })`.

### 5.3. Modo de Pantalla Completa y Bloqueo de Rotación
Al instalar la PWA en una tablet de mostrador, opera en modo quiosco (`display: standalone`) ocultando la barra de navegación del sistema operativo para evitar que el operador salga accidentalmente de la aplicación.

---

## 6. Plan de Implementación Modular de la PWA (4 Pasos Simples)

Siguiendo la metodología ordenada del proyecto, la conversión a PWA se ejecuta en 4 pasos atómicos dentro del frontend:

---

### 🟢 PASO PWA-1: Configuración del Plugin Vite y Manifiesto
- [ ] Instalar dependencia de desarrollo: `npm i -D vite-plugin-pwa`.
- [ ] Configurar `vite.config.ts` agregando `VitePWA()` con registro automático de Service Worker.
- [ ] Generar iconos institucionales (`pwa-192x192.png`, `pwa-512x512.png`).
- [ ] Crear el archivo `src/registerServiceWorker.ts`.

---

### 🟢 PASO PWA-2: Base de Datos Local IndexedDB
- [ ] Instalar librería ligera: `npm i idb`.
- [ ] Crear el módulo de persistencia local: `src/lib/db.ts` inicializando las tiendas `visitas`, `novedades`, `carnets` y `outbox`.
- [ ] Crear repositorios locales: `visitaRepository.ts` y `novedadRepository.ts` que guardan y consultan en IndexedDB.

---

### 🟢 PASO PWA-3: Monitor de Red y Sincronizador Automático (Outbox)
- [ ] Crear hook `src/hooks/useNetworkStatus.ts` que expone `{ isOnline, pendingSyncCount }`.
- [ ] Crear servicio de fondo `src/services/syncService.ts`:
  - Lee los elementos de la tabla `outbox`.
  - Intenta despacharlos secuencialmente a la API con Axios.
  - Elimina de la cola los elementos despachados con éxito.
- [ ] Agregar el indicador visual en el `AppHeader`:
  - 🟢 *Conectado a Servidor*
  - 🟡 *Modo Local (X pendientes)*
  - 🔴 *Sin Conexión (Operando Local)*

---

### 🟢 PASO PWA-4: Optimización Táctil y Cámara Adaptativa
- [ ] Ajustar el componente `WebcamCapture.tsx` para admitir botón de conmutación de cámara (Frontal / Trasera).
- [ ] Configurar tamaños de toque mínimos (min 48px) en el UI Kit (`Button.tsx`, `Input.tsx`).
- [ ] Probar instalación en dispositivo Android/iOS escaneando la IP local de desarrollo (`http://192.168.20.154:5173`).

---

## 7. Criterios de Aceptación (Definición de Terminado)

1. **Instalabilidad:** Al abrir la URL en Chrome/Edge en PC, tablet o móvil, aparece el botón *"Instalar aplicación"*.
2. **Prueba del Modo Avión (Disconnect Test):**
   - El operador abre la aplicación, desconecta el cable de red o activa modo avión.
   - Recarga la página con `F5`: la aplicación carga de inmediato sin error de red.
   - Registra un visitante con nombre, DNI y foto: el registro se guarda en IndexedDB y el contador muestra *"1 pendiente"*.
3. **Prueba de Re-Conexión (Re-sync Test):**
   - Se reactiva la red.
   - En menos de 5 segundos, el sincronizador automático envía el registro al backend.
   - El contador vuelve a 0 y el registro aparece en la base de datos de PostgreSQL del servidor central.
4. **Cero Líneas de Código Nativo:** Todo el comportamiento se logró con el stack web existente (React + TypeScript).

---

*Plan estratégico registrado en el repositorio para guiar la transformación del frontend en una aplicación híbrida offline de nivel industrial.*
