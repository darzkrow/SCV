/**
 * Design System - Spacing Tokens
 * Sistema de espaciado basado en 4px (base unit)
 * Compatible con Tailwind CSS y CSS Variables
 */

// Unidad base: 4px = 0.25rem
const BASE_UNIT = 4; // px

// Generador de escala de espaciado
const generateSpacing = () => {
  const spacing: Record<string, string> = {};
  for (let i = 0; i <= 100; i++) {
    const value = i * 4; // px
    const rem = value / 16; // rem
    spacing[i] = `${value}px`;
    spacing[`${i}_rem`] = `${rem}rem`;
  }
  return spacing;
};

export const spacing = {
  // Valores base en px
  0: '0px',
  1: '4px',    // 1 * 4px
  2: '8px',    // 2 * 4px
  3: '12px',   // 3 * 4px
  4: '16px',   // 4 * 4px
  5: '20px',   // 5 * 4px
  6: '24px',   // 6 * 4px
  7: '28px',   // 7 * 4px
  8: '32px',   // 8 * 4px
  9: '36px',   // 9 * 4px
  10: '40px',  // 10 * 4px
  11: '44px',
  12: '48px',
  14: '56px',
  16: '64px',
  20: '80px',
  24: '96px',
  28: '112px',
  32: '128px',
  36: '144px',
  40: '160px',
  44: '176px',
  48: '192px',
  52: '208px',
  56: '224px',
  60: '240px',
  64: '256px',
  72: '288px',
  80: '320px',
  96: '384px',

  // Valores en rem (para CSS) - usando strings para evitar conflictos
  '0_5': '0.125rem',  // 2px
  '1_0': '0.25rem',     // 4px
  '1_5': '0.375rem',  // 6px
  '2_0': '0.5rem',      // 8px
  '2_5': '0.625rem',  // 10px
  '3_0': '0.75rem',     // 12px
  '3_5': '0.875rem',  // 14px
  '4_0': '1rem',        // 16px
  '5_0': '1.25rem',     // 20px
  '6_0': '1.5rem',      // 24px
  '7_0': '1.75rem',     // 28px
  '8_0': '2rem',        // 32px
  '10_0': '2.5rem',     // 40px
  '12_0': '3rem',       // 48px
  '16_0': '4rem',       // 64px
  '20_0': '5rem',       // 80px
  '24_0': '6rem',       // 96px
  '28_0': '7rem',       // 112px
  '32_0': '8rem',       // 128px
  '36_0': '9rem',       // 144px
  '40_0': '10rem',      // 160px
  '44_0': '11rem',      // 176px
  '48_0': '12rem',      // 192px
  '52_0': '13rem',      // 208px
  '56_0': '14rem',      // 224px
  '60_0': '15rem',      // 240px
  '64_0': '16rem',      // 256px
  '72_0': '18rem',      // 288px
  '80_0': '20rem',      // 320px
  '96_0': '24rem',      // 384px

  // Aliases semánticos para uso común
  semantic: {
    none: '0',
    px: '1px',
    '0_5': '0.125rem',   // 2px
    '1_0': '0.25rem',      // 4px
    '1_5': '0.375rem',   // 6px
    '2_0': '0.5rem',       // 8px
    '2_5': '0.625rem',   // 10px
    '3_0': '0.75rem',      // 12px
    '3_5': '0.875rem',   // 14px
    '4_0': '1rem',         // 16px
    '5_0': '1.25rem',      // 20px
    '6_0': '1.5rem',       // 24px
    '7_0': '1.75rem',      // 28px
    '8_0': '2rem',         // 32px
    '10_0': '2.5rem',      // 40px
    '12_0': '3rem',        // 48px
    '14_0': '3.5rem',      // 56px
    '16_0': '4rem',        // 64px
    '20_0': '5rem',        // 80px
    '24_0': '6rem',        // 96px
    '28_0': '7rem',        // 112px
    '32_0': '8rem',        // 128px
    '36_0': '9rem',        // 144px
    '40_0': '10rem',       // 160px
    '44_0': '11rem',       // 176px
    '48_0': '12rem',       // 192px
    '52_0': '13rem',       // 208px
    '56_0': '14rem',       // 224px
    '60_0': '15rem',       // 240px
    '64_0': '16rem',       // 256px
    '72_0': '18rem',       // 288px
    '80_0': '20rem',       // 320px
    '96_0': '24rem',       // 384px
  },

  // Aliases semánticos simplificados
  simple: {
    none: '0',
    px: '1px',
    xs: '0.25rem',      // 4px
    sm: '0.5rem',       // 8px
    md: '1rem',         // 16px
    lg: '1.5rem',       // 24px
    xl: '2rem',         // 32px
    '2xl': '3rem',      // 48px
    '3xl': '4rem',      // 64px
    '4xl': '6rem',      // 96px
  },

  // Espaciado para componentes específicos
  component: {
    button: {
      paddingX: { sm: '0.5rem', md: '1rem', lg: '1.5rem' },
      paddingY: { sm: '0.25rem', md: '0.5rem', lg: '0.75rem' },
      gap: { sm: '0.25rem', md: '0.5rem', lg: '0.75rem' },
    },
    input: {
      paddingX: '0.75rem',
      paddingY: { sm: '0.375rem', md: '0.5rem', lg: '0.75rem' },
      gap: '0.5rem',
    },
    card: {
      padding: { sm: '1rem', md: '1.5rem', lg: '2rem' },
      gap: '1rem',
    },
    modal: {
      padding: '1.5rem',
      gap: '1rem',
    },
    modalHeader: {
      padding: '1rem 1.5rem',
    },
    modalBody: {
      padding: '1.5rem',
    },
    modalFooter: {
      padding: '1rem 1.5rem',
      gap: '0.75rem',
    },
    dropdown: {
      padding: '0.25rem',
      itemPadding: '0.5rem 0.75rem',
      gap: '0.125rem',
    },
    table: {
      cellPadding: { sm: '0.5rem 0.75rem', md: '0.75rem 1rem', lg: '1rem 1.5rem' },
      headerPadding: '0.75rem 1rem',
    },
    list: {
      itemPadding: '0.5rem 0.75rem',
      gap: '0.25rem',
    },
    form: {
      fieldGap: '1rem',
      groupGap: '1.5rem',
      sectionGap: '2rem',
    },
    modalSize: {
      maxWidth: { sm: '360px', md: '448px', lg: '560px', xl: '672px', full: '95vw' },
    },
    dropdownSize: {
      width: { sm: '200px', md: '240px', lg: '280px' },
    },
    tooltip: {
      padding: '0.375rem 0.75rem',
      gap: '0.25rem',
    },
    toast: {
      padding: '1rem 1.25rem',
      gap: '0.75rem',
      maxWidth: '400px',
    },
  },
} as const;

