# 03. Frontend — Funciones, Componentes y Módulos

Aplicación SPA/PWA construida con **React 18 + TypeScript + Vite 5 + Tailwind CSS + Zustand**.

---

## 1. Infraestructura Base y Layout

- **Enrutamiento y Seguridad (`src/App.tsx`, `src/features/auth/ProtectedRoute.tsx`):**
  - Rutas protegidas bajo `AppLayout` con verificación RBAC por ruta (`NAVEGACION_CONFIG`).
  - `ErrorBoundary` (`src/components/common/ErrorBoundary.tsx`) + `ErrorPage` (`src/features/errors/ErrorPage.tsx`) para códigos `400`, `403`, `404` y `500`.
- **Layout Global (`src/components/layout/`):**
  - `AppHeader.tsx`: Selector de sede activa, reloj oficial (Caracas), `OfflineIndicator`, `HelpCenterModal`, `AppearancePanelModal` (temas Claro / Oscuro / Corporativo).
  - `Sidebar.tsx`: Menú lateral filtrado dinámicamente por permisos del usuario.
  - `AppFooter.tsx` & `AboutModal.tsx`: Pie de página global y ventana **Acerca de** con derechos dinámicos `© {new Date().getFullYear()} DarzKrow Tech`.

---

## 2. Componentes Compartidos (`src/components/`)

- **`PaginationBar.tsx` + `useClientPagination`:** Barra de paginación estándar en todos los listados y grillas (muestra rango `Mostrando X–Y de Z`, selector de filas por página `10/20/50/100` y navegación completa).
- **`RichTextEditor.tsx`:** Editor de texto enriquecido (Negrita, Cursiva, Subrayado, Viñetas, Numeración, Cita, Limpiar formato, contador de caracteres) con sanitizador `sanitizeRichHtml` y `stripHtmlToText`.
- **`QrCodeBox.tsx`:** Generación, vista previa, descarga PNG e impresión de códigos QR para citas y carnets.
- **`EmpresaAutocomplete.tsx`:** Búsqueda en vivo de empresas normalizadas con registro rápido inline.
- **`VehiculoCatalogoSelector.tsx`:** Selector en cascada `Tipo → Marca → Modelo` con opción de agregar nuevos modelos.
- **`WebcamCapture.tsx`:** Captura fotográfica directa con cámara USB o tablet y compresión WebP.

---

## 3. Módulos Funcionales por Ruta

| Ruta | Página | Funciones Principales |
| :--- | :--- | :--- |
| `/dashboard` | `DashboardPage.tsx` | KPIs en tiempo real, visitas activas, disponibilidad de carnets/estacionamiento y accesos rápidos. |
| `/pre-registro` | `PreRegistroPortalPage.tsx` | Autorización anticipada (Estado → Sede → Unidad), cédula autocomplete, motivos (*Ex-Trabajador*, *Jubilado*), acompañantes, Pase QR y `PaginationBar`. |
| `/recepcion` | `ReceptionPage.tsx` | Check-In con QR o cédula, foto biométrica, carnet automático/conductor sin carnet, vehículos, VIPs, salida por QR de carnet, Cierre de Jornada y `DataTable` paginado. |
| `/garita` | `GaritaRapidaPage.tsx` | Operación Offline-First (`garitaDb.ts` en `IndexedDB`), entrada en `<10s`, salida en `3–5s`, cola `Outbox`, cierre grupal/incidencia y `PaginationBar`. |
| `/visitantes` | `VisitorsPage.tsx` | Directorio global paginado (`PaginationBar`), búsqueda de visitas paginada e historial detallado con foto. |
| `/carnets` | `BadgesPage.tsx` | 4 KPIs horizontales, filtros por estado, tarjetas de credenciales con borde de estado + `Ver QR`, alta individual/por lote y `PaginationBar`. |
| `/estacionamiento` | `ParkingPage.tsx` | Sub-estacionamientos, croquis SVG interactivo (Edición / Operación), ocupación en tiempo real y liberación segura. |
| `/novedades` | `NovedadesPage.tsx` | Cobertura de puestos en turno, asientos con `RichTextEditor`, hash SHA-256, Fe de Erratas, PDF, validación QR/sello y cronograma. |
| `/reportes` | `ReportsPage.tsx` | Conmutador **Global / Sede Actual**, rangos `HOY / SEMANA / MES`, flujo `07h–17h`, destinos, motivos, tabla paginada **Resumen Operativo por Sede** y exportación CSV. |
| `/auditoria` | `AuditPage.tsx` | Bitácora forense con paginación servidor (`PaginationBar`), verificación de integridad SHA-256 y gestión de incidentes. |
| `/sedes`, `/configuracion`, `/organizacion` | `SedesPage`, `ConfigPage`, `OrganizationPage` | Administración multi-sede, departamentos, matriz de áreas/oficinas, alerta de estadía y configuración global con borradores JSON seguros (`uppercase={false}`). |
| `/usuarios`, `/roles`, `/admin/roles`, `/ayuda` | `UsuariosPage`, `RolesPage`, `RolesAdminPage`, `HelpCenterPage` | CRUD de usuarios, roles por sede, matriz de permisos/excepciones (`super_admin`) y Centro de Ayuda interactivo con 11 guías. |
