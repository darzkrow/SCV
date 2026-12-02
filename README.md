# SCGV — Sistema de Control y Gestión de Visitantes

**Organización Piloto:** C.A. Hidrológica de Venezuela (HIDROVEN)  
**Desarrollado por:** DarzKrow Tech  
**Stack:** Django 5 (DRF + SimpleJWT) · React 18 (TypeScript + Vite + Tailwind CSS) · PostgreSQL 16 (RLS) · Redis 7 · Nginx  

---

## Documentación Técnica Consolidada

| Documento | Contenido |
| :--- | :--- |
| **[docs/README.md](file:///c:/Users/Gfran/Desktop/SCV/docs/README.md)** | Índice general de la documentación y presentaciones `.pptx`. |
| **[01. Arquitectura y Seguridad](file:///c:/Users/Gfran/Desktop/SCV/docs/01-arquitectura-y-seguridad.md)** | Topología Docker, JWT, RBAC multi-sede, RLS PostgreSQL, cifrado AES-256-GCM y manejo de errores `400/403/404/500`. |
| **[02. Backend — Funciones y API](file:///c:/Users/Gfran/Desktop/SCV/docs/02-backend-funciones-y-api.md)** | Referencia funcional y de endpoints por módulo (`tenants`, `visitors`, `badges`, `parking`, `novedades`, `audit`, `branding`, `notifications`). |
| **[03. Frontend — Funciones y UI](file:///c:/Users/Gfran/Desktop/SCV/docs/03-frontend-funciones-y-flujos.md)** | Arquitectura SPA/PWA, componentes compartidos (`PaginationBar`, `RichTextEditor`, `QrCodeBox`, `ErrorBoundary`) y módulos por ruta. |
| **[04. Flujos Operativos E2E](file:///c:/Users/Gfran/Desktop/SCV/docs/04-flujos-operativos-e2e.md)** | Diagramas Mermaid paso a paso de los flujos verificados en producción. |

---

## Presentaciones

- **[Presentación Ejecutiva (.pptx)](file:///c:/Users/Gfran/Desktop/SCV/docs/presentaciones/SCGV_Presentacion_Ejecutiva.pptx)**
- **[Presentación Técnica y Operativa (.pptx)](file:///c:/Users/Gfran/Desktop/SCV/docs/presentaciones/SCGV_Presentacion_Tecnica_Operativa.pptx)**

---

## Arranque Rápido (Docker)

```powershell
docker compose up -d
```

- **Frontend (Vite / SPA):** `http://localhost:5173` (o vía Nginx en `http://localhost`)
- **Backend API:** `http://localhost:8000/api/` (`Swagger`: `/api/docs/`)

---
© 2026 **DarzKrow Tech** — Todos los derechos de desarrollo reservados.
