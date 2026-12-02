# Documentación Técnica — SCGV v2.0

Compendio técnico oficial del **Sistema de Control y Gestión de Visitantes (SCGV)**, organizado por capas y funciones de **Backend** y **Frontend**.

## Índice

1. **[01. Arquitectura y Seguridad](file:///c:/Users/Gfran/Desktop/SCV/docs/01-arquitectura-y-seguridad.md)**
   - Topología de contenedores, aislamiento multi-sede (`SedeMiddleware` + PostgreSQL RLS), RBAC, cifrado AES-256-GCM y páginas de error `400/403/404/500`.
2. **[02. Backend — Funciones y API](file:///c:/Users/Gfran/Desktop/SCV/docs/02-backend-funciones-y-api.md)**
   - Detalle de modelos, servicios, reglas de negocio y endpoints REST por cada aplicación Django.
3. **[03. Frontend — Funciones y UI](file:///c:/Users/Gfran/Desktop/SCV/docs/03-frontend-funciones-y-flujos.md)**
   - Estructura React/Vite, almacenamiento offline `IndexedDB`, componentes reutilizables y funcionalidades por pantalla.
4. **[04. Flujos Operativos E2E](file:///c:/Users/Gfran/Desktop/SCV/docs/04-flujos-operativos-e2e.md)**
   - Diagramas Mermaid de los flujos críticos validados extremo a extremo.

## Presentaciones Gerenciales y Técnicas

- **[SCGV_Presentacion_Ejecutiva.pptx](file:///c:/Users/Gfran/Desktop/SCV/docs/presentaciones/SCGV_Presentacion_Ejecutiva.pptx)**
- **[SCGV_Presentacion_Tecnica_Operativa.pptx](file:///c:/Users/Gfran/Desktop/SCV/docs/presentaciones/SCGV_Presentacion_Tecnica_Operativa.pptx)**

---
© 2026 **DarzKrow Tech** — Todos los derechos de desarrollo reservados.
