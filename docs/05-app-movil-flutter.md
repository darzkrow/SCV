# 05. Arquitectura y Estructura de la App Móvil en Flutter (SCGV Mobile)

Este documento define la arquitectura técnica, estructura de carpetas, paquetes, flujo offline-first y mapa de integración API para construir la aplicación móvil nativa (**Android / iOS**) de **SCGV** en **Flutter**, reutilizando al 100% la API REST actual de Django.

---

## 1. Perfiles y Casos de Uso Móviles

| Perfil / Rol | Funciones Principales en Móvil |
| :--- | :--- |
| **Anfitrión / Jefe / Asistente** | • Recibir notificación Push nativa cuando su visitante hace check-in (`EN_SEDE`).<br>• Enviar **Acuse de Recibo en 1 clic** (*Voy en camino*, *Espera 10m*, *Atendido* + nota).<br>• Crear **Pre-Registros** rápidos (resolución automática de `jefe_inmediato` como anfitrión). |
| **Seguridad / Garita** | • **Garita Rápida Offline-First**: check-in peatonal/vehicular sin conexión usando SQLite local.<br>• Escaneo de QR de citas pre-registradas y validación de folios de novedades.<br>• **Libro de Novedades en Ronda**: registro de incidencias con fotografía desde cámara.<br>• **Salida Grupal Vehicular** por `grupo_vehiculo_id`. |
| **Recepción / Admin Sede** | • Consulta en vivo de visitantes en sede y estado de acuses.<br>• Control rápido de carnets y puestos de estacionamiento. |

---

## 2. Stack Tecnológico Recomendado

- **Framework:** Flutter 3.x (Dart 3, null-safety).
- **Estado y DI:** `flutter_riverpod` + `riverpod_annotation`.
- **Navegación:** `go_router` (con redirección por sesión JWT y permisos de sede).
- **Red y Auth:** `dio` + `flutter_secure_storage` (access/refresh JWT, refresh automático 401, header `X-Sede-ID` automático).
- **Base de Datos Local (Offline-First):** `drift` (SQLite tipado) para caché de `garita/bundle/`, Padrón Nacional (`seed-nacional`) y cola `Outbox` idempotente.
- **Notificaciones Push:** `firebase_messaging` + `flutter_local_notifications` (sincronizado con `NotificacionVisita`).
- **Hardware / Escáner:** `mobile_scanner` (QR de citas y validación de novedades) + `image_picker` + `flutter_image_compress` (evidencias fotográficas).
- **Conectividad:** `connectivity_plus` para disparar la sincronización automática del Outbox al recuperar red.

---

## 3. Estructura de Carpetas (Feature-First + Clean Architecture)

```text
mobile_flutter/
├── pubspec.yaml
├── lib/
│   ├── main.dart
│   ├── app.dart                          # MaterialApp.router + Theme dinámico (Branding)
│   ├── core/
│   │   ├── config/
│   │   │   └── env.dart                  # BASE_URL por ambiente (dev / staging / prod)
│   │   ├── network/
│   │   │   ├── dio_client.dart           # Interceptores JWT, Refresh, X-Sede-ID y errores API
│   │   │   └── api_endpoints.dart        # Rutas centralizadas
│   │   ├── storage/
│   │   │   ├── secure_storage.dart       # Tokens JWT y sede activa
│   │   │   └── app_database.dart         # Drift SQLite (Bundle, PadronLocal, OutboxEventos)
│   │   ├── sync/
│   │   │   └── outbox_sync_service.dart  # Cola offline + reintentos + POST /sync/outbox/
│   │   ├── notifications/
│   │   │   └── push_service.dart         # FCM + canales locales + deep-link al acuse
│   │   ├── permissions/
│   │   │   └── rbac.dart                 # Verificación tienePermiso(permiso) igual que Web
│   │   └── widgets/
│   │       ├── app_shell.dart            # BottomNavigation / Drawer adaptativo por rol
│   │       └── qr_scanner_sheet.dart     # Modal reutilizable de cámara QR
│   └── features/
│       ├── auth/
│       │   ├── data/auth_repository.dart
│       │   ├── domain/user_session.dart  # Incluye cargo, jefe_inmediato, sedes_asignadas
│       │   └── presentation/
│       │       ├── login_screen.dart
│       │       └── sede_selector_screen.dart
│       ├── notifications_acuse/
│       │   ├── data/notifications_repository.dart
│       │   └── presentation/
│       │       ├── arrivals_inbox_screen.dart   # Equivalente a NotificationsBell
│       │       └── acuse_quick_sheet.dart       # Botones Voy en camino / Espera / Atendido
│       ├── preregistro/
│       │   ├── data/preregistro_repository.dart
│       │   └── presentation/preregistro_screen.dart
│       ├── garita/
│       │   ├── data/garita_repository.dart
│       │   └── presentation/
│       │       ├── garita_checkin_screen.dart
│       │       ├── outbox_queue_screen.dart
│       │       └── salida_grupal_screen.dart
│       ├── novedades/
│       │   ├── data/novedades_repository.dart
│       │   └── presentation/
│       │       ├── novedades_list_screen.dart
│       │       └── nueva_entrada_screen.dart    # Cámara + puesto + severidad
│       └── recepcion/
│           ├── data/recepcion_repository.dart
│           └── presentation/en_sitio_screen.dart
└── test/
    ├── unit/
    └── widget/
```

