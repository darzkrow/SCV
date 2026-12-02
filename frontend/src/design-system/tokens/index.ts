/**
 * Design System - Tokens Index
 * Exporta todos los tokens del sistema de diseño
 */

// Re-export all tokens from individual modules
export { default as colorTokens, withOpacity, injectCSSVariables as injectColorCSSVariables } from './colors';
export type { ColorTokens, ColorCSSVariables } from './colors';

export { default as spacing } from './spacing';
export type { SpacingTokens, SpacingCSSVariables } from './spacing';

export { default as typography, injectTypographyCSSVariables, getFontSize, getFontWeight, getLineHeight } from './typography';
export type { TypographyTokens } from './typography';

export { default as shadows } from './shadows';
export type { ShadowsTokens } from './shadows';

export { default as borderRadius } from './borderRadius';
export type { BorderRadiusTokens } from './borderRadius';

// Export cssVariables individually for injection utility
export { cssVariables as colorCSSVariables } from './colors';
export { cssVariables as spacingCSSVariables } from './spacing';
export { cssVariables as typographyCSSVariables } from './typography';
export { cssVariables as shadowsCSSVariables } from './shadows';
export { cssVariables as borderRadiusCSSVariables } from './borderRadius';

// Utilidades para inyectar todas las variables CSS
export async function injectAllCSSVariables(): Promise<void> {
  if (typeof document === 'undefined') return;

  // Inyectar tipografía
  const { injectTypographyCSSVariables } = await import('./typography');
  injectTypographyCSSVariables();

  // Inyectar variables de color
  const { cssVariables: colorCSSVariables } = await import('./colors');
  Object.entries(colorCSSVariables).forEach(([key, value]) => {
    document.documentElement.style.setProperty(key, value);
  });

  // Inyectar variables de espaciado
  const { cssVariables: spacingCSSVariables } = await import('./spacing');
  Object.entries(spacingCSSVariables).forEach(([key, value]) => {
    document.documentElement.style.setProperty(key, value);
  });

  // Inyectar variables de sombras
  const { cssVariables: shadowsCSSVariables } = await import('./shadows');
  Object.entries(shadowsCSSVariables).forEach(([key, value]) => {
    document.documentElement.style.setProperty(key, value);
  });

  // Inyectar variables de border radius
  const { cssVariables: borderRadiusCSSVariables } = await import('./borderRadius');
  Object.entries(borderRadiusCSSVariables).forEach(([key, value]) => {
    document.documentElement.style.setProperty(key, value);
  });
}

// Inyectar automáticamente al importar (solo en cliente)
if (typeof window !== 'undefined') {
  injectAllCSSVariables().catch(console.error);
}