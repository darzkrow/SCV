/**
 * ThemeContext - React Context for White-Label Theming
 * Provides branding config, theme tokens, and theme management functions
 */

import React, { createContext, useContext, useState, useEffect, useCallback, useRef, ReactNode } from 'react';
import type {
  BrandingConfig,
  ThemeTokens,
  ThemeContextValue,
} from '../types/branding';
import {
  DEFAULT_BRANDING_CONFIG,
  DEFAULT_THEME_TOKENS,
} from '../types/branding';
import { 
  fetchBranding, 
  applyThemeTokens, 
  loadCachedBranding,
} from '../services/branding';
import {
  DEFAULT_USER_THEME,
  applyUserThemeToDocument,
  type UserThemePreferences,
} from '../config/themePresets';
import { loadLocalUserTheme, saveLocalUserTheme } from '../services/userThemeStorage';
import { getUserThemeConfig, saveUserThemeConfig } from '../api/theme';
import { useAuthStore } from '../stores/authStore';

interface ThemeProviderProps {
  children: ReactNode;
}

/**
 * ThemeContext with default values (used before provider mounts)
 */
const ThemeContext = createContext<ThemeContextValue>({
  branding: DEFAULT_BRANDING_CONFIG,
  tokens: DEFAULT_THEME_TOKENS,
  loading: true,
  error: null,
  applyTheme: () => {},
  refreshTheme: async () => {},
});

/**
 * ThemeProvider Component
 * Initializes theme on mount, fetches branding from API,
 * applies CSS custom properties, and provides context to children
 */