---

## 4. Integración Directa con la API Existente

La app móvil reutiliza los endpoints actuales del backend Django:

| Funcionalidad Móvil | Endpoint Backend Existente | Notas |
| :--- | :--- | :--- |
| Login + Sedes + Jefe Inmediato | `POST /api/auth/login/` | Retorna `access`, `refresh`, `user` (`cargo`, `jefe_inmediato_nombre`, `sedes_asignadas`). |
| Refresh Token | `POST /api/auth/refresh/` | Renovación silenciosa en interceptor `Dio`. |
| Branding Institucional | `GET /api/org/branding/` y `GET /api/sedes/{sede_id}/configuracion-efectiva/` | Colores, nombre y logo en `ThemeData`. |
| Bandeja de Llegadas | `GET /api/sedes/{sede_id}/notificaciones/llegadas/` | Lista `NotificacionVisita` y `pending_count`. |
| Acuse hacia Recepción | `POST /api/sedes/{sede_id}/notificaciones/llegadas/{id}/acuse/` | Envía `EN_CAMINO`, `ESPERA` o `ATENDIDO` + `nota_acuse`. |
| Pre-Registro | `POST /api/sedes/{sede_id}/visitas/pre-registro/` | Si omite anfitrión, usa `jefe_inmediato`. |
| Bundle Garita Offline | `GET /api/sedes/{sede_id}/garita/bundle/` | Descarga carnets, oficinas, citas hoy y activos. |
| Sincronización Outbox | `POST /api/sedes/{sede_id}/sync/outbox/` | Envía lote idempotente con `evento_id` UUID. |
| Padrón Nacional | `GET /api/sedes/{sede_id}/seed-nacional/{dni}/` | Autocompletado de nombre por cédula. |
| Libro de Novedades | `GET/POST /api/sedes/{sede_id}/novedades/entradas/` | Incluye subida multipart de fotos (`adjuntos`). |

### Único ajuste futuro recomendado en Backend
- Agregar registro de tokens móviles FCM (`POST /api/sedes/{sede_id}/notificaciones/push/fcm-subscribe/`) en `apps/notifications` para que `notificar_llegada_en_sede(visita)` envíe tanto Web Push (navegador) como FCM (Android/iOS).

---

## 5. Plan de Construcción por Fases

1. **Fase 1 — Base y Sesión (Semana 1):** Proyecto Flutter, `Dio` + JWT + `X-Sede-ID`, Login, Selector de Sede y `ThemeData` dinámico con branding.
2. **Fase 2 — Anfitrión y Acuse (Semana 2):** Bandeja de llegadas, acuse en 1 clic, integración FCM y Pre-Registro con `jefe_inmediato`.
3. **Fase 3 — Garita Offline-First (Semana 3):** Esquema `Drift`, descarga de `garita/bundle/`, check-in offline, escáner QR y `OutboxSyncService` automático.
4. **Fase 4 — Novedades en Ronda y QA (Semana 4):** Registro de novedades con cámara, salida grupal vehicular, pruebas unitarias/widget y compilación APK/AAB de entrega.
