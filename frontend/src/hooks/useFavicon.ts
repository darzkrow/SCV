/**
 * useFavicon Hook - Dynamic Favicon and Document Title Management
 * Updates favicon and title based on branding configuration
 * Reacts to theme changes automatically
 */

import { useEffect, useRef } from 'react';
import { useBranding, useThemeTokens } from '../contexts/ThemeContext';

interface UseFaviconOptions {
  /** Custom title suffix (default: 'SCGV') */
  titleSuffix?: string;
  /** Whether to include organization name in title (default: true) */
  includeOrgName?: boolean;
  /** Base title when no branding loaded (default: 'Sistema de Control y Gestión de Visitantes') */
  defaultTitle?: string;
}

/**
 * Default favicon URL (used as fallback)
 */
const DEFAULT_FAVICON = '/favicon.ico';

/**
 * Hook to manage dynamic favicon and document title
 * 
 * @param options - Configuration options for title formatting
 * 
 * @example
 * ```tsx
 * function App() {
 *   useFavicon({ titleSuffix: 'SCGV', includeOrgName: true });
 *   return <Routes>...</Routes>;
 * }
 * ```
 */
export function useFavicon(options: UseFaviconOptions = {}) {
  const {
    titleSuffix = 'SCGV',
    includeOrgName = true,
    defaultTitle = 'Sistema de Control y Gestión de Visitantes',
  } = options;

  const branding = useBranding();
  const tokens = useThemeTokens();
  const prevFaviconRef = useRef<string | null>(null);
  const prevTitleRef = useRef<string | null>(null);

  /**
   * Update favicon element in document head
   */
  const updateFavicon = (faviconUrl: string) => {
    if (typeof document === 'undefined') return;

    // Remove existing favicon links
    const existingLinks = document.querySelectorAll('link[rel*="icon"]');
    existingLinks.forEach(link => link.remove());

    // Create new favicon link
    const link = document.createElement('link');
    link.rel = 'icon';
    link.type = faviconUrl.endsWith('.svg') ? 'image/svg+xml' : 'image/x-icon';
    link.href = faviconUrl;
    document.head.appendChild(link);

    // Also add apple-touch-icon for iOS
    if (faviconUrl !== DEFAULT_FAVICON) {
      const appleLink = document.createElement('link');
      appleLink.rel = 'apple-touch-icon';
      appleLink.href = faviconUrl;
      document.head.appendChild(appleLink);
    }
  };

  /**
   * Update document title
   */
  const updateTitle = (title: string) => {
    if (typeof document === 'undefined') return;
    document.title = title;
  };

  // Effect: Update favicon when branding changes
  useEffect(() => {
    const faviconUrl = branding?.favicon_url || tokens?.urlFavicon || DEFAULT_FAVICON;
    
    // Only update if changed
    if (faviconUrl !== prevFaviconRef.current) {
      updateFavicon(faviconUrl);
      prevFaviconRef.current = faviconUrl;
    }
  }, [branding?.favicon_url, tokens?.urlFavicon]);

  // Effect: Update title when branding changes
  useEffect(() => {
    let title = defaultTitle;

    if (branding) {
      if (includeOrgName) {
        title = `${branding.nombre_completo} · ${titleSuffix}`;
      } else {
        title = `${titleSuffix}`;
      }
    } else if (tokens) {
      // Use tokens if branding not fully loaded
      if (includeOrgName && tokens.nombreOrganizacion) {
        title = `${tokens.nombreOrganizacion} · ${tokens.nombreSistema || titleSuffix}`;
      } else {
        title = tokens.nombreSistema || titleSuffix;
      }
    }

    if (title !== prevTitleRef.current) {
      updateTitle(title);
      prevTitleRef.current = title;
    }
  }, [branding, tokens, titleSuffix, includeOrgName, defaultTitle]);

  // Cleanup on unmount (restore defaults)
  useEffect(() => {
    return () => {
      // Optional: restore default favicon/title on unmount
      // updateFavicon(DEFAULT_FAVICON);
      // updateTitle(defaultTitle);
    };
  }, [defaultTitle]);

  /**
   * Manual trigger to refresh favicon/title
   * Useful if branding data updates outside React lifecycle
   */
  const refresh = () => {
    prevFaviconRef.current = null;
    prevTitleRef.current = null;
    // Trigger re-run of effects by forcing a micro-task
    Promise.resolve().then(() => {
      // Effects will re-run on next render
    });
  };

  return { refresh };
}

/**
 * Simplified hook for just favicon management
 */
export function useDynamicFavicon(faviconUrl?: string) {
  const tokens = useThemeTokens();
  const url = faviconUrl || tokens?.urlFavicon || DEFAULT_FAVICON;

  useEffect(() => {
    if (typeof document === 'undefined') return;

    const existingLinks = document.querySelectorAll('link[rel*="icon"]');
    existingLinks.forEach(link => link.remove());

    const link = document.createElement('link');
    link.rel = 'icon';
    link.type = url.endsWith('.svg') ? 'image/svg+xml' : 'image/x-icon';
    link.href = url;
    document.head.appendChild(link);
  }, [url]);
}

/**
 * Simplified hook for just title management
 */
export function useDynamicTitle(title?: string) {
  const branding = useBranding();
  const tokens = useThemeTokens();

  useEffect(() => {
    if (typeof document === 'undefined') return;

    let newTitle = title;

    if (!newTitle && branding) {
      newTitle = `${branding.nombre_completo} · SCGV`;
    } else if (!newTitle && tokens) {
      newTitle = `${tokens.nombreOrganizacion} · ${tokens.nombreSistema || 'SCGV'}`;
    } else if (!newTitle) {
      newTitle = 'Sistema de Control y Gestión de Visitantes';
    }

    document.title = newTitle;
  }, [title, branding, tokens]);
}

export default useFavicon;