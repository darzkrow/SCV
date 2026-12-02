/**
 * Design System - Shadow & Border Radius Tokens
 * Sistema de sombras y bordes redondeados
 */

export const shadows = {
  // === SOMBRAS BASE ===
  none: 'none',
  none_inset: 'inset none',

  // Sombras elevación (Material Design inspired)
  elevation: {
    0: 'none',
    1: '0 1px 2px 0 rgb(0 0 0 / 0.05)',
    2: '0 1px 3px 0 rgb(0 0 0 / 0.1), 0 1px 2px -1px rgb(0 0 0 / 0.1)',
    3: '0 4px 6px -1px rgb(0 0 0 / 0.1), 0 2px 4px -2px rgb(0 0 0 / 0.1)',
    4: '0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -4px rgb(0 0 0 / 0.1)',
    5: '0 20px 25px -5px rgb(0 0 0 / 0.1), 0 8px 10px -6px rgb(0 0 0 / 0.1)',
    6: '0 25px 50px -12px rgb(0 0 0 / 0.25)',
  },

  // === SOMBRAS SEMÁNTICAS ===
  // Para componentes específicos
  card: '0 1px 3px 0 rgb(0 0 0 / 0.1), 0 1px 2px -1px rgb(0 0 0 / 0.1)',
  cardHover: '0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -4px rgb(0 0 0 / 0.1)',
  cardActive: '0 20px 25px -5px rgb(0 0 0 / 0.1), 0 8px 10px -6px rgb(0 0 0 / 0.1)',

  dropdown: '0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -4px rgb(0 0 0 / 0.1)',
  dropdownLarge: '0 20px 25px -5px rgb(0 0 0 / 0.1), 0 8px 10px -6px rgb(0 0 0 / 0.1)',

  modal: '0 25px 50px -12px rgb(0 0 0 / 0.25)',
  modalLarge: '0 25px 50px -12px rgb(0 0 0 / 0.25)',

  tooltip: '0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -4px rgb(0 0 0 / 0.1)',
  tooltipLarge: '0 20px 25px -5px rgb(0 0 0 / 0.1), 0 8px 10px -6px rgb(0 0 0 / 0.1)',

  toast: '0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -4px rgb(0 0 0 / 0.1)',
  toastSuccess: '0 10px 15px -3px rgb(16 185 129 / 0.2), 0 4px 6px -4px rgb(16 185 129 / 0.1)',
  toastError: '0 10px 15px -3px rgb(239 68 68 / 0.2), 0 4px 6px -4px rgb(239 68 68 / 0.1)',
  toastWarning: '0 10px 15px -3px rgb(245 158 11 / 0.2), 0 4px 6px -4px rgb(245 158 11 / 0.1)',

  // Focus rings
  focus: '0 0 0 3px rgb(59 130 246 / 0.4)',
  focusInset: 'inset 0 0 0 3px rgb(59 130 246 / 0.4)',
  focusError: '0 0 0 3px rgb(239 68 68 / 0.4)',
  focusSuccess: '0 0 0 3px rgb(34 197 94 / 0.4)',
  focusWarning: '0 0 0 3px rgb(245 158 11 / 0.4)',

  // Inner shadows
  inset: 'inset 0 2px 4px 0 rgb(0 0 0 / 0.05)',
  insetLarge: 'inset 0 4px 8px 0 rgb(0 0 0 / 0.1)',

  // === SOMBRAS COLOREADAS (para estados) ===
  colored: {
    primary: '0 4px 14px 0 rgb(59 130 246 / 0.4)',
    primaryHover: '0 6px 20px 0 rgb(59 130 246 / 0.5)',
    success: '0 4px 14px 0 rgb(34 197 94 / 0.4)',
    warning: '0 4px 14px 0 rgb(245 158 11 / 0.4)',
    danger: '0 4px 14px 0 rgb(239 68 68 / 0.4)',
    info: '0 4px 14px 0 rgb(59 130 246 / 0.4)',
  },

  // === INNER SHADOWS (para inputs) ===
  inner: 'inset 0 1px 2px 0 rgb(0 0 0 / 0.05)',
  innerFocus: 'inset 0 1px 2px 0 rgb(0 0 0 / 0.1)',
  innerError: 'inset 0 1px 2px 0 rgb(239 68 68 / 0.3)',

  // === CSS VARIABLES ===
  cssVariables: {
    // Elevación
    '--shadow-xs': '0 1px 2px 0 rgb(0 0 0 / 0.05)',
    '--shadow-sm': '0 1px 2px 0 rgb(0 0 0 / 0.05)',
    '--shadow-md': '0 4px 6px -1px rgb(0 0 0 / 0.1), 0 2px 4px -2px rgb(0 0 0 / 0.1)',
    '--shadow-lg': '0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -4px rgb(0 0 0 / 0.1)',
    '--shadow-xl': '0 20px 25px -5px rgb(0 0 0 / 0.1), 0 8px 10px -6px rgb(0 0 0 / 0.1)',
    '--shadow-2xl': '0 25px 50px -12px rgb(0 0 0 / 0.25)',

    // Semánticas
    '--shadow-card': '0 1px 3px 0 rgb(0 0 0 / 0.1), 0 1px 2px -1px rgb(0 0 0 / 0.1)',
    '--shadow-card-hover': '0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -4px rgb(0 0 0 / 0.1)',
    '--shadow-dropdown': '0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -4px rgb(0 0 0 / 0.1)',
    '--shadow-modal': '0 25px 50px -12px rgb(0 0 0 / 0.25)',
    '--shadow-tooltip': '0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -4px rgb(0 0 0 / 0.1)',
    '--shadow-toast': '0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -4px rgb(0 0 0 / 0.1)',

    // Focus rings
    '--focus-ring': '0 0 0 3px rgb(59 130 246 / 0.4)',
    '--focus-ring-inset': 'inset 0 0 0 3px rgb(59 130 246 / 0.4)',
    '--focus-ring-error': '0 0 0 3px rgb(239 68 68 / 0.4)',
    '--focus-ring-success': '0 0 0 3px rgb(34 197 94 / 0.4)',
    '--focus-ring-warning': '0 0 0 3px rgb(245 158 11 / 0.4)',

    // Inner shadows
    '--shadow-inner': 'inset 0 2px 4px 0 rgb(0 0 0 / 0.05)',
    '--shadow-inner-focus': 'inset 0 2px 4px 0 rgb(0 0 0 / 0.1)',
    '--shadow-inner-error': 'inset 0 2px 4px 0 rgb(239 68 68 / 0.3)',
  },
} as const;

export type ShadowsTokens = typeof shadows;

export const cssVariables = shadows.cssVariables;

export default shadows;