export type ThemeMode = 'light' | 'dark' | 'system';
export type BorderRadiusPreset = 'sm' | 'md' | 'lg';
export type VisualDensity = 'compact' | 'spacious';

export interface UserThemePreferences {
  preset_id: string;
  mode: ThemeMode;
  primary_color: string;
  border_radius: BorderRadiusPreset;
  density: VisualDensity;
}

export interface ThemePreset {
  id: string;
  name: string;
  description: string;
  primary: string;
  secondary: string;
  lightSurface?: string;
  lightCard?: string;
  darkSurface?: string;
  darkCard?: string;
}

export const DEFAULT_USER_THEME: UserThemePreferences = {
  preset_id: 'corporate-blue',
  mode: 'system',
  primary_color: '#1e3a8a',
  border_radius: 'md',
  density: 'spacious',
};

export const THEME_PRESETS: ThemePreset[] = [
  {
    id: 'corporate-blue',
    name: 'Corporativo Azul',
    description: 'Sobriedad institucional y alto contraste',
    primary: '#1e3a8a',
    secondary: '#3b82f6',
  },
  {
    id: 'emerald',
    name: 'Esmeralda',
    description: 'Operación fresca y legible en garita',
    primary: '#047857',
    secondary: '#10b981',
  },
  {
    id: 'warm-amber',
    name: 'Ámbar Cálido',
    description: 'Energía cálida y visibilidad en recepción',
    primary: '#b45309',
    secondary: '#f59e0b',
  },
  {
    id: 'tech-violet',
    name: 'Violeta Tech',
    description: 'Estética moderna de alta tecnología',
    primary: '#6d28d9',
    secondary: '#8b5cf6',
  },
  {
    id: 'sepia-reading',
    name: 'Sepia Lectura',
    description: 'Confort visual prolongado para bitácoras',
    primary: '#7c4a2d',
    secondary: '#c2855a',
    lightSurface: '#f7f1e8',
    lightCard: '#fffcf7',
    darkSurface: '#181411',
    darkCard: '#241e19',
  },
];

function hexToRgb(hex: string): { r: number; g: number; b: number } {
  const clean = hex.replace('#', '').padEnd(6, '0').slice(0, 6);
  const num = parseInt(clean, 16);
  return {
    r: (num >> 16) & 255,
    g: (num >> 8) & 255,
    b: num & 255,
  };
}

function rgbToHex(r: number, g: number, b: number): string {
  const clamp = (v: number) => Math.max(0, Math.min(255, Math.round(v)));
  return `#${((1 << 24) + (clamp(r) << 16) + (clamp(g) << 8) + clamp(b)).toString(16).slice(1)}`;
}

function mixHex(hexA: string, hexB: string, weightA: number): string {
  const a = hexToRgb(hexA);
  const b = hexToRgb(hexB);
  const wB = 1 - weightA;
  return rgbToHex(a.r * weightA + b.r * wB, a.g * weightA + b.g * wB, a.b * weightA + b.b * wB);
}

/**
 * Calcula la luminancia relativa WCAG 2.1 (0.0 oscuro - 1.0 claro)
 */
export function getRelativeLuminance(hex: string): number {
  const { r, g, b } = hexToRgb(hex);
  const toLinear = (c: number) => {
    const s = c / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  };
  return 0.2126 * toLinear(r) + 0.7152 * toLinear(g) + 0.0722 * toLinear(b);
}

/**
 * Retorna texto claro u oscuro garantizando contraste WCAG sobre el color de fondo dado.
 */
export function getContrastText(bgHex: string): '#ffffff' | '#0f172a' {
  const lum = getRelativeLuminance(bgHex);
  return lum > 0.35 ? '#0f172a' : '#ffffff';
}

export function resolveSystemDark(mode: ThemeMode): boolean {
  if (mode === 'dark') return true;
  if (mode === 'light') return false;
  if (typeof window !== 'undefined' && typeof window.matchMedia === 'function') {
    return window.matchMedia('(prefers-color-scheme: dark)').matches;
  }
  return false;
}