export const ThemeProvider: React.FC<ThemeProviderProps> = ({ children }) => {
  const [branding, setBranding] = useState<BrandingConfig | null>(null);
  const [tokens, setTokens] = useState<ThemeTokens | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);
  const authUser = useAuthStore((s) => s.user);
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const [userTheme, setUserThemeState] = useState<UserThemePreferences>(() =>
    loadLocalUserTheme(authUser?.id)
  );
  const userThemeRef = useRef<UserThemePreferences>(userTheme);
  userThemeRef.current = userTheme;
  const [isDark, setIsDark] = useState<boolean>(false);

  const previewUserTheme = useCallback(
    (next: UserThemePreferences) => {
      setUserThemeState(next);
      const darkNow = applyUserThemeToDocument(next);
      setIsDark(darkNow);
    },
    []
  );

  const persistUserTheme = useCallback(
    async (next: UserThemePreferences) => {
      setUserThemeState(next);
      saveLocalUserTheme(next, authUser?.id);
      const darkNow = applyUserThemeToDocument(next);
      setIsDark(darkNow);
      if (isAuthenticated) {
        try {
          await saveUserThemeConfig(next);
        } catch {
          // Persiste localmente si está offline
        }
      }
    },
    [authUser?.id, isAuthenticated]
  );

  useEffect(() => {
    const local = loadLocalUserTheme(authUser?.id);
    setUserThemeState(local);
    setIsDark(applyUserThemeToDocument(local));

    if (isAuthenticated && authUser?.id) {
      getUserThemeConfig()
        .then((remote) => {
          const merged: UserThemePreferences = {
            preset_id: remote.preset_id || DEFAULT_USER_THEME.preset_id,
            mode: remote.mode || DEFAULT_USER_THEME.mode,
            primary_color: remote.primary_color || DEFAULT_USER_THEME.primary_color,
            border_radius: remote.border_radius || DEFAULT_USER_THEME.border_radius,
            density: remote.density || DEFAULT_USER_THEME.density,
          };
          setUserThemeState(merged);
          saveLocalUserTheme(merged, authUser.id);
          setIsDark(applyUserThemeToDocument(merged));
        })
        .catch(() => {});
    }
  }, [authUser?.id, isAuthenticated]);

  useEffect(() => {
    if (userTheme.mode !== 'system' || typeof window === 'undefined' || !window.matchMedia) return;
    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    const handler = () => setIsDark(applyUserThemeToDocument(userTheme));
    mq.addEventListener?.('change', handler);
    return () => mq.removeEventListener?.('change', handler);
  }, [userTheme]);

  /**
   * Apply theme tokens to document root
   */
  const applyTheme = useCallback((customBranding?: BrandingConfig) => {
    const brandingToUse = customBranding || branding;
    if (!brandingToUse) return;

    const newTokens = transformBrandingToTokens(brandingToUse);
    setTokens(newTokens);
    applyThemeTokens(newTokens);
    applyUserThemeToDocument(userThemeRef.current);
  }, [branding]);

  /**
   * Transform branding config to theme tokens
   * (Duplicated here to avoid circular dependency with services/branding)
   */
  function transformBrandingToTokens(b: BrandingConfig): ThemeTokens {
    return {
      colorPrimary: b.colores.primario,
      colorSecondary: b.colores.secundario,
      colorAccent: b.colores.acento,
      colorBackground: b.colores.fondo,
      colorText: b.colores.texto,
      colorBorder: adjustColor(b.colores.texto, 20),
      colorSurface: b.colores.fondo,
      colorSurfaceCard: '#ffffff',
      colorTextPrimary: b.colores.texto,
      colorTextSecondary: adjustColor(b.colores.texto, 40),
      colorDanger: '#ef4444',
      colorSuccess: '#10b981',
      colorWarning: '#f59e0b',
      fontFamily: extractFontFamily(b.fuente_url),
      fontUrl: b.fuente_url,
      nombreOrganizacion: b.nombre_completo,
      nombreSistema: b.nombre_corto,
      urlLogo: b.logo_url,
      urlFavicon: b.favicon_url,
    };
  }

  function adjustColor(hex: string, percent: number): string {
    const color = hex.replace('#', '');
    const num = parseInt(color, 16);
    const r = (num >> 16) & 255;
    const g = (num >> 8) & 255;
    const b = num & 255;
    const adjust = (channel: number) => Math.max(0, Math.min(255, Math.round(channel * (100 + percent) / 100)));
    const newR = adjust(r);
    const newG = adjust(g);
    const newB = adjust(b);
    return `#${((1 << 24) + (newR << 16) + (newG << 8) + newB).toString(16).slice(1)}`;
  }

  function extractFontFamily(fontUrl: string): string {
    if (!fontUrl) return 'Inter, system-ui, -apple-system, sans-serif';
    const familyMatch = fontUrl.match(/family=([^&]+)/);
    if (familyMatch) {
      const family = familyMatch[1].split(':')[0].replace(/\+/g, ' ');
      return `${family}, system-ui, -apple-system, sans-serif`;
    }
    return 'Inter, system-ui, -apple-system, sans-serif';
  }

  /**
   * Refresh theme from API (manual trigger)
   */
  const refreshTheme = useCallback(async () => {
    setLoading(true);
    setError(null);
    
    try {
      const { branding: newBranding, tokens: newTokens } = await fetchBranding();
      setBranding(newBranding);
      setTokens(newTokens);
      applyThemeTokens(newTokens);
      applyUserThemeToDocument(userThemeRef.current);
    } catch (err) {
      const error = err instanceof Error ? err : new Error('Failed to refresh theme');
      setError(error);
      console.error('Theme refresh failed:', error);
    } finally {
      setLoading(false);
    }
  }, []);

  /**
   * Initialize theme on mount
   * 1. Check cache for instant paint
   * 2. Fetch from API in background
   * 3. Update context when complete
   */
  useEffect(() => {
    let mounted = true;

    async function init() {
      // Step 1: Try cache for instant paint
      const cached = loadCachedBranding();
      if (cached && mounted) {
        setBranding(cached.branding);
        setTokens(cached.tokens);
        applyThemeTokens(cached.tokens);
        applyUserThemeToDocument(userThemeRef.current);
        setLoading(false);
      }

      // Step 2: Fetch from API
      try {
        const { branding: newBranding, tokens: newTokens } = await fetchBranding();
        if (mounted) {
          setBranding(newBranding);
          setTokens(newTokens);
          applyThemeTokens(newTokens);
          applyUserThemeToDocument(userThemeRef.current);
        }
      } catch (err) {
        // If no cache and API fails, use defaults
        if (mounted && !cached) {
          const error = err instanceof Error ? err : new Error('Failed to load branding');
          setError(error);
          const defaultTokens = DEFAULT_THEME_TOKENS;
          setBranding(DEFAULT_BRANDING_CONFIG);
          setTokens(defaultTokens);
          applyThemeTokens(defaultTokens);
          applyUserThemeToDocument(userThemeRef.current);
        }
      } finally {
        if (mounted) {
          setLoading(false);
        }
      }
    }

    init();

    return () => {
      mounted = false;
    };
  }, []);

  const value: ThemeContextValue & {
    userTheme: UserThemePreferences;
    isDark: boolean;
    previewUserTheme: (next: UserThemePreferences) => void;
    persistUserTheme: (next: UserThemePreferences) => Promise<void>;
  } = {
    branding,
    tokens,
    loading,
    error,
    applyTheme,
    refreshTheme,
    userTheme,
    isDark,
    previewUserTheme,
    persistUserTheme,
  };

  return (
    <ThemeContext.Provider value={value}>
      {children}
    </ThemeContext.Provider>
  );
};

export function useUserTheme() {
  const ctx = useContext(ThemeContext) as ThemeContextValue & {
    userTheme?: UserThemePreferences;
    isDark?: boolean;
    previewUserTheme?: (next: UserThemePreferences) => void;
    persistUserTheme?: (next: UserThemePreferences) => Promise<void>;
  };
  return {
    userTheme: ctx?.userTheme || DEFAULT_USER_THEME,
    isDark: ctx?.isDark ?? false,
    previewUserTheme: ctx?.previewUserTheme || (() => {}),
    persistUserTheme: ctx?.persistUserTheme || (async () => {}),
  };
}

/**
 * Hook to access theme context
 * Throws if used outside ThemeProvider
 */
export function useTheme(): ThemeContextValue {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error('useTheme must be used within a ThemeProvider');
  }
  return context;
}

/**
 * Hook to access just the theme tokens (for components that only need CSS vars)
 * Returns defaults if context not available (e.g., during SSR)
 */
export function useThemeTokens(): ThemeTokens {
  const context = useContext(ThemeContext);
  return context?.tokens || DEFAULT_THEME_TOKENS;
}

/**
 * Hook to access branding config
 */
export function useBranding(): BrandingConfig | null {
  const context = useContext(ThemeContext);
  return context?.branding || null;
}

/**
 * Hook to check if theme is loading
 */
export function useThemeLoading(): boolean {
  const context = useContext(ThemeContext);
  return context?.loading ?? true;
}