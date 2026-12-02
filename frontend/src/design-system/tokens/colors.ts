/**
 * Design System - Color Tokens
 * Tokens semánticos para el sistema SCGV
 * Basado en la identidad visual de Hidroven/SCGV
 */

export const colorTokens = {
  // === COLORES PRIMARIOS (Azul Hidroven) ===
  primary: {
    50: '#EFF6FF',
    100: '#DBEAFE',
    200: '#BFDBFE',
    300: '#93C5FD',
    400: '#60A5FA',
    500: '#3B82F6',
    600: '#2563EB',
    700: '#1D4ED8',
    800: '#1E40AF',
    900: '#1E3A8A',
    950: '#172554',
    DEFAULT: '#1E3A8A',
    hover: '#1E40AF',
    light: '#DBEAFE',
    text: '#FFFFFF',
    onPrimary: '#FFFFFF',
  },

  // === COLORES SECUNDARIOS ===
  secondary: {
    50: '#F0FDF4',
    100: '#DCFCE7',
    200: '#BBF7D0',
    300: '#86EFAC',
    400: '#4ADE80',
    500: '#22C55E',
    600: '#16A34A',
    700: '#15803D',
    800: '#166534',
    900: '#14532D',
    DEFAULT: '#10B981',
    hover: '#059669',
    light: '#D1FAE5',
    text: '#065F46',
  },

  // === COLORES DE ACENTO (Dorado/Ámbar) ===
  accent: {
    50: '#FFFBEB',
    100: '#FEF3C7',
    200: '#FDE68A',
    300: '#FCD34D',
    400: '#FBBF24',
    500: '#F59E0B',
    600: '#D97706',
    700: '#B45309',
    800: '#92400E',
    900: '#78350F',
    DEFAULT: '#F59E0B',
    hover: '#D97706',
    light: '#FEF3C7',
    text: '#92400E',
  },

  // === COLORES SEMÁNTICOS ===
  success: {
    50: '#F0FDF4',
    100: '#DCFCE7',
    200: '#BBF7D0',
    300: '#86EFAC',
    400: '#4ADE80',
    500: '#22C55E',
    600: '#16A34A',
    700: '#15803D',
    800: '#166534',
    900: '#14532D',
    DEFAULT: '#10B981',
    light: '#D1FAE5',
    text: '#065F46',
  },

  warning: {
    50: '#FFFBEB',
    100: '#FEF3C7',
    200: '#FDE68A',
    300: '#FCD34D',
    400: '#FBBF24',
    500: '#F59E0B',
    600: '#D97706',
    700: '#B45309',
    800: '#92400E',
    900: '#78350F',
    DEFAULT: '#F59E0B',
    light: '#FEF3C7',
    text: '#92400E',
  },

  danger: {
    50: '#FEF2F2',
    100: '#FEE2E2',
    200: '#FECACA',
    300: '#FCA5A5',
    400: '#F87171',
    500: '#EF4444',
    600: '#DC2626',
    700: '#B91C1C',
    800: '#991B1B',
    900: '#7F1D1D',
    DEFAULT: '#EF4444',
    light: '#FEE2E2',
    text: '#991B1B',
  },

  info: {
    50: '#EFF6FF',
    100: '#DBEAFE',
    200: '#BFDBFE',
    300: '#93C5FD',
    400: '#60A5FA',
    500: '#3B82F6',
    600: '#2563EB',
    700: '#1D4ED8',
    800: '#1E40AF',
    900: '#1E3A8A',
    DEFAULT: '#3B82F6',
    light: '#DBEAFE',
    text: '#1E3A8A',
  },

  // === NEUTROS / SUPERFICIES ===
  neutral: {
    0: '#FFFFFF',
    50: '#FAFAFA',
    100: '#F5F5F5',
    200: '#E5E5E5',
    300: '#D4D4D4',
    400: '#A3A3A3',
    500: '#737373',
    600: '#525252',
    700: '#404040',
    800: '#262626',
    900: '#171717',
    950: '#0A0A0A',
  },

  // === SUPERFICIES ===
  surface: {
    DEFAULT: '#FFFFFF',
    card: '#F8FAFC',
    hover: '#F1F5F9',
    active: '#E2E8F0',
    border: '#E2E8F0',
    divider: '#E2E8F0',
  },

  // === TEXTOS ===
  text: {
    primary: '#1E293B',      // slate-900
    secondary: '#475569',    // slate-600
    tertiary: '#64748B',     // slate-500
    quaternary: '#94A3B8',   // slate-400
    inverse: '#FFFFFF',
    disabled: '#94A3B8',     // slate-400
    link: '#2563EB',         // blue-600
    linkHover: '#1D4ED8',    // blue-700
  },

  // === BORDES ===
  border: {
    DEFAULT: '#E2E8F0',      // slate-200
    light: '#F1F5F9',        // slate-100
    dark: '#CBD5E1',         // slate-300
    focus: '#3B82F6',        // blue-500
    error: '#EF4444',        // red-500
    success: '#22C55E',      // green-500
    warning: '#F59E0B',      // amber-500
  },

  // === ESTADOS ===
  state: {
    hover: 'rgba(0, 0, 0, 0.04)',
    active: 'rgba(0, 0, 0, 0.08)',
    focus: 'rgba(59, 130, 246, 0.25)',
    selected: 'rgba(59, 130, 246, 0.12)',
    disabled: 'rgba(0, 0, 0, 0.08)',
  },
} as const;

