/**
 * Branding Configuration Types for White-Label Theming
 * Used across ThemeContext, API services, and components
 */

/**
 * Color palette for organization branding
 */
export interface BrandingColors {
  primario: string;
  secundario: string;
  acento: string;
  fondo: string;
  texto: string;
}

/**
 * Complete branding configuration from API
 */
export interface BrandingConfig {
  nombre_corto: string;
  nombre_completo: string;
  logo_url: string;
  favicon_url: string;
  colores: BrandingColors;
  fuente_url: string;
}

/**
 * Internal theme tokens derived from branding config
 * Maps API response to CSS custom properties
 */
export interface ThemeTokens {
  colorPrimary: string;
  colorSecondary: string;
  colorAccent: string;
  colorBackground: string;
  colorText: string;
  colorBorder: string;
  colorSurface: string;
  colorSurfaceCard: string;
  colorTextPrimary: string;
  colorTextSecondary: string;
  colorDanger: string;
  colorSuccess: string;
  colorWarning: string;
  fontFamily: string;
  fontUrl: string;
  nombreOrganizacion: string;
  nombreSistema: string;
  urlLogo: string;
  urlFavicon: string;
}

/**
 * Theme context value provided to consumers
 */
export interface ThemeContextValue {
  branding: BrandingConfig | null;
  tokens: ThemeTokens | null;
  loading: boolean;
  error: Error | null;
  applyTheme: (branding?: BrandingConfig) => void;
  refreshTheme: () => Promise<void>;
}

/**
 * Default fallback theme tokens when API fails
 */
export const DEFAULT_THEME_TOKENS: ThemeTokens = {
  colorPrimary: '#1e3a8a',
  colorSecondary: '#3b82f6',
  colorAccent: '#06b6d4',
  colorBackground: '#f8fafc',
  colorText: '#0f172a',
  colorBorder: '#e2e8f0',
  colorSurface: '#f8fafc',
  colorSurfaceCard: '#ffffff',
  colorTextPrimary: '#0f172a',
  colorTextSecondary: '#64748b',
  colorDanger: '#ef4444',
  colorSuccess: '#10b981',
  colorWarning: '#f59e0b',
  fontFamily: 'Inter, system-ui, -apple-system, sans-serif',
  fontUrl: 'https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap',
  nombreOrganizacion: 'Hidroven',
  nombreSistema: 'SCGV',
  urlLogo: '',
  urlFavicon: '',
};

/**
 * Default fallback branding config
 */
export const DEFAULT_BRANDING_CONFIG: BrandingConfig = {
  nombre_corto: 'SCGV',
  nombre_completo: 'Sistema de Control y Gestión de Visitantes',
  logo_url: '',
  favicon_url: '',
  colores: {
    primario: '#1e3a8a',
    secundario: '#3b82f6',
    acento: '#06b6d4',
    fondo: '#f8fafc',
    texto: '#0f172a',
  },
  fuente_url: 'https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap',
};

/**
 * Cache entry for localStorage
 */
export interface ThemeCacheEntry {
  branding: BrandingConfig;
  tokens: ThemeTokens;
  timestamp: number;
}

/**
 * Cache TTL in milliseconds (24 hours)
 */
export const CACHE_TTL_MS = 24 * 60 * 60 * 1000;

/**
 * CSS Custom Property names mapping
 */
export const CSS_VARIABLES = {
  colorPrimary: '--color-primary',
  colorSecondary: '--color-secondary',
  colorAccent: '--color-accent',
  colorBackground: '--color-background',
  colorText: '--color-text',
  colorBorder: '--color-border',
  colorSurface: '--color-surface',
  colorSurfaceCard: '--color-surface-card',
  colorTextPrimary: '--color-text-primary',
  colorTextSecondary: '--color-text-secondary',
  colorDanger: '--color-danger',
  colorSuccess: '--color-success',
  colorWarning: '--color-warning',
  fontFamily: '--font-family',
} as const;