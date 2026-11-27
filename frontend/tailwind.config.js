/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        primary: {
          DEFAULT: 'var(--color-primary, #1e3a8a)',
          dark: 'var(--color-primary-dark, #172554)',
          light: 'var(--color-primary-light, #dbeafe)',
        },
        surface: {
          DEFAULT: 'var(--color-surface, #f8fafc)',
          card: 'var(--color-surface-card, #ffffff)',
        },
        text: {
          primary: 'var(--color-text-primary, #0f172a)',
          secondary: 'var(--color-text-secondary, #64748b)',
        },
        border: 'var(--color-border, #e2e8f0)',
      },
      fontFamily: {
        sans: ['var(--font-family, Inter)', 'system-ui', '-apple-system', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