export function generateHarmonicPalette(primaryHex: string, isDark: boolean, presetId?: string) {
  const preset = THEME_PRESETS.find((p) => p.id === presetId);
  const primary = /^#[0-9a-fA-F]{6}$/.test(primaryHex) ? primaryHex : '#1e3a8a';
  const secondary = preset?.secondary || mixHex(primary, '#ffffff', 0.72);
  const onPrimary = getContrastText(primary);

  if (isDark) {
    // Regla: Prohibido usar negro puro (#000000). Tono profundo con ligero tinte del color primario.
    const surface = preset?.darkSurface || mixHex(primary, '#0f172a', 0.08);
    const surfaceCard = preset?.darkCard || mixHex(primary, '#1a2336', 0.10);
    const surfaceHover = mixHex(surfaceCard, '#ffffff', 0.92);
    const border = mixHex(surfaceCard, '#94a3b8', 0.78);
    const borderStrong = mixHex(surfaceCard, '#cbd5e1', 0.65);

    return {
      primary,
      primaryHover: mixHex(primary, '#ffffff', 0.85),
      primaryLight: mixHex(primary, surfaceCard, 0.28),
      secondary,
      onPrimary,
      surface,
      surfaceCard,
      surfaceHover,
      textPrimary: '#f1f5f9',
      textSecondary: '#cbd5e1',
      textTertiary: '#94a3b8',
      border,
      borderStrong,
    };
  }

  const surface = preset?.lightSurface || mixHex(primary, '#f8fafc', 0.03);
  const surfaceCard = preset?.lightCard || '#ffffff';
  const surfaceHover = mixHex(primary, '#f1f5f9', 0.05);
  const border = mixHex(primary, '#e2e8f0', 0.08);
  const borderStrong = mixHex(primary, '#cbd5e1', 0.12);

  return {
    primary,
    primaryHover: mixHex(primary, '#0f172a', 0.8),
    primaryLight: mixHex(primary, '#ffffff', 0.15),
    secondary,
    onPrimary,
    surface,
    surfaceCard,
    surfaceHover,
    textPrimary: '#0f172a',
    textSecondary: '#475569',
    textTertiary: '#64748b',
    border,
    borderStrong,
  };
}

const RADIUS_MAP: Record<BorderRadiusPreset, { sm: string; md: string; lg: string; xl: string; xxl: string }> = {
  sm: { sm: '2px', md: '4px', lg: '4px', xl: '4px', xxl: '6px' },
  md: { sm: '4px', md: '8px', lg: '10px', xl: '12px', xxl: '16px' },
  lg: { sm: '8px', md: '14px', lg: '16px', xl: '20px', xxl: '24px' },
};

export function applyUserThemeToDocument(prefs: UserThemePreferences): boolean {
  const isDark = resolveSystemDark(prefs.mode);
  const pal = generateHarmonicPalette(prefs.primary_color, isDark, prefs.preset_id);
  const radii = RADIUS_MAP[prefs.border_radius] || RADIUS_MAP.md;
  const root = document.documentElement;

  root.setAttribute('data-theme', isDark ? 'dark' : 'light');
  root.setAttribute('data-density', prefs.density || 'spacious');
  root.classList.toggle('dark', isDark);

  root.style.setProperty('--color-primary', pal.primary);
  root.style.setProperty('--color-primary-hover', pal.primaryHover);
  root.style.setProperty('--color-primary-light', pal.primaryLight);
  root.style.setProperty('--color-secondary', pal.secondary);
  root.style.setProperty('--color-text-on-primary', pal.onPrimary);
  root.style.setProperty('--color-background', pal.surface);
  root.style.setProperty('--color-surface', pal.surface);
  root.style.setProperty('--color-surface-card', pal.surfaceCard);
  root.style.setProperty('--color-surface-hover', pal.surfaceHover);
  root.style.setProperty('--color-text', pal.textPrimary);
  root.style.setProperty('--color-text-primary', pal.textPrimary);
  root.style.setProperty('--color-text-secondary', pal.textSecondary);
  root.style.setProperty('--color-text-tertiary', pal.textTertiary);
  root.style.setProperty('--color-border', pal.border);
  root.style.setProperty('--color-border-strong', pal.borderStrong);

  root.style.setProperty('--radius-sm', radii.sm);
  root.style.setProperty('--radius-md', radii.md);
  root.style.setProperty('--radius-lg', radii.lg);
  root.style.setProperty('--radius-xl', radii.xl);
  root.style.setProperty('--radius-2xl', radii.xxl);

  return isDark;
}