export type SpacingTokens = typeof spacing;

// CSS Variables para espaciado
export const spacingCSSVariables = {
  // Base
  '--space-0': '0',
  '--space-px': '1px',
  '--space-0-5': '0.125rem',   // 2px
  '--space-1': '0.25rem',      // 4px
  '--space-1-5': '0.375rem',   // 6px
  '--space-2': '0.5rem',       // 8px
  '--space-2-5': '0.625rem',   // 10px
  '--space-3': '0.75rem',      // 12px
  '--space-3-5': '0.875rem',   // 14px
  '--space-4': '1rem',         // 16px
  '--space-5': '1.25rem',      // 20px
  '--space-6': '1.5rem',       // 24px
  '--space-7': '1.75rem',      // 28px
  '--space-8': '2rem',         // 32px
  '--space-10': '2.5rem',      // 40px
  '--space-12': '3rem',        // 48px
  '--space-16': '4rem',        // 64px
  '--space-20': '5rem',        // 80px
  '--space-24': '6rem',        // 96px

  // Semánticos
  '--space-none': '0',
  '--space-xs': '0.25rem',
  '--space-sm': '0.5rem',
  '--space-md': '1rem',
  '--space-lg': '1.5rem',
  '--space-xl': '2rem',
  '--space-2xl': '3rem',
  '--space-3xl': '4rem',
  '--space-4xl': '6rem',

  // Componentes
  '--space-button-px-sm': '0.5rem',
  '--space-button-px-md': '1rem',
  '--space-button-px-lg': '1.5rem',
  '--space-button-py-sm': '0.25rem',
  '--space-button-py-md': '0.5rem',
  '--space-button-py-lg': '0.75rem',
  '--space-input-px': '0.75rem',
  '--space-input-py-sm': '0.375rem',
  '--space-input-py-md': '0.5rem',
  '--space-input-py-lg': '0.75rem',
  '--space-card-padding-sm': '1rem',
  '--space-card-padding-md': '1.5rem',
  '--space-card-padding-lg': '2rem',
  '--space-modal-padding': '1.5rem',
  '--space-toast-padding': '1rem 1.25rem',
  '--space-toast-gap': '0.75rem',
} as const;

export type SpacingCSSVariables = typeof spacingCSSVariables;

export const cssVariables = spacingCSSVariables;

export default spacing;