export type ColorTokens = typeof colorTokens;

// Utilidades para acceso tipado
export const colors = colorTokens;

// Helper para obtener color con opacidad
export const withOpacity = (color: string, opacity: number): string => {
  const hex = color.replace('#', '');
  const r = parseInt(hex.slice(0, 2), 16);
  const g = parseInt(hex.slice(2, 4), 16);
  const b = parseInt(hex.slice(4, 6), 16);
  return `rgba(${r}, ${g}, ${b}, ${opacity})`;
};

// CSS Variables generadas automáticamente
export const cssVariables = {
  // Colores principales
  '--color-primary': colorTokens.primary.DEFAULT,
  '--color-primary-hover': colorTokens.primary.hover,
  '--color-primary-light': colorTokens.primary.light,
  '--color-primary-text': colorTokens.primary.text,

  '--color-secondary': colorTokens.secondary.DEFAULT,
  '--color-secondary-hover': colorTokens.secondary.hover,
  '--color-secondary-light': colorTokens.secondary.light,
  '--color-secondary-text': colorTokens.secondary.text,

  '--color-accent': colorTokens.accent.DEFAULT,
  '--color-accent-hover': colorTokens.accent.hover,
  '--color-accent-light': colorTokens.accent.light,
  '--color-accent-text': colorTokens.accent.text,

  '--color-success': colorTokens.success.DEFAULT,
  '--color-success-light': colorTokens.success.light,
  '--color-success-text': colorTokens.success.text,

  '--color-warning': colorTokens.warning.DEFAULT,
  '--color-warning-light': colorTokens.warning.light,
  '--color-warning-text': colorTokens.warning.text,

  '--color-danger': colorTokens.danger.DEFAULT,
  '--color-danger-light': colorTokens.danger.light,
  '--color-danger-text': colorTokens.danger.text,

  '--color-info': colorTokens.info.DEFAULT,
  '--color-info-light': colorTokens.info.light,
  '--color-info-text': colorTokens.info.text,

  // Superficies
  '--color-surface': colorTokens.surface.DEFAULT,
  '--color-surface-card': colorTokens.surface.card,
  '--color-surface-hover': colorTokens.surface.hover,
  '--color-border': colorTokens.border.DEFAULT,
  '--color-border-light': colorTokens.border.light,
  '--color-border-dark': colorTokens.border.dark,

  // Textos
  '--color-text-primary': colorTokens.text.primary,
  '--color-text-secondary': colorTokens.text.secondary,
  '--color-text-tertiary': colorTokens.text.tertiary,
  '--color-text-inverse': colorTokens.text.inverse,
  '--color-text-link': colorTokens.text.link,
  '--color-text-link-hover': colorTokens.text.linkHover,

  // Estados
  '--color-state-hover': colorTokens.state.hover,
  '--color-state-active': colorTokens.state.active,
  '--color-state-focus': colorTokens.state.focus,
  '--color-state-selected': colorTokens.state.selected,
  '--color-state-disabled': colorTokens.state.disabled,
} as const;

export type ColorCSSVariables = typeof cssVariables;

// Utilidad para inyectar variables CSS en :root
export function injectCSSVariables(): void {
  if (typeof document === 'undefined') return;

  const root = document.documentElement;
  Object.entries(cssVariables).forEach(([key, value]) => {
    root.style.setProperty(key, value);
  });
}

// Helper para usar en componentes
export const useColorTokens = () => colorTokens;

export default colorTokens;