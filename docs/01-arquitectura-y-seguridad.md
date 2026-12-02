# 01. Arquitectura y Seguridad — SCGV

## 1. Topología del Sistema

```mermaid
flowchart LR
    U["Usuario / Recepción / Garita"] -->|"HTTP/HTTPS"| NX["scgv_nginx_proxy"]
    NX -->|"SPA / PWA"| FE["scgv_frontend (React 18 + Vite 5)"]
    NX -->|"/api/*"| BE["scgv_backend (Django 5 + DRF)"]
    BE -->|"SET LOCAL app.current_sede_id"| PG[("scgv_postgres (PostgreSQL 16 + RLS)")]
    BE -->|"KPIs / Dedup Outbox"| RD[("scgv_redis (Redis 7)")]
    WK["scgv_celery_worker / beat"] --> RD
    WK --> PG
```

## 2. Aislamiento Multi-Sede (Tenancy + RLS)

- **Jerarquía de 3 niveles:** `Organizacion` → `Sede` (`PRINCIPAL` / `SUCURSAL`) → `SedeUnidad` (oficinas vinculadas a un `AreaFuncional`).
- **Middleware (`SedeEnforcementMiddleware`):**
  - Valida el header `X-Sede-Id` (o la sede en `/api/sedes/<uuid>/`) contra los permisos del usuario.
  - Fija `current_sede_var` para `SedeScopedManager` y ejecuta `SELECT set_config('app.current_sede_id', '<uuid>', true)` en PostgreSQL para activar **Row-Level Security (RLS)**.
  - Rutas exentas (`EXEMPT_PATHS`): `/api/auth/`, `/api/health/`, `/api/branding/`, `/api/org/branding/`, `/api/usuarios/`, `/api/organizacion/`, `/api/novedades/validate/`.

## 3. Autenticación y Control de Acceso (RBAC)

- **JWT:** `CustomTokenObtainPairSerializer` emite tokens con `rol_global`, `sedes_asignadas` y matriz efectiva de permisos (`permisos`) resuelta desde `PermisoRol` + excepciones (`permisos_extra`, `permisos_denegados`).
- **Protección contra escalación de privilegios:** Solo `super_admin` puede modificar `permisos_extra` y `permisos_denegados` en `UsuarioSedeViewSet.partial_update` (y consultar/editar `OrganizacionConfigView`).

## 4. Criptografía y Privacidad

- **AES-256-GCM (`AESGCMCryptoService`):**
  - Fotografías biométricas cifradas en reposo en almacenamiento local sin exposición pública directa.
  - `api_keys_externas` en `OrganizacionConfig` cifradas con `AESGCMCryptoService.cifrar(..., associated_data=str(org.id))` y enmascaradas (`enc:****`) en respuestas `GET`.
- **Integridad Forense (`HashService`):**
  - Asientos del Libro de Novedades encadenados con **SHA-256**.
  - Cierre de folio firmado con **Ed25519** para verificación QR offline/online.

## 5. Manejo Personalizado de Errores (`400`, `403`, `404`, `500`)

- **Backend (`config/error_views.py` + `config/urls.py`):**
  - Para peticiones `/api/*` o `Accept: application/json`: retorna JSON estructurado `{"error": {"code", "message", "details"}}`.
  - Para navegación web (`DEBUG=False`): renderiza templates HTML institucionales (`templates/400.html`, `403.html`, `404.html`, `500.html` heredando de `templates/errors/base_error.html`) sin exponer trazas ni rutas internas.
- **Frontend (`ErrorPage.tsx` + `ErrorBoundary.tsx`):**
  - `ErrorBoundary` envuelve el router para contener excepciones de renderizado mostrando `ErrorPage` `500`.
  - `ProtectedRoute` muestra `ErrorPage` `403` ante falta de permisos y las rutas desconocidas autenticadas renderizan `ErrorPage` `404`.
