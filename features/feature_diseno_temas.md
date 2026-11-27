# 🎨 Feature: Sistema de Diseño y Temas Personalizables (Design System)

**Sistema:** Control y Gestión de Visitantes (SCGV)  
**Versión del Documento:** 1.0  
**Fecha:** 2026-11-27  
**Clasificación:** Técnico — Diseño de Producto  
**Estado:** Propuesta para revisión

---

## Tabla de Contenidos

1. [Contexto y Diagnóstico del Estado Actual](#1-contexto-y-diagnóstico-del-estado-actual)
2. [Definición del Problema](#2-definición-del-problema)
3. [Alcance de la Feature](#3-alcance-de-la-feature)
4. [Principios de Diseño](#4-principios-de-diseño)
5. [Actores y Casos de Uso](#5-actores-y-casos-de-uso)
6. [Requerimientos Funcionales](#6-requerimientos-funcionales)
7. [Requerimientos No Funcionales](#7-requerimientos-no-funcionales)
8. [Arquitectura del Sistema de Temas](#8-arquitectura-del-sistema-de-temas)
9. [Modelo de Datos — Backend](#9-modelo-de-datos--backend)
10. [Design Tokens — Estructura](#10-design-tokens--estructura)
11. [Componentes del Sistema de Diseño](#11-componentes-del-sistema-de-diseño)
12. [Panel de Administración de Tema](#12-panel-de-administración-de-tema)
13. [API REST — Endpoints](#13-api-rest--endpoints)
14. [Flujo de Trabajo Completo](#14-flujo-de-trabajo-completo)
15. [Plan de Implementación (Sprints)](#15-plan-de-implementación-sprints)
16. [Criterios de Aceptación](#16-criterios-de-aceptación)
17. [Riesgos y Mitigaciones](#17-riesgos-y-mitigaciones)
18. [Dependencias Técnicas](#18-dependencias-técnicas)
19. [Mejoras Futuras (Roadmap)](#19-mejoras-futuras-roadmap)

---

## 1. Contexto y Diagnóstico del Estado Actual

### 1.1. Stack Frontend Actual

| Capa | Tecnología | Versión |
|------|-----------|---------|
| Framework | React | 18.3.1 |
| Bundler | Vite | 5.2.11 |
| Lenguaje | TypeScript | 5.4.5 |
| Estilos | Tailwind CSS | 3.4.3 |
| Estado global | Zustand | 4.5.2 |
| Iconos | Lucide React | 0.383.0 |
| Router | React Router DOM | 6.23.1 |

### 1.2. Problemas del Estado Actual

El frontend actual (`src/App.tsx`, `src/index.css`) presenta los siguientes problemas estructurales que esta feature resuelve:

```tsx
// ❌ ESTADO ACTUAL — colores hardcodeados, organización hardcodeada
<h1 className="text-2xl font-bold text-blue-900 tracking-tight">
  SCGV · Hidroven        {/* ← nombre de organización fijo en código */}
</h1>
<div className="w-16 h-16 bg-blue-50 text-blue-600 ...">   {/* ← palette fija */}
```

| Problema identificado | Consecuencia |
|-----------------------|-------------|
| Colores Tailwind hardcodeados (`blue-900`, `slate-*`) | Cambiar el color principal requiere editar decenas de archivos |
| Nombre y logo de organización en el JSX | El sistema no es reutilizable en otras instalaciones sin recompilar |
| Sin sistema de tipografía centralizado | Cambiar la fuente afecta múltiples componentes manualmente |
| Sin soporte dark mode | No contemplado en ninguna parte del código |
| Sin separación de tokens de diseño | No existe ningún archivo de variables de diseño (`design.tokens.ts`) |
| Multi-sede sin identidad visual diferenciada | Todas las sedes ven el mismo branding, aunque cada sede puede tener logo propio |

### 1.3. Por qué esto es prioritario

El SCGV es un sistema **multi-organización y multi-sede**. Hidroven es el piloto, pero el diseño debe permitir que el mismo sistema se despliegue en otra organización (empresa, hospital, ministerio) con su propia identidad visual **sin tocar el código fuente**. Esto es un requisito comercial, de mantenimiento y de escalabilidad.

---

## 2. Definición del Problema

> **¿Cómo permitir que el SCGV adapte su identidad visual (colores, logo, fuentes, nombre de la organización) por instancia u organización, sin modificar el código fuente, sin recompilar el frontend, y sin conocimientos técnicos del administrador que lo configura?**

La respuesta es un **sistema de temas basado en CSS Custom Properties** (variables CSS), gestionado por un **panel de administración en la UI**, con persistencia en la base de datos del backend y distribución al frontend vía una API de configuración pública.

---

## 3. Alcance de la Feature

### 3.1. Dentro del Alcance (In-Scope v1.0)

- **Design System base** documentado en un archivo de tokens centralizado (`design.tokens.ts`).
- **CSS Custom Properties** como capa de abstracción entre Tailwind y los valores reales del tema.
- **Modelo de Tema** en base de datos: nombre, paleta de colores, logo, favicon, fuente, nombre de organización.
- **API de tema público** (`/api/branding/`) que el frontend consume al iniciar para aplicar el tema dinámicamente.
- **Panel de configuración de tema** (`admin_sede` / `super_admin`) con:
  - Selector de color primario con preview en tiempo real.
  - Carga y previsualización de logo e imagen de bienvenida.
  - Editor del nombre de la organización y el slogan.
  - Selector de fuente principal (lista curada de Google Fonts seguros).
  - Toggle de modo claro / oscuro.
  - Botón "Restablecer tema por defecto".
- **Aislamiento multi-sede:** cada sede puede tener su propio tema; existe un tema a nivel de organización que actúa como fallback.
- **Persistencia del tema seleccionado por usuario** en `localStorage` (modo claro/oscuro por preferencia de usuario individual).
- Integración con el sistema de autenticación actual (el tema correcto se carga según la sede del usuario logueado).

### 3.2. Fuera del Alcance (Out-of-Scope v1.0)

- Editor visual drag-and-drop de layouts (ej. mover bloques de la UI).
- Temas por rol (ej. diferente apariencia para el guardia vs. el recepcionista).
- Generación automática de paleta de colores accesibles por IA.
- Soporte de fuentes corporativas privadas/propietarias subidas por el usuario (planificado en v2.0).
- Integración con Figma o herramientas de diseño externas.

---

## 4. Principios de Diseño

Estos principios guían **todas** las decisiones de esta feature:

| # | Principio | Descripción |
|---|-----------|-------------|
| **D-01** | **Tokens primero** | Ningún componente usa un valor de color, espaciado o tipografía hardcodeado. Todo pasa por un token. |
| **D-02** | **Sin recompilación** | Cambiar el tema no requiere recompilar el frontend. El tema se aplica en runtime vía CSS Custom Properties. |
| **D-03** | **Accesibilidad mínima** | El sistema valida automáticamente que el contraste entre el color primario y el texto supere WCAG 2.1 AA (ratio ≥ 4.5:1). |
| **D-04** | **Progressive Enhancement** | Si la API de branding falla, el frontend carga el tema por defecto (`brand-blue`) sin bloquear la carga. |
| **D-05** | **Multi-sede nativo** | El sistema de temas es una extensión del modelo multi-sede existente, no una adición ortogonal. |
| **D-06** | **Un solo origen de verdad** | Los tokens del tema viven en la BD y se publican vía API. No hay un segundo lugar donde estén definidos. |

---

## 5. Actores y Casos de Uso

| Actor | Caso de Uso |
|-------|------------|
| `super_admin` | Configurar el tema global de la organización (paleta, logo, nombre). Crear temas base que las sedes hereden. |
| `admin_sede` | Personalizar el tema de su sede específica (sobrescribir logo, color de acento, nombre de la sede). |
| `cualquier usuario` | Activar/desactivar modo oscuro desde su perfil (preferencia individual, persiste en localStorage). |
| **Frontend (sistema)** | Al cargar la app, consultar `/api/branding/` para obtener el tema activo de la sede/organización y aplicarlo vía CSS Custom Properties. |
| **Admin técnico** | Restablecer el tema a los valores por defecto si una configuración rompe la usabilidad. |

---

## 6. Requerimientos Funcionales

### RF-TH-01 — Carga Dinámica del Tema al Inicio

- Al inicializar la aplicación, **antes de renderizar cualquier componente**, el frontend llama a `GET /api/branding/active/`.
- La respuesta incluye todos los tokens del tema activo para la organización/sede.
- El sistema inyecta los valores como CSS Custom Properties en el elemento `<html>` o `:root`.
- Si la llamada falla (timeout, 404, 500), el frontend aplica el tema por defecto definido en `design.tokens.ts` y continúa.
- El tema se cachea en `sessionStorage` para evitar llamadas repetidas durante la sesión.

### RF-TH-02 — Panel de Configuración de Tema

- Accesible desde: `Configuración → Apariencia` para `admin_sede`; `Configuración Global → Branding` para `super_admin`.
- El panel muestra en tiempo real la preview de los cambios antes de guardar.
- Los cambios se confirman con un botón **GUARDAR TEMA** y se propagan al resto de sesiones activas en un máximo de 60 segundos.

### RF-TH-03 — Paleta de Colores Personalizable

- El administrador puede seleccionar el **color primario** de la organización mediante un color picker (`<input type="color">`).
- El sistema genera automáticamente las variantes de la paleta (hover, disabled, light, dark) usando escalado de luminosidad (HSL).
- El sistema muestra una advertencia si el contraste del color seleccionado no cumple WCAG 2.1 AA.
- Colores configurables:
  - `color-primary` (color principal de botones, enlaces, acentos).
  - `color-primary-dark` (hover states).
  - `color-primary-light` (backgrounds suaves, badges).
  - `color-surface` (fondo general de la app).
  - `color-surface-card` (fondo de tarjetas y paneles).
  - `color-text-primary` (texto principal).
  - `color-text-secondary` (texto secundario / captions).
  - `color-border` (bordes de inputs, separadores).
  - `color-danger` (errores, alertas críticas — restringido a rojo para mantener semántica de seguridad).
  - `color-success` (confirmaciones, estados positivos).
  - `color-warning` (advertencias).

### RF-TH-04 — Logo e Imágenes de Marca

- El administrador puede subir:
  - **Logo principal** (PNG/SVG, máx. 500 KB): aparece en el header de la app.
  - **Logo reducido / isotipo** (PNG/SVG, máx. 200 KB): aparece en la sidebar colapsada o en pantallas pequeñas.
  - **Favicon** (ICO/PNG 32x32, máx. 50 KB): se inyecta en el `<head>` dinámicamente.
  - **Imagen de fondo de login** (JPG/PNG, máx. 2 MB): pantalla de inicio de sesión.
- Todos los archivos de marca se almacenan en Storage cifrado (coherente con el resto del sistema).
- Si no se sube un logo, el sistema muestra el nombre de la organización en tipografía como fallback.

### RF-TH-05 — Tipografía

- El administrador puede seleccionar la fuente principal de una lista curada de **máximo 10 opciones** de Google Fonts seguros para uso institucional:
  - Inter (por defecto, ya instalada).
  - Roboto.
  - Open Sans.
  - Source Sans 3.
  - Noto Sans.
  - IBM Plex Sans.
  - Nunito.
  - Lato.
  - Raleway.
  - Plus Jakarta Sans.
- La fuente se carga vía `<link>` dinámico en el `<head>` para no impactar el bundle.
- El tamaño base del texto es configurable entre 14px y 16px (para sedes con pantallas de alta resolución o personal mayor).

### RF-TH-06 — Nombre y Textos de la Organización

- Configurable:
  - **Nombre corto de la organización** (máx. 30 chars): aparece en el header.
  - **Nombre completo** (máx. 100 chars): aparece en documentos oficiales, PDFs, Libro de Novedades.
  - **Slogan o misión** (máx. 150 chars, opcional): aparece en la pantalla de login.
  - **Nombre del sistema** (máx. 50 chars, por defecto "SCGV"): permite renombrar la app para cada cliente.
- Estos textos reemplazan todos los valores hardcodeados del código actual (`SCGV · Hidroven`, `Sistema de Control y Gestión de Visitantes`).

### RF-TH-07 — Modo Oscuro

- El sistema soporta **tres estados**:
  - `light`: Siempre modo claro.
  - `dark`: Siempre modo oscuro.
  - `system`: Sigue la preferencia del sistema operativo (`prefers-color-scheme`).
- El `admin_sede` / `super_admin` puede establecer el modo por defecto para todos los usuarios de la sede.
- El usuario individual puede sobreescribir la preferencia desde su perfil (guarda en `localStorage`).
- La implementación usa la clase `dark` en el elemento `<html>` + variantes `dark:` de Tailwind CSS.

### RF-TH-08 — Herencia de Temas (Cascada Multi-Sede)

- Existe una cascada de temas con prioridad descendente:
  ```
  Tema de Sede (mayor prioridad)
       ↓ hereda de
  Tema de Organización
       ↓ hereda de
  Tema por Defecto del Sistema (menor prioridad, siempre presente)
  ```
- Si la sede no tiene configurado un color, usa el de la organización. Si la organización no tiene uno, usa el del sistema.
- Esto permite que `super_admin` defina la identidad corporativa y que cada `admin_sede` personalice solo los diferenciadores de su sede (ej. color de acento diferente por edificio).

### RF-TH-09 — Preview y Sandbox

- El panel de configuración tiene un **modo sandbox**: los cambios se ven en el panel pero no afectan a otros usuarios hasta que se guarden.
- El administrador puede alternar entre "vista actual" y "vista nueva" para comparar antes de publicar.
- Existe un botón **RESTABLECER** que vuelve al tema publicado sin guardar los cambios en edición.

### RF-TH-10 — Propagación en Tiempo Real

- Al guardar un tema, el backend invalida la caché Redis de `/api/branding/active/`.
- El frontend de otras sesiones detecta el cambio en la próxima llamada de refresh del tema (máx. 60 segundos), o inmediatamente si se usa WebSocket.
- La propagación no fuerza un reload completo de la página; los tokens CSS se actualizan en el DOM en caliente.

---

## 7. Requerimientos No Funcionales

| ID | Categoría | Requisito |
|----|-----------|-----------|
| **RNF-TH-01** | Rendimiento | La carga del tema no debe bloquear el render inicial. Tiempo máximo de espera: 300 ms; si supera el timeout, carga tema por defecto. |
| **RNF-TH-02** | Accesibilidad | Todos los temas deben cumplir WCAG 2.1 AA. El sistema valida el contraste automáticamente y bloquea colores que no cumplen. |
| **RNF-TH-03** | Compatibilidad | CSS Custom Properties funcionan en Chrome/Edge/Firefox modernos. No se soportan IE11. |
| **RNF-TH-04** | Tamaño del bundle | La feature de temas no debe agregar más de 15 KB al bundle de producción (excluyendo fuentes cargadas dinámicamente). |
| **RNF-TH-05** | Caché | La API de branding usa caché Redis con TTL de 300 segundos. Las imágenes de logo usan caché HTTP (Cache-Control: max-age=86400). |
| **RNF-TH-06** | Seguridad | Las imágenes subidas pasan por validación de tipo MIME (magic bytes, no solo extensión). Sin SVG con scripts inline. SVG es sanitizado antes de almacenarse. |
| **RNF-TH-07** | Auditabilidad | Cada cambio de tema se registra en `AuditLog` con: actor, timestamp, campos modificados, valores anterior y nuevo. |
| **RNF-TH-08** | Fallback robusto | Si el backend no responde al cargar el tema, la app funciona completamente con el tema por defecto. No hay pantalla en blanco. |

---

## 8. Arquitectura del Sistema de Temas

```mermaid
flowchart TD
    subgraph Backend["Backend Django"]
        API_BRAND["/api/branding/active/\n(GET público, caché Redis 5min)"]
        API_ADMIN["/api/branding/\n(CRUD admin_sede / super_admin)"]
        MODEL_TEMA["Modelo: TemaOrganizacion\nTemasSede"]
        STORAGE["Storage AES-256\nlogos, favicons, bg-login"]
        REDIS_CACHE[("Redis\nCaché de tema activo")]
    end

    subgraph Frontend["Frontend React"]
        BOOT["main.tsx\nbootstrapTheme()"]
        TOKEN_LOADER["useThemeLoader hook\nFetch → applyTheme()"]
        CSS_VARS["CSS Custom Properties\n:root { --color-primary: #... }"]
        COMPONENTS["Componentes UI\nTailwind CSS + var()"]
        ADMIN_PANEL["ThemeAdminPanel.tsx\nColor picker, logo upload, preview"]
        LS[("localStorage\ndark/light mode preference")]
    end

    BOOT -->|"primer render"| TOKEN_LOADER
    TOKEN_LOADER -->|"GET /api/branding/active/"| API_BRAND
    API_BRAND --> REDIS_CACHE
    REDIS_CACHE -->|"miss"| MODEL_TEMA
    TOKEN_LOADER -->|"applyTheme(tokens)"| CSS_VARS
    CSS_VARS --> COMPONENTS
    ADMIN_PANEL -->|"PATCH /api/branding/{id}/"| API_ADMIN
    API_ADMIN --> MODEL_TEMA
    API_ADMIN -->|"upload"| STORAGE
    API_ADMIN -->|"invalidate cache"| REDIS_CACHE
    COMPONENTS -->|"dark mode toggle"| LS
```

### 8.1. Flujo de Aplicación del Tema (Runtime)

```
1. main.tsx llama bootstrapTheme() ANTES de ReactDOM.createRoot()
2. bootstrapTheme() intenta leer el tema desde sessionStorage (caché de sesión)
3. Si no existe en sessionStorage → llama GET /api/branding/active/ (timeout 300ms)
4. Con la respuesta → applyTheme(tokens):
     document.documentElement.style.setProperty('--color-primary', tokens.colorPrimary)
     document.documentElement.style.setProperty('--color-surface', tokens.colorSurface)
     ... (todos los tokens)
5. Carga la fuente dinámicamente si no es Inter (ya incluida en bundle)
6. Inyecta favicon dinámicamente en <head>
7. Guarda el tema en sessionStorage con TTL 5 minutos
8. ReactDOM.createRoot() → render de la app (ya con variables CSS correctas)
```

---

## 9. Modelo de Datos — Backend

```python
# backend/apps/branding/models.py

class TemaOrganizacion(models.Model):
    """Tema a nivel de toda la organización — es el fallback para todas las sedes."""
    
    id              = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organizacion    = models.OneToOneField('tenants.Organizacion', on_delete=models.CASCADE,
                                           related_name='tema')
    
    # Identidad textual
    nombre_corto    = models.CharField(max_length=30)         # "Hidroven"
    nombre_completo = models.CharField(max_length=100)        # "Hidrológica de Venezuela..."
    nombre_sistema  = models.CharField(max_length=50, default='SCGV')
    slogan          = models.CharField(max_length=150, blank=True)
    
    # Paleta de colores (hex)
    color_primary       = models.CharField(max_length=7, default='#1e3a5f')
    color_primary_dark  = models.CharField(max_length=7, default='#152a47')
    color_primary_light = models.CharField(max_length=7, default='#e8eef7')
    color_surface       = models.CharField(max_length=7, default='#f8fafc')
    color_surface_card  = models.CharField(max_length=7, default='#ffffff')
    color_text_primary  = models.CharField(max_length=7, default='#1e293b')
    color_text_secondary= models.CharField(max_length=7, default='#64748b')
    color_border        = models.CharField(max_length=7, default='#e2e8f0')
    color_danger        = models.CharField(max_length=7, default='#dc2626')
    color_success       = models.CharField(max_length=7, default='#16a34a')
    color_warning       = models.CharField(max_length=7, default='#d97706')
    
    # Tipografía
    FUENTES = [
        ('inter',           'Inter'),
        ('roboto',          'Roboto'),
        ('open-sans',       'Open Sans'),
        ('source-sans-3',   'Source Sans 3'),
        ('noto-sans',       'Noto Sans'),
        ('ibm-plex-sans',   'IBM Plex Sans'),
        ('nunito',          'Nunito'),
        ('lato',            'Lato'),
        ('raleway',         'Raleway'),
        ('plus-jakarta',    'Plus Jakarta Sans'),
    ]
    fuente_principal    = models.CharField(max_length=30, choices=FUENTES, default='inter')
    tamano_base_px      = models.PositiveSmallIntegerField(default=15)   # 14–16
    
    # Modo oscuro por defecto
    MODOS = [('light', 'Claro'), ('dark', 'Oscuro'), ('system', 'Sistema')]
    modo_oscuro_default = models.CharField(max_length=10, choices=MODOS, default='light')
    
    # Imágenes de marca (FileField → Storage AES-256)
    logo_principal  = models.FileField(upload_to='branding/logos/', null=True, blank=True)
    logo_reducido   = models.FileField(upload_to='branding/logos/', null=True, blank=True)
    favicon         = models.FileField(upload_to='branding/favicons/', null=True, blank=True)
    bg_login        = models.FileField(upload_to='branding/backgrounds/', null=True, blank=True)
    
    updated_at      = models.DateTimeField(auto_now=True)
    updated_by      = models.ForeignKey('core.Usuario', on_delete=models.SET_NULL,
                                        null=True, related_name='temas_org_editados')
    
    class Meta:
        verbose_name = 'Tema de Organización'


class TemaSede(models.Model):
    """
    Override de tema para una sede específica.
    Solo los campos con valor sobrescriben el TemaOrganizacion.
    Campos nulos = heredar de la organización.
    """
    id              = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sede            = models.OneToOneField('tenants.Sede', on_delete=models.CASCADE,
                                           related_name='tema')
    
    # Identidad textual de la sede (opcionales)
    nombre_sede_display = models.CharField(max_length=50, blank=True)  # para el header
    
    # Solo los tokens que la sede quiere sobrescribir (null = heredar)
    color_primary       = models.CharField(max_length=7, blank=True)
    color_primary_dark  = models.CharField(max_length=7, blank=True)
    color_primary_light = models.CharField(max_length=7, blank=True)
    color_surface       = models.CharField(max_length=7, blank=True)
    
    # Logo propio de la sede (si tiene identidad diferenciada)
    logo_principal  = models.FileField(upload_to='branding/sedes/', null=True, blank=True)
    
    updated_at      = models.DateTimeField(auto_now=True)
    updated_by      = models.ForeignKey('core.Usuario', on_delete=models.SET_NULL,
                                        null=True, related_name='temas_sede_editados')
    
    class Meta:
        verbose_name = 'Tema de Sede'
```

### 9.1. Lógica de Resolución del Tema (Service)

```python
# backend/apps/branding/services.py

def resolve_tema(sede_id: uuid.UUID) -> dict:
    """
    Resuelve el tema final para una sede aplicando la cascada:
    Tema de Sede → Tema de Organización → Defaults del Sistema.
    """
    defaults = get_system_defaults()
    
    org_tema = TemaOrganizacion.objects.filter(
        organizacion__sedes__id=sede_id
    ).first()
    
    sede_tema = TemaSede.objects.filter(sede_id=sede_id).first()
    
    # Merge en cascada: sede sobrescribe org, org sobrescribe defaults
    resolved = {**defaults}
    if org_tema:
        resolved.update({k: v for k, v in model_to_dict(org_tema).items() if v})
    if sede_tema:
        resolved.update({k: v for k, v in model_to_dict(sede_tema).items() if v})
    
    return resolved
```

---

## 10. Design Tokens — Estructura

```typescript
// frontend/src/design/tokens.ts
// FUENTE DE VERDAD del tema por defecto del sistema.
// Todos los valores aquí son el fallback si la API no responde.

export const DEFAULT_THEME: ThemeTokens = {
  // Paleta
  colorPrimary:       '#1e3a5f',   // Azul institucional SCGV
  colorPrimaryDark:   '#152a47',
  colorPrimaryLight:  '#e8eef7',
  colorSurface:       '#f8fafc',
  colorSurfaceCard:   '#ffffff',
  colorTextPrimary:   '#1e293b',
  colorTextSecondary: '#64748b',
  colorBorder:        '#e2e8f0',
  colorDanger:        '#dc2626',
  colorSuccess:       '#16a34a',
  colorWarning:       '#d97706',

  // Tipografía
  fontFamily:         'Inter',
  fontSizeBase:       '15px',

  // Identidad
  nombreCorto:        'SCGV',
  nombreCompleto:     'Sistema de Control y Gestión de Visitantes',
  nombreSistema:      'SCGV',
  slogan:             '',

  // Modo
  modoOscuro:         'light',

  // URLs de imágenes (vacías → usa fallback de texto)
  urlLogoPrincipal:   '',
  urlLogoReducido:    '',
  urlFavicon:         '',
  urlBgLogin:         '',
};

// CSS Custom Properties que mapean a los tokens
export function applyTheme(tokens: Partial<ThemeTokens>): void {
  const root = document.documentElement;
  const t = { ...DEFAULT_THEME, ...tokens };

  root.style.setProperty('--color-primary',        t.colorPrimary);
  root.style.setProperty('--color-primary-dark',   t.colorPrimaryDark);
  root.style.setProperty('--color-primary-light',  t.colorPrimaryLight);
  root.style.setProperty('--color-surface',        t.colorSurface);
  root.style.setProperty('--color-surface-card',   t.colorSurfaceCard);
  root.style.setProperty('--color-text-primary',   t.colorTextPrimary);
  root.style.setProperty('--color-text-secondary', t.colorTextSecondary);
  root.style.setProperty('--color-border',         t.colorBorder);
  root.style.setProperty('--color-danger',         t.colorDanger);
  root.style.setProperty('--color-success',        t.colorSuccess);
  root.style.setProperty('--color-warning',        t.colorWarning);
  root.style.setProperty('--font-family-base',     t.fontFamily);
  root.style.setProperty('--font-size-base',       t.fontSizeBase);

  // Dark mode
  if (t.modoOscuro === 'dark' ||
     (t.modoOscuro === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches)) {
    document.documentElement.classList.add('dark');
  } else {
    document.documentElement.classList.remove('dark');
  }

  // Favicon dinámico
  if (t.urlFavicon) {
    const link = document.querySelector<HTMLLinkElement>('link[rel="icon"]')
      ?? Object.assign(document.createElement('link'), { rel: 'icon' });
    link.href = t.urlFavicon;
    document.head.appendChild(link);
  }
}
```

### 10.1. Uso en Tailwind CSS (Integración)

```javascript
// tailwind.config.js — Tailwind consume las CSS Custom Properties
module.exports = {
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        primary: {
          DEFAULT: 'var(--color-primary)',
          dark:    'var(--color-primary-dark)',
          light:   'var(--color-primary-light)',
        },
        surface: {
          DEFAULT: 'var(--color-surface)',
          card:    'var(--color-surface-card)',
        },
        text: {
          primary:   'var(--color-text-primary)',
          secondary: 'var(--color-text-secondary)',
        },
        border:  'var(--color-border)',
        danger:  'var(--color-danger)',
        success: 'var(--color-success)',
        warning: 'var(--color-warning)',
      },
      fontFamily: {
        sans: ['var(--font-family-base)', 'system-ui', 'sans-serif'],
      },
      fontSize: {
        base: 'var(--font-size-base)',
      },
    },
  },
};
```

### 10.2. Uso en Componentes (Antes vs Después)

````carousel
**❌ ANTES — valor hardcodeado (actual)**

```tsx
<h1 className="text-2xl font-bold text-blue-900">
  SCGV · Hidroven
</h1>
<button className="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded">
  Confirmar
</button>
```
<!-- slide -->
**✅ DESPUÉS — token-driven (con este Design System)**

```tsx
<h1 className="text-2xl font-bold text-primary">
  {theme.nombreSistema} · {theme.nombreCorto}
</h1>
<button className="bg-primary hover:bg-primary-dark text-white px-4 py-2 rounded">
  Confirmar
</button>
```
````

---

## 11. Componentes del Sistema de Diseño

Estos son los componentes que deben refactorizarse o crearse como parte de esta feature, usando el sistema de tokens.

| Componente | Descripción | Tokens que usa |
|-----------|-------------|---------------|
| `<AppHeader />` | Header principal: logo/nombre + reloj + menú de usuario | `colorPrimary`, `colorSurface`, `urlLogoPrincipal`, `nombreSistema` |
| `<Sidebar />` | Navegación lateral: logo reducido colapsado + items de menú | `colorPrimary`, `urlLogoReducido`, `colorTextSecondary` |
| `<LoginPage />` | Pantalla de inicio de sesión: bg-image + formulario centrado | `urlBgLogin`, `colorPrimary`, `nombreCompleto`, `slogan` |
| `<Button />` | Botón primario / secundario / peligro / ghost — variantes | Todos los colores semánticos |
| `<Badge />` | Badges de severidad, estado, roles | `colorDanger`, `colorWarning`, `colorSuccess` |
| `<Card />` | Contenedor de panel con borde | `colorSurfaceCard`, `colorBorder` |
| `<Input />` | Campo de texto con focus visible | `colorPrimary`, `colorBorder` |
| `<Modal />` | Overlay con fondo oscuro | `colorSurface`, `colorBorder` |
| `<Alert />` | Alertas informativas / error / warning / success | Tokens semánticos |
| `<DarkModeToggle />` | Toggle de modo oscuro individual | `modoOscuro` del tema |
| `<ThemeAdminPanel />` | Panel completo de configuración de tema | Todos |

### 11.1. Estructura de Archivos del Design System

```
frontend/src/
├── design/
│   ├── tokens.ts              ← DEFAULT_THEME + applyTheme()
│   ├── types.ts               ← ThemeTokens interface + ThemeContext type
│   └── contrast-checker.ts   ← Validación WCAG 2.1 AA
├── context/
│   └── ThemeContext.tsx       ← React Context con el tema resuelto
├── hooks/
│   └── useTheme.ts            ← Hook para consumir ThemeContext
├── components/
│   ├── ui/                    ← Componentes base del Design System
│   │   ├── Button.tsx
│   │   ├── Badge.tsx
│   │   ├── Card.tsx
│   │   ├── Input.tsx
│   │   ├── Modal.tsx
│   │   └── Alert.tsx
│   └── layout/
│       ├── AppHeader.tsx
│       ├── Sidebar.tsx
│       └── LoginPage.tsx
└── pages/
    └── admin/
        └── ThemeAdminPanel.tsx
```

---

## 12. Panel de Administración de Tema

### 12.1. Layout del Panel (Wireframe)

```
┌──────────────────────────────────────────────────────────────┐
│  ⚙️ Configuración de Apariencia — Sede: HV-Central          │
├─────────────────────────┬────────────────────────────────────┤
│  🎨 PALETA DE COLORES   │  PREVIEW EN TIEMPO REAL            │
│                         │  ┌──────────────────────────────┐  │
│  Color primario:  [🟦]  │  │ ██ SCGV · HV-Central        │  │
│  Superficie:      [⬜]  │  │ ─────────────────────────── │  │
│  Texto:           [⬛]  │  │ [Botón Primario] [Secundario]│  │
│  Peligro:         [🟥]  │  │ ● Info  ● Éxito  ● Alerta  │  │
│  ⚠️ Contraste: ✅ 7.2:1 │  └──────────────────────────────┘  │
├─────────────────────────┤                                    │
│  🔤 TIPOGRAFÍA          │                                    │
│  Fuente: [Inter     ▼]  │  ┌──────────────────────────────┐  │
│  Tamaño: [15px      ▼]  │  │ Texto de muestra en la       │  │
│                         │  │ fuente seleccionada. ABCDE   │  │
├─────────────────────────┤  └──────────────────────────────┘  │
│  🏢 IDENTIDAD           │                                    │
│  Nombre corto: [______] │                                    │
│  Nombre completo: [___] │                                    │
│  Slogan: [____________] │                                    │
│                         │                                    │
├─────────────────────────┤                                    │
│  🖼️ IMÁGENES            │                                    │
│  Logo:    [Subir PNG]   │                                    │
│  Favicon: [Subir ICO]   │                                    │
│  Bg Login:[Subir JPG]   │                                    │
├─────────────────────────┴────────────────────────────────────┤
│  🌙 MODO: ○ Claro  ○ Oscuro  ● Sistema                      │
├──────────────────────────────────────────────────────────────┤
│           [RESTABLECER]         [GUARDAR TEMA]               │
└──────────────────────────────────────────────────────────────┘
```

### 12.2. Validación de Contraste en el Panel

```typescript
// frontend/src/design/contrast-checker.ts

export function getContrastRatio(hex1: string, hex2: string): number {
  // Implementación WCAG 2.1 de relación de contraste
  const lum1 = getRelativeLuminance(hex1);
  const lum2 = getRelativeLuminance(hex2);
  const lighter = Math.max(lum1, lum2);
  const darker  = Math.min(lum1, lum2);
  return (lighter + 0.05) / (darker + 0.05);
}

export function isWCAG_AA(ratio: number): boolean {
  return ratio >= 4.5; // Texto normal WCAG 2.1 AA
}
```

---

## 13. API REST — Endpoints

| Método | Endpoint | Auth | Descripción |
|--------|----------|------|-------------|
| `GET` | `/api/branding/active/` | Público (sin JWT) | Devuelve el tema resuelto para la sede activa. Usa `X-Sede-Id` header o sesión. Caché Redis 5 min. |
| `GET` | `/api/branding/organizacion/` | `super_admin` | Obtiene el tema de la organización. |
| `PUT` | `/api/branding/organizacion/` | `super_admin` | Actualiza el tema de la organización. |
| `GET` | `/api/branding/sede/{sede_id}/` | `admin_sede` | Obtiene el tema override de la sede. |
| `PUT` | `/api/branding/sede/{sede_id}/` | `admin_sede` | Actualiza el tema override de la sede. |
| `DELETE` | `/api/branding/sede/{sede_id}/` | `admin_sede` | Elimina los overrides de la sede (vuelve a heredar de la organización). |
| `POST` | `/api/branding/organizacion/logo/` | `super_admin` | Sube/reemplaza el logo principal de la organización. |
| `POST` | `/api/branding/sede/{sede_id}/logo/` | `admin_sede` | Sube/reemplaza el logo de la sede. |
| `GET` | `/api/branding/preview/` | `admin_sede` | Valida un conjunto de tokens (ej. verifica contraste) sin guardar. |

> [!NOTE]
> `/api/branding/active/` es el único endpoint público. Devuelve solo los tokens resueltos (sin URLs internas de storage, solo URLs firmadas de acceso a las imágenes). No expone configuración sensible de la organización.

---

## 14. Flujo de Trabajo Completo

```mermaid
sequenceDiagram
    participant U as Usuario (Browser)
    participant FE as React App
    participant API as Django API
    participant Redis as Redis Cache
    participant DB as PostgreSQL
    participant Admin as admin_sede

    Note over U,DB: Carga inicial de la app
    U->>FE: Abre la URL del SCGV
    FE->>FE: bootstrapTheme() en main.tsx
    FE->>API: GET /api/branding/active/ (con X-Sede-Id)
    API->>Redis: GET branding:sede:<id>
    alt Cache HIT
        Redis-->>API: tokens JSON
    else Cache MISS
        API->>DB: resolve_tema(sede_id)
        DB-->>API: TemaOrganizacion + TemaSede merged
        API->>Redis: SET branding:sede:<id> TTL=300s
    end
    API-->>FE: tokens JSON
    FE->>FE: applyTheme(tokens) → CSS Custom Properties
    FE->>U: App renderizada con tema correcto

    Note over Admin,DB: Cambio de tema por administrador
    Admin->>FE: Abre panel de Configuración → Apariencia
    Admin->>FE: Cambia color primario a #2d6a4f
    FE->>FE: Preview en tiempo real (sandbox local)
    Admin->>API: PUT /api/branding/sede/{id}/ {colorPrimary: '#2d6a4f'}
    API->>DB: UPDATE TemaSede
    API->>Redis: DEL branding:sede:<id>  (invalida caché)
    API-->>Admin: 200 OK
    FE-->>Admin: Confirmación visual "Tema guardado"
    
    Note over U,Redis: Propagación a otras sesiones (hasta 60s)
    U->>FE: Próximo refresh del tema
    FE->>API: GET /api/branding/active/
    API->>Redis: MISS → recalcula
    API-->>FE: tokens con nuevo color
    FE->>FE: applyTheme() → actualiza CSS vars en caliente
```

---

## 15. Plan de Implementación (Sprints)

| Sprint | Duración | Entregables | Prioridad |
|--------|----------|-------------|-----------|
| **S-1: Fundamentos del Design System** | 2 semanas | `design/tokens.ts`, `applyTheme()`, actualización `tailwind.config.js`, refactor del `App.tsx` y `index.css` actuales para eliminar hardcodes. `ThemeContext.tsx`. Tests unitarios de `applyTheme` y contraste. | 🔴 Alta |
| **S-2: Backend Branding** | 1 semana | Modelos `TemaOrganizacion` y `TemaSede`, migraciones, `resolve_tema()` service, API endpoints CRUD, caché Redis, endpoint público `/api/branding/active/`. | 🔴 Alta |
| **S-3: Componentes UI Base** | 2 semanas | Componentes: `Button`, `Badge`, `Card`, `Input`, `Modal`, `Alert`, `AppHeader`, `Sidebar`, `LoginPage` — todos usando tokens, sin hardcodes. | 🔴 Alta |
| **S-4: Panel de Admin de Tema** | 1 semana | `ThemeAdminPanel.tsx`: color picker, validación de contraste WCAG, carga de logos, selector de fuente, preview sandbox, modo oscuro toggle, guardar/restablecer. | 🟠 Media |
| **S-5: Dark Mode + Propagación** | 1 semana | Implementación completa del dark mode con variantes Tailwind `dark:`, `localStorage` para preferencia de usuario, propagación en caliente sin reload. | 🟠 Media |
| **S-6: Hardening y Pruebas** | 1 semana | Tests de accesibilidad (axe-core), validación MIME de uploads, test de cascada de temas, revisión de bundle size (< +15 KB), documentación de uso del Design System para el equipo. | 🟡 Baja |

**Duración total estimada:** 8 semanas.  
**MVP funcional (S-1 a S-3):** 5 semanas — el sistema funciona con tema estático editable por código; no requiere panel aún.

---

## 16. Criterios de Aceptación

### CA-TH-01 — Carga Dinámica del Tema
> ✅ **Dado** que el backend retorna un tema con `colorPrimary: '#2d6a4f'`,  
> **cuando** la app se carga,  
> **entonces** todos los botones primarios, links y acentos de la UI muestran el color `#2d6a4f` sin que el bundle haya sido recompilado.

### CA-TH-02 — Fallback Robusto
> ✅ **Dado** que la API de branding no responde (timeout > 300ms),  
> **cuando** el usuario abre la app,  
> **entonces** la app carga completamente con el tema por defecto y no muestra pantalla en blanco ni error.

### CA-TH-03 — Validación de Contraste
> ✅ **Dado** que el administrador selecciona un color primario con relación de contraste < 4.5:1 contra el fondo blanco,  
> **cuando** intenta guardar el tema,  
> **entonces** el sistema muestra una advertencia de accesibilidad y requiere confirmación explícita antes de guardar (no bloquea, solo advierte).

### CA-TH-04 — Herencia de Tema
> ✅ **Dado** que la Sede A tiene `colorPrimary` sobrescrito y la Sede B no,  
> **cuando** los usuarios de cada sede cargan la app,  
> **entonces** la Sede A muestra su color propio y la Sede B muestra el color de la organización.

### CA-TH-05 — Sin Hardcodes en Componentes
> ✅ **Dado** cualquier componente del Design System,  
> **cuando** se revisa su JSX/CSS,  
> **entonces** no existe ninguna clase Tailwind de color hardcodeada (`blue-*`, `slate-*`, `gray-*`) fuera de los tokens; sólo clases semánticas (`primary`, `surface`, `danger`, etc.).

### CA-TH-06 — Dark Mode Individual
> ✅ **Dado** que un usuario activa el modo oscuro desde su perfil,  
> **cuando** recarga la página o abre una nueva pestaña,  
> **entonces** la app recuerda su preferencia (vía `localStorage`) independientemente de la configuración de la sede.

### CA-TH-07 — Propagación de Cambios
> ✅ **Dado** que el administrador guarda un nuevo tema,  
> **cuando** han pasado máximo 60 segundos,  
> **entonces** otras sesiones activas de la misma sede ven el nuevo tema aplicado en caliente, sin recargar la página.

### CA-TH-08 — Auditabilidad
> ✅ **Dado** que el administrador cambia el logo y el color primario,  
> **cuando** el cambio se guarda,  
> **entonces** el `AuditLog` registra la acción con: actor, campos cambiados, valor anterior y nuevo, timestamp.

---

## 17. Riesgos y Mitigaciones

| Riesgo | Probabilidad | Impacto | Mitigación |
|--------|-------------|---------|-----------|
| **SVG con scripts maliciosos subido como logo** | Media | Alto | Sanitizar SVG con `DOMPurify` en el frontend y `bleach`/sanitización en el backend antes de almacenar. Prohibir `<script>`, `<foreignObject>`, `on*` attrs. |
| **Color primario ilegible rompe la UX** | Media | Medio | Validación de contraste WCAG automática en el panel; advertencia visual antes de guardar. El `super_admin` puede restablecer desde su panel global. |
| **Bundle crece por múltiples fuentes Google** | Baja | Bajo | Las fuentes se cargan dinámicamente solo si difieren de Inter. Inter está incluida en el bundle. Max 1 fuente adicional por instancia. |
| **Cache desactualizada tras cambio de tema** | Media | Bajo | Invalidación explícita de Redis al guardar. TTL máximo de 5 minutos en Redis + 24 horas en HTTP para imágenes. |
| **Cascada de temas compleja de depurar** | Baja | Medio | Endpoint `/api/branding/debug/{sede_id}/` (solo `super_admin`) que muestra la cascada resuelta con la fuente de cada token. |
| **Componentes existentes no refactorizados** | Alta | Medio | La migración es incremental: S-1 establece los tokens, S-2 y S-3 refactorizan componentes. Lista de componentes en scope claramente acotada en este doc. |

---

## 18. Dependencias Técnicas

### 18.1. Frontend — sin dependencias nuevas

El sistema de tokens y temas se implementa **100% con el stack actual**:

- Tailwind CSS v3 ya soporta `var()` como valor de color.
- Zustand ya está instalado y puede almacenar el tema resuelto.
- No se requiere ningún paquete adicional para el core de la feature.

**Opcionales** (solo si se confirma necesidad en diseño):
```json
{
  "dompurify": "^3.x"      // Sanitización SVG (muy recomendado si se permiten SVGs)
}
```

### 18.2. Backend Python

```
# Sin dependencias nuevas para los modelos y la API.
# Pillow ya se usa para fotos de visitantes → lo reutilizamos para validación de imágenes de marca.
```

### 18.3. Variables de Entorno (agregar a `.env`)

```env
# Branding
BRANDING_CACHE_TTL_SECONDS=300
BRANDING_MAX_LOGO_SIZE_KB=500
BRANDING_MAX_FAVICON_SIZE_KB=50
BRANDING_MAX_BG_LOGIN_SIZE_MB=2
BRANDING_ALLOWED_IMAGE_TYPES=image/png,image/jpeg,image/svg+xml,image/x-icon
```

### 18.4. Nueva App Django

```
backend/apps/branding/
├── __init__.py
├── apps.py
├── migrations/
│   └── 0001_initial.py
├── models.py
├── serializers.py
├── services.py          ← resolve_tema(), invalidate_cache()
├── validators.py        ← Validación MIME, tamaño, sanitización SVG
├── views.py
├── urls.py
└── tests/
    ├── test_models.py
    ├── test_resolve_tema.py
    └── test_api.py
```

---

## 19. Mejoras Futuras (Roadmap)

| ID | Mejora | Justificación | Versión |
|----|--------|--------------|---------|
| **MF-TH-01** | **Generador automático de paleta accesible** | A partir del color primario elegido, el sistema genera automáticamente toda la paleta cumpliendo WCAG AA. Elimina la necesidad de que el admin seleccione cada variante. | v1.5 |
| **MF-TH-02** | **Soporte de fuentes corporativas privadas** | Permitir subir un archivo `.woff2` de fuente corporativa propia para organizaciones con marca tipográfica registrada. | v2.0 |
| **MF-TH-03** | **Temas predefinidos (presets)** | Galería de 5-6 temas listos para activar con un click (ej. "Institucional Azul", "Verde Ambiental", "Corporativo Gris"). Reduce la curva de configuración inicial. | v1.5 |
| **MF-TH-04** | **Temas por rol** | El guardia ve una UI más oscura y de alto contraste para uso en exteriores; el recepcionista ve una UI más clara y detallada. | v2.0 |
| **MF-TH-05** | **WebSocket para propagación instantánea** | Reemplazar el polling de 60 segundos por un canal WebSocket que empuja el nuevo tema en tiempo real a todas las sesiones activas. | v1.5 |
| **MF-TH-06** | **Export/Import de tema como JSON** | El `super_admin` puede exportar la configuración completa del tema como archivo JSON y reimportarla en otra instalación del SCGV. Facilita despliegues multi-cliente. | v1.5 |
| **MF-TH-07** | **Accesibilidad avanzada** | Soporte de modo de alto contraste (WCAG AAA, ratio ≥ 7:1), modo de texto ampliado y reducción de movimiento (`prefers-reduced-motion`). | v2.0 |
| **MF-TH-08** | **Integración con Storybook** | Documentación interactiva de todos los componentes del Design System con todas las variantes de tema. Facilita onboarding de nuevos desarrolladores. | v2.0 |

---

## Diagrama Resumen de la Feature

```mermaid
flowchart LR
    DB[("PostgreSQL\nTemaOrganizacion\nTemaSede")] --> SVC["resolve_tema()\nService Django"]
    SVC --> REDIS[("Redis\nCaché 5min")]
    REDIS --> API["/api/branding/active/\nEndpoint Público"]
    API --> BOOT["bootstrapTheme()\nmain.tsx"]
    BOOT --> TOKENS["applyTheme()\nCSS Custom Properties\n:root { --color-primary }"]
    TOKENS --> TW["Tailwind CSS\nbg-primary\ntext-primary\nhover:bg-primary-dark"]
    TW --> UI["Componentes UI\nButton, Card, Badge\nHeader, Sidebar, Login"]
    ADMIN["ThemeAdminPanel\nColor Picker + Preview"] --> API2["/api/branding/sede/\nPUT (admin_sede)"]
    API2 --> DB
    API2 -->|invalida| REDIS
```

---

*Documento generado el 2026-11-27. Es la fuente de verdad para el diseño e implementación del sistema de temas y Design System del SCGV.*
