/**
 * Design System - Typography Tokens
 * Sistema tipográfico basado en escala modular
 * Fuente principal: Inter (Google Fonts)
 */

export const typography = {
  // === FAMILIAS TIPOGRÁFICAS ===
  fontFamily: {
    // Fuentes principales
    sans: 'Inter, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif',
    mono: 'JetBrains Mono, Fira Code, Consolas, "Liberation Mono", Menlo, monospace',
    display: 'Inter, system-ui, -apple-system, sans-serif',

    // Fallbacks
    sansFallback: 'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
    monoFallback: 'SF Mono, Fira Code, Consolas, "Liberation Mono", monospace',
  },

  // === TAMAÑOS DE FUENTE (Escala modular 1.25) ===
  fontSize: {
    // Escala base: 1rem = 16px, ratio 1.25
    '2xs': '0.625rem',    // 10px
    xs: '0.75rem',        // 12px
    sm: '0.875rem',       // 14px
    base: '1rem',         // 16px
    lg: '1.125rem',       // 18px
    xl: '1.25rem',        // 20px
    '2xl': '1.5rem',      // 24px
    '3xl': '1.875rem',    // 30px
    '4xl': '2.25rem',     // 36px
    '5xl': '3rem',        // 48px
    '6xl': '3.75rem',     // 60px
    '7xl': '4.5rem',      // 72px
    '8xl': '6rem',        // 96px
    '9xl': '8rem',        // 128px

    // Aliases semánticos
    display: '4.5rem',      // 72px - Para hero/heroines
    h1: '3rem',             // 48px - Títulos principales
    h2: '2.25rem',          // 36px - Secciones principales
    h3: '1.5rem',           // 24px - Subsecciones
    h4: '1.25rem',          // 20px - Sub-subsecciones
    h5: '1.125rem',         // 18px - Cards, widgets
    h6: '1rem',             // 16px - Tablas, listas
    body: '1rem',           // 16px - Texto base
    bodySm: '0.875rem',     // 14px - Texto secundario
    bodyXs: '0.8125rem',    // 13px - Captions, helper text
    caption: '0.75rem',     // 12px - Timestamps, metadata
    overline: '0.75rem',    // 12px - Labels, badges
    button: '0.875rem',     // 14px - Botones
    buttonSm: '0.8125rem',  // 13px - Botones pequeños
    buttonLg: '1rem',       // 16px - Botones grandes
    input: '1rem',          // 16px - Inputs
    code: '0.875rem',       // 14px - Código inline
    codeBlock: '0.8125rem', // 13px - Bloques de código
  } as const,

  // === PESOS DE FUENTE ===
  fontWeight: {
    thin: 100,
    extraLight: 200,
    light: 300,
    normal: 400,
    medium: 500,
    semibold: 600,
    bold: 700,
    extrabold: 800,
    black: 900,

    // Aliases semánticos
    hairline: 100,
    regular: 400,
    demiBold: 600,
    heavy: 800,
  } as const,

  // === ALTURA DE LÍNEA ===
  lineHeight: {
    none: 1,
    tight: 1.1,       // Títulos grandes
    snug: 1.25,       // Títulos
    normal: 1.5,      // Texto base
    relaxed: 1.625,   // Texto largo, párrafos
    loose: 1.75,      // Textos largos, artículos
    loose2: 2,        // Espaciado amplio
  },

  // === ESPACIADO DE LETRAS (Tracking) ===
  letterSpacing: {
    tighter: '-0.05em',
    tight: '-0.025em',
    normal: '0',
    wide: '0.025em',
    wider: '0.05em',
    widest: '0.1em',
    heading: '-0.025em',
    body: '0',
    caption: '0.025em',
  },

  // === FUENTES PREDEFINIDAS (Google Fonts) ===
  fonts: {
    // Fuentes disponibles para carga dinámica
    inter: {
      name: 'Inter',
      weights: [300, 400, 500, 600, 700],
      subsets: ['latin', 'latin-ext'],
      url: 'https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap',
      fallback: 'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
    },
    interTight: {
      name: 'Inter Tight',
      weights: [400, 500, 600, 700],
      subsets: ['latin'],
      url: 'https://fonts.googleapis.com/css2?family=Inter+Tight:wght@400;500;600;700&display=swap',
    },
    roboto: {
      name: 'Roboto',
      weights: [300, 400, 500, 700],
      subsets: ['latin', 'latin-ext'],
      url: 'https://fonts.googleapis.com/css2?family=Roboto:wght@300;400;500;700&display=swap',
    },
    sourceSans: {
      name: 'Source Sans 3',
      weights: [300, 400, 500, 600, 700],
      subsets: ['latin', 'latin-ext'],
      url: 'https://fonts.googleapis.com/css2?family=Source+Sans+3:wght@300;400;500;600;700&display=swap',
    },
    jetbrainsMono: {
      name: 'JetBrains Mono',
      weights: [400, 500, 600, 700],
      subsets: ['latin'],
      url: 'https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600;700&display=swap',
    },
  },

  // === ESTILOS PREDEFINIDOS (Text Styles) ===
  textStyles: {
    // Display / Hero
    displayLarge: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '4.5rem',      // 72px
      fontWeight: 700,
      lineHeight: 1.1,
      letterSpacing: '-0.02em',
    },
    displayMedium: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '3.75rem',     // 60px
      fontWeight: 700,
      lineHeight: 1.1,
      letterSpacing: '-0.02em',
    },
    displaySmall: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '3rem',        // 48px
      fontWeight: 700,
      lineHeight: 1.2,
      letterSpacing: '-0.01em',
    },

    // Headlines
    headlineLarge: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '3rem',        // 48px
      fontWeight: 700,
      lineHeight: 1.2,
      letterSpacing: '-0.01em',
    },
    headlineMedium: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '2.25rem',     // 36px
      fontWeight: 600,
      lineHeight: 1.25,
      letterSpacing: '-0.01em',
    },
    headlineSmall: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '1.875rem',    // 30px
      fontWeight: 600,
      lineHeight: 1.3,
      letterSpacing: '0',
    },

    // Titles
    titleLarge: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '1.5rem',      // 24px
      fontWeight: 600,
      lineHeight: 1.3,
      letterSpacing: '0',
    },
    titleMedium: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '1.125rem',    // 18px
      fontWeight: 600,
      lineHeight: 1.4,
      letterSpacing: '0.01em',
    },
    titleSmall: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '1rem',        // 16px
      fontWeight: 600,
      lineHeight: 1.4,
      letterSpacing: '0.01em',
    },

    // Body
    bodyLarge: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '1rem',        // 16px
      fontWeight: 400,
      lineHeight: 1.5,
      letterSpacing: '0',
    },
    bodyMedium: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '0.875rem',    // 14px
      fontWeight: 400,
      lineHeight: 1.5,
      letterSpacing: '0',
    },
    bodySmall: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '0.8125rem',   // 13px
      fontWeight: 400,
      lineHeight: 1.5,
      letterSpacing: '0.01em',
    },

    // Labels / UI
    labelLarge: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '0.875rem',    // 14px
      fontWeight: 500,
      lineHeight: 1.4,
      letterSpacing: '0.01em',
    },
    labelMedium: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '0.8125rem',   // 13px
      fontWeight: 500,
      lineHeight: 1.4,
      letterSpacing: '0.02em',
    },
    labelSmall: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '0.75rem',     // 12px
      fontWeight: 500,
      lineHeight: 1.4,
      letterSpacing: '0.03em',
    },

    // Code
    codeInline: {
      fontFamily: 'JetBrains Mono, Fira Code, Consolas, monospace',
      fontSize: '0.875rem',    // 14px
      fontWeight: 400,
      lineHeight: 1.5,
      letterSpacing: '0',
    },
    codeBlock: {
      fontFamily: 'JetBrains Mono, Fira Code, Consolas, monospace',
      fontSize: '0.8125rem',   // 13px
      fontWeight: 400,
      lineHeight: 1.6,
      letterSpacing: '0',
    },

    // Button
    buttonLarge: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '1rem',        // 16px
      fontWeight: 600,
      lineHeight: 1.5,
      letterSpacing: '0.01em',
    },
    buttonMedium: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '0.875rem',    // 14px
      fontWeight: 600,
      lineHeight: 1.5,
      letterSpacing: '0.01em',
    },
    buttonSmall: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '0.8125rem',   // 13px
      fontWeight: 600,
      lineHeight: 1.5,
      letterSpacing: '0.01em',
    },

    // Navigation
    navLink: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '0.875rem',    // 14px
      fontWeight: 500,
      lineHeight: 1.5,
      letterSpacing: '0.01em',
    },
    navLinkActive: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '0.875rem',
      fontWeight: 600,
      lineHeight: 1.5,
      letterSpacing: '0.01em',
    },

    // Data / Numbers
    numberLarge: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '3rem',        // 48px
      fontWeight: 700,
      lineHeight: 1.1,
      letterSpacing: '-0.02em',
      fontVariantNumeric: 'tabular-nums',
    },
    numberMedium: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '1.5rem',      // 24px
      fontWeight: 600,
      lineHeight: 1.25,
      letterSpacing: '-0.01em',
      fontVariantNumeric: 'tabular-nums',
    },
    numberSmall: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '1rem',        // 16px
      fontWeight: 600,
      lineHeight: 1.5,
      letterSpacing: '0',
      fontVariantNumeric: 'tabular-nums',
    },

    // Metadata / Timestamp
    timestamp: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '0.75rem',     // 12px
      fontWeight: 400,
      lineHeight: 1.5,
      letterSpacing: '0.02em',
      color: 'var(--color-text-tertiary)',
    },
    metadata: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: '0.75rem',     // 12px
      fontWeight: 400,
      lineHeight: 1.5,
      letterSpacing: '0.02em',
      color: 'var(--color-text-tertiary)',
    },
  } as const,

  // === RESPONSIVE TYPOGRAPHY ===
  responsive: {
    // Breakpoints donde cambian los tamaños
    breakpoints: {
      sm: '640px',
      md: '768px',
      lg: '1024px',
      xl: '1280px',
      '2xl': '1536px',
    },

    // Ajustes responsivos para headings
    responsiveScale: {
      h1: { base: '3rem', sm: '3.5rem', lg: '4rem' },
      h2: { base: '2.25rem', sm: '2.5rem', lg: '3rem' },
      h3: { base: '1.5rem', sm: '1.75rem', lg: '2rem' },
      h4: { base: '1.25rem', sm: '1.375rem', lg: '1.5rem' },
      body: { base: '1rem', sm: '1rem', lg: '1.125rem' },
    },
  },

  // === CSS VARIABLES ===
  cssVariables: {
    // Font families
    '--font-family-sans': 'Inter, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
    '--font-family-mono': 'JetBrains Mono, Fira Code, Consolas, "Liberation Mono", Menlo, monospace',
    '--font-family-display': 'Inter, system-ui, sans-serif',

    // Font sizes
    '--font-size-2xs': '0.625rem',     // 10px
    '--font-size-xs': '0.75rem',       // 12px
    '--font-size-sm': '0.875rem',      // 14px
    '--font-size-base': '1rem',        // 16px
    '--font-size-lg': '1.125rem',      // 18px
    '--font-size-xl': '1.25rem',       // 20px
    '--font-size-2xl': '1.5rem',       // 24px
    '--font-size-3xl': '1.875rem',     // 30px
    '--font-size-4xl': '2.25rem',      // 36px
    '--font-size-5xl': '3rem',         // 48px
    '--font-size-6xl': '3.75rem',      // 60px

    // Semantic aliases
    '--font-size-display': '4.5rem',
    '--font-size-h1': '3rem',
    '--font-size-h2': '2.25rem',
    '--font-size-h3': '1.5rem',
    '--font-size-h4': '1.25rem',
    '--font-size-h5': '1.125rem',
    '--font-size-h6': '1rem',
    '--font-size-body': '1rem',
    '--font-size-body-sm': '0.875rem',
    '--font-size-body-xs': '0.8125rem',
    '--font-size-caption': '0.75rem',
    '--font-size-overline': '0.75rem',
    '--font-size-button': '0.875rem',
    '--font-size-button-sm': '0.8125rem',
    '--font-size-button-lg': '1rem',
    '--font-size-input': '1rem',
    '--font-size-code': '0.875rem',
    '--font-size-code-block': '0.8125rem',

    // Font weights
    '--font-weight-thin': '100',
    '--font-weight-extralight': '200',
    '--font-weight-light': '300',
    '--font-weight-normal': '400',
    '--font-weight-medium': '500',
    '--font-weight-semibold': '600',
    '--font-weight-bold': '700',
    '--font-weight-extrabold': '800',
    '--font-weight-black': '900',

    // Line heights
    '--line-height-none': '1',
    '--line-height-tight': '1.1',
    '--line-height-snug': '1.25',
    '--line-height-normal': '1.5',
    '--line-height-relaxed': '1.625',
    '--line-height-loose': '2',

    // Letter spacing
    '--letter-spacing-tighter': '-0.05em',
    '--letter-spacing-tight': '-0.025em',
    '--letter-spacing-normal': '0',
    '--letter-spacing-wide': '0.025em',
    '--letter-spacing-wider': '0.05em',
    '--letter-spacing-widest': '0.1em',
  },
} as const;

export type TypographyTokens = typeof typography;

export const cssVariables = typography.cssVariables;

// CSS Variables para inyección en :root
export function injectTypographyCSSVariables(): void {
  if (typeof document === 'undefined') return;

  const root = document.documentElement;
  const vars = typography.cssVariables;

  Object.entries(vars).forEach(([key, value]) => {
    root.style.setProperty(key, value);
  });
}

// Utilidades
export const getFontSize = (key: keyof typeof typography.fontSize) => typography.fontSize[key];
export const getFontWeight = (key: keyof typeof typography.fontWeight) => typography.fontWeight[key];
export const getLineHeight = (key: keyof typeof typography.lineHeight) => typography.lineHeight[key];

export default typography;