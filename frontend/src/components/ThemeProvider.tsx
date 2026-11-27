/**
 * ThemeProvider Component - Main App Wrapper
 * Initializes theming system and provides ThemeContext to entire app
 */

import React, { Suspense, useEffect } from 'react';
import { ThemeProvider as ThemeContextProvider, useThemeLoading } from '../contexts/ThemeContext';
import { initializeTheme } from '../services/branding';

// Inject keyframes animation once
if (typeof document !== 'undefined' && !document.getElementById('theme-spinner-styles')) {
  const style = document.createElement('style');
  style.id = 'theme-spinner-styles';
  style.textContent = `
    @keyframes theme-spin {
      to { transform: rotate(360deg); }
    }
    .theme-spinner {
      width: 40px;
      height: 40px;
      border: 3px solid #e2e8f0;
      border-top-color: #1e3a8a;
      border-radius: 50%;
      margin: 0 auto 16px;
      animation: theme-spin 1s linear infinite;
    }
  `;
  document.head.appendChild(style);
}

/**
 * Loading fallback shown while theme initializes
 */
const ThemeLoadingFallback: React.FC = () => {
  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        minHeight: '100vh',
        backgroundColor: '#f8fafc',
        color: '#0f172a',
        fontFamily: 'Inter, system-ui, -apple-system, sans-serif',
      }}
      role="status"
      aria-label="Cargando configuración de tema"
    >
      <div style={{ textAlign: 'center' }}>
        <div className="theme-spinner" />
        <p style={{ fontSize: '14px', color: '#64748b' }}>Inicializando tema...</p>
      </div>
    </div>
  );
};

/**
 * Inner component that shows loading state while theme initializes
 */
const ThemeProviderInner: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const loading = useThemeLoading();

  if (loading) {
    return <ThemeLoadingFallback />;
  }

  return <>{children}</>;
};

/**
 * Main ThemeProvider Component
 * Wraps the entire application and initializes the theming system
 * 
 * Usage:
 * ```tsx
 * import { ThemeProvider } from './components/ThemeProvider';
 * 
 * root.render(
 *   <ThemeProvider>
 *     <App />
 *   </ThemeProvider>
 * );
 * ```
 */
export const ThemeProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  // Pre-initialize theme before React mounts for faster paint
  useEffect(() => {
    // This runs after mount but we also call initializeTheme in ThemeContext
    // The dual approach ensures theme is applied as early as possible
    initializeTheme().catch(console.error);
  }, []);

  return (
    <ThemeContextProvider>
      <Suspense fallback={<ThemeLoadingFallback />}>
        <ThemeProviderInner>{children}</ThemeProviderInner>
      </Suspense>
    </ThemeContextProvider>
  );
};

export default ThemeProvider;