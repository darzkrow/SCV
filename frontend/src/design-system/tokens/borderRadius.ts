/**
 * Design System - Border Radius Tokens
 * Sistema de bordes redondeados
 */

export const borderRadius = {
  // === VALORES BASE ===
  none: '0',
  px: '1px',

  // Escala base
  xs: '0.125rem',    // 2px
  sm: '0.25rem',     // 4px
  md: '0.375rem',    // 6px
  lg: '0.5rem',      // 8px
  xl: '0.75rem',     // 12px
  '2xl': '1rem',     // 16px
  '3xl': '1.5rem',   // 24px
  '4xl': '2rem',     // 32px

  // === SEMÁNTICOS ===
  full: '9999px',    // Completamente redondo (píldoras, avatares circulares)

  // === SEMÁNTICOS POR COMPONENTE ===
  component: {
    button: {
      sm: '0.25rem',     // 4px
      md: '0.375rem',    // 6px
      lg: '0.5rem',      // 8px
      xl: '0.75rem',     // 12px
      pill: '9999px',    // Píldora completa
    },
    input: {
      sm: '0.25rem',     // 4px
      md: '0.375rem',    // 6px
      lg: '0.5rem',      // 8px
    },
    inputGroup: {
      first: '0.375rem 0 0 0.375rem',
      middle: '0',
      last: '0 0.375rem 0.375rem 0',
      only: '0.375rem',
    },
    card: {
      sm: '0.5rem',      // 8px
      md: '0.75rem',     // 12px
      lg: '1rem',        // 16px
      xl: '1.5rem',      // 24px
    },
    cardHeader: {
      sm: '0.5rem 0.5rem 0 0',
      md: '0.75rem 0.75rem 0 0',
      lg: '1rem 1rem 0 0',
    },
    modal: {
      sm: '0.5rem',
      md: '0.75rem',
      lg: '1rem',
      xl: '1.5rem',
    },
    modalContent: {
      sm: '0.5rem',
      md: '0.75rem',
      lg: '1rem',
    },
    dropdown: {
      sm: '0.25rem',
      md: '0.375rem',
      lg: '0.5rem',
    },
    dropdownItem: {
      sm: '0.125rem',
      md: '0.25rem',
      lg: '0.375rem',
    },
    dropdownMenu: {
      sm: '0.25rem',
      md: '0.375rem',
      lg: '0.5rem',
    },
    tooltip: {
      sm: '0.25rem',
      md: '0.375rem',
      lg: '0.5rem',
    },
    toast: {
      sm: '0.5rem',
      md: '0.75rem',
      lg: '1rem',
    },
    badge: {
      sm: '0.125rem',
      md: '0.25rem',
      lg: '0.375rem',
      pill: '9999px',
    },
    avatar: {
      sm: '0.25rem',
      md: '0.375rem',
      lg: '0.5rem',
      xl: '0.75rem',
      full: '9999px',
    },
    table: {
      header: '0.5rem',
      cell: '0.375rem',
      row: '0.25rem',
    },
    tabs: {
      trigger: '0.5rem',
      indicator: '0.25rem',
    },
    tabsList: {
      sm: '0.25rem',
      md: '0.375rem',
      lg: '0.5rem',
    },
    progress: {
      sm: '0.125rem',
      md: '0.25rem',
      lg: '0.5rem',
      full: '9999px',
    },
    slider: {
      track: '0.25rem',
      thumb: '9999px',
    },
    switch: {
      track: '9999px',
      thumb: '9999px',
    },
    checkbox: {
      sm: '0.125rem',
      md: '0.1875rem',
      lg: '0.25rem',
    },
    radio: '9999px',
    toggle: '9999px',
    pagination: {
      item: '0.375rem',
      first: '0.375rem 0 0 0.375rem',
      last: '0 0.375rem 0.375rem 0',
      only: '0.375rem',
    },
    breadcrumb: {
      separator: '0.25rem',
    },
    stepper: {
      step: '9999px',
      connector: '0.25rem',
    },
    accordion: {
      trigger: '0.5rem',
      content: '0.5rem',
    },
    dialog: {
      sm: '0.5rem',
      md: '0.75rem',
      lg: '1rem',
      xl: '1.5rem',
    },
    popover: {
      sm: '0.375rem',
      md: '0.5rem',
      lg: '0.75rem',
    },
    popoverContent: {
      sm: '0.375rem',
      md: '0.5rem',
      lg: '0.75rem',
    },
    menu: {
      sm: '0.25rem',
      md: '0.375rem',
      lg: '0.5rem',
    },
    menuItem: {
      sm: '0.125rem',
      md: '0.25rem',
      lg: '0.375rem',
    },
    select: {
      trigger: '0.375rem',
      content: '0.375rem',
      item: '0.25rem',
    },
    combobox: {
      trigger: '0.375rem',
      content: '0.375rem',
      item: '0.25rem',
    },
    datePicker: {
      sm: '0.375rem',
      md: '0.5rem',
      lg: '0.75rem',
    },
    datePickerDay: {
      sm: '0.125rem',
      md: '0.25rem',
      lg: '0.375rem',
    },
    calendar: {
      sm: '0.375rem',
      md: '0.5rem',
      lg: '0.75rem',
    },
    dateRangePicker: {
      sm: '0.375rem',
      md: '0.5rem',
      lg: '0.75rem',
    },
    colorPicker: {
      sm: '0.375rem',
      md: '0.5rem',
      lg: '0.75rem',
    },
    fileUpload: {
      sm: '0.375rem',
      md: '0.5rem',
      lg: '0.75rem',
    },
    fileUploadDropzone: {
      sm: '0.5rem',
      md: '0.75rem',
      lg: '1rem',
    },
    uploadZone: {
      sm: '0.5rem',
      md: '0.75rem',
      lg: '1rem',
    },
    skeleton: {
      sm: '0.125rem',
      md: '0.25rem',
      lg: '0.5rem',
    },
    spinner: {
      sm: '0.25rem',
      md: '0.5rem',
      lg: '1rem',
    },
    progressBar: {
      bar: '0.25rem',
      track: '0.25rem',
      full: '9999px',
    },
    separator: {
      sm: '0.0625rem',
      md: '0.0625rem',
      lg: '0.0625rem',
    },
  },

  // === ALIAS SEMÁNTICOS ===
  semantic: {
    none: '0',
    xs: '0.125rem',    // 2px
    sm: '0.25rem',     // 4px
    md: '0.375rem',    // 6px
    lg: '0.5rem',      // 8px
    xl: '0.75rem',     // 12px
    '2xl': '1rem',     // 16px
    '3xl': '1.5rem',   // 24px
    full: '9999px',
  },

  // === CSS VARIABLES ===
  cssVariables: {
    // Base
    '--radius-none': '0',
    '--radius-px': '1px',
    '--radius-xs': '0.125rem',
    '--radius-sm': '0.25rem',
    '--radius-md': '0.375rem',
    '--radius-lg': '0.5rem',
    '--radius-xl': '0.75rem',
    '--radius-2xl': '1rem',
    '--radius-3xl': '1.5rem',
    '--radius-4xl': '2rem',
    '--radius-full': '9999px',

    // Componentes
    '--radius-button-sm': '0.25rem',
    '--radius-button-md': '0.375rem',
    '--radius-button-lg': '0.5rem',
    '--radius-button-xl': '0.75rem',
    '--radius-button-pill': '9999px',

    '--radius-input-sm': '0.25rem',
    '--radius-input-md': '0.375rem',
    '--radius-input-lg': '0.5rem',

    '--radius-card-sm': '0.5rem',
    '--radius-card-md': '0.75rem',
    '--radius-card-lg': '1rem',
    '--radius-card-xl': '1.5rem',

    '--radius-modal-sm': '0.5rem',
    '--radius-modal-md': '0.75rem',
    '--radius-modal-lg': '1rem',
    '--radius-modal-xl': '1.5rem',

    '--radius-dropdown-sm': '0.25rem',
    '--radius-dropdown-md': '0.375rem',
    '--radius-dropdown-lg': '0.5rem',

    '--radius-tooltip-sm': '0.25rem',
    '--radius-tooltip-md': '0.375rem',
    '--radius-tooltip-lg': '0.5rem',

    '--radius-toast-sm': '0.5rem',
    '--radius-toast-md': '0.75rem',
    '--radius-toast-lg': '1rem',

    '--radius-badge-sm': '0.125rem',
    '--radius-badge-md': '0.25rem',
    '--radius-badge-lg': '0.375rem',
    '--radius-badge-pill': '9999px',

    '--radius-avatar-sm': '0.25rem',
    '--radius-avatar-md': '0.375rem',
    '--radius-avatar-lg': '0.5rem',
    '--radius-avatar-xl': '0.75rem',
    '--radius-avatar-full': '9999px',

    '--radius-tabs-trigger': '0.5rem',
    '--radius-tabs-indicator': '0.25rem',
    '--radius-tabs-list-sm': '0.25rem',
    '--radius-tabs-list-md': '0.375rem',
    '--radius-tabs-list-lg': '0.5rem',
  },
} as const;

export type BorderRadiusTokens = typeof borderRadius;

export const cssVariables = borderRadius.cssVariables;

export default borderRadius;