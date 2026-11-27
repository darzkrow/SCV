/**
 * Unit Tests for ThemeContext
 * Tests theme initialization, caching, API integration, and context provider
 */

import React from 'react';
import { render, screen, waitFor, act } from '@testing-library/react';
import { ThemeProvider, useTheme, useThemeTokens, useBranding, useThemeLoading } from './ThemeContext';
import { fetchBranding, initializeTheme, loadCachedBranding, saveBrandingCache, clearBrandingCache } from '../services/branding';
import type { BrandingConfig, ThemeTokens, ThemeCacheEntry } from '../types/branding';

// Mock localStorage
const localStorageMock = (() => {
  let store: Record<string, string> = {};
  return {
    getItem: jest.fn((key: string) => store[key] || null),
    setItem: jest.fn((key: string, value: string) => { store[key] = value; }),
    removeItem: jest.fn((key: string) => { delete store[key]; }),
    clear: jest.fn(() => { store = {}; }),
    get store() { return store; },
    set store(value: Record<string, string>) { store = value; },
  };
})();

Object.defineProperty(window, 'localStorage', { value: localStorageMock });

// Mock document.documentElement.style.setProperty
const originalSetProperty = document.documentElement.style.setProperty;
document.documentElement.style.setProperty = jest.fn();

// Mock apiClient
jest.mock('../api/client', () => ({
  apiClient: {
    get: jest.fn(),
    interceptors: {
      request: { use: jest.fn() },
      response: { use: jest.fn() },
    },
  },
}));

import { apiClient } from '../api/client';

// Test branding config
const mockBranding: BrandingConfig = {
  nombre_corto: 'TEST',
  nombre_completo: 'Test Organization',
  logo_url: 'https://example.com/logo.png',
  favicon_url: 'https://example.com/favicon.ico',
  colores: {
    primario: '#ff0000',
    secundario: '#00ff00',
    acento: '#0000ff',
    fondo: '#ffffff',
    texto: '#000000',
  },
  fuente_url: 'https://fonts.googleapis.com/css2?family=Roboto:wght@400;500;600;700&display=swap',
};

const mockTokens: ThemeTokens = {
  colorPrimary: '#ff0000',
  colorSecondary: '#00ff00',
  colorAccent: '#0000ff',
  colorBackground: '#ffffff',
  colorText: '#000000',
  colorBorder: '#333333',
  colorSurface: '#ffffff',
  colorSurfaceCard: '#ffffff',
  colorTextPrimary: '#000000',
  colorTextSecondary: '#666666',
  colorDanger: '#ef4444',
  colorSuccess: '#10b981',
  colorWarning: '#f59e0b',
  fontFamily: 'Roboto, system-ui, -apple-system, sans-serif',
  fontUrl: 'https://fonts.googleapis.com/css2?family=Roboto:wght@400;500;600;700&display=swap',
  nombreOrganizacion: 'Test Organization',
  nombreSistema: 'TEST',
  urlLogo: 'https://example.com/logo.png',
  urlFavicon: 'https://example.com/favicon.ico',
};

describe('ThemeContext', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    localStorageMock.clear();
    document.documentElement.style.setProperty = jest.fn();
  });

  describe('useTheme hook', () => {
    it('provides theme context values', () => {
      const TestComponent = () => {
        const { branding, tokens, loading, error, applyTheme, refreshTheme } = useTheme();
        return (
          <div>
            <span data-testid="branding">{JSON.stringify(branding)}</span>
            <span data-testid="tokens">{JSON.stringify(tokens)}</span>
            <span data-testid="loading">{String(loading)}</span>
            <span data-testid="error">{String(error)}</span>
            <span data-testid="applyTheme">{typeof applyTheme}</span>
            <span data-testid="refreshTheme">{typeof refreshTheme}</span>
          </div>
        );
      };

      render(
        <ThemeProvider>
          <TestComponent />
        </ThemeProvider>
      );

      expect(screen.getByTestId('loading')).toHaveTextContent('true');
    });

    it('returns default values when not wrapped in provider', () => {
      const TestComponent = () => {
        const { branding, tokens } = useTheme();
        return (
          <div>
            <span data-testid="branding">{JSON.stringify(branding)}</span>
            <span data-testid="tokens">{JSON.stringify(tokens)}</span>
          </div>
        );
      };

      // This should throw when used outside provider
      expect(() => render(<TestComponent />)).toThrow('useTheme must be used within a ThemeProvider');
    });
  });

  describe('useThemeTokens hook', () => {
    it('returns theme tokens', () => {
      const TestComponent = () => {
        const tokens = useThemeTokens();
        return <span data-testid="tokens">{JSON.stringify(tokens)}</span>;
      };

      render(
        <ThemeProvider>
          <TestComponent />
        </ThemeProvider>
      );

      expect(screen.getByTestId('tokens')).toBeInTheDocument();
    });

    it('returns default tokens when not in provider', () => {
      const TestComponent = () => {
        const tokens = useThemeTokens();
        return <span data-testid="tokens">{tokens.colorPrimary}</span>;
      };

      render(<TestComponent />);
      expect(screen.getByTestId('tokens')).toHaveTextContent('#1e3a8a');
    });
  });

  describe('useBranding hook', () => {
    it('returns branding config', () => {
      const TestComponent = () => {
        const branding = useBranding();
        return <span data-testid="branding">{JSON.stringify(branding)}</span>;
      };

      render(
        <ThemeProvider>
          <TestComponent />
        </ThemeProvider>
      );

      expect(screen.getByTestId('branding')).toBeInTheDocument();
    });
  });

  describe('useThemeLoading hook', () => {
    it('returns loading state', () => {
      const TestComponent = () => {
        const loading = useThemeLoading();
        return <span data-testid="loading">{String(loading)}</span>;
      };

      render(
        <ThemeProvider>
          <TestComponent />
        </ThemeProvider>
      );

      expect(screen.getByTestId('loading')).toHaveTextContent('true');
    });
  });
});

describe('branding service', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    localStorageMock.clear();
  });

  describe('transformBrandingToTokens', () => {
    it('transforms branding config to theme tokens', () => {
      const { transformBrandingToTokens } = require('../services/branding');
      const tokens = transformBrandingToTokens(mockBranding);
      
      expect(tokens.colorPrimary).toBe('#ff0000');
      expect(tokens.colorSecondary).toBe('#00ff00');
      expect(tokens.colorAccent).toBe('#0000ff');
      expect(tokens.nombreOrganizacion).toBe('Test Organization');
      expect(tokens.nombreSistema).toBe('TEST');
    });
  });

  describe('loadCachedBranding', () => {
    it('returns null when no cache exists', () => {
      const cached = loadCachedBranding();
      expect(cached).toBeNull();
    });

    it('returns cached data when valid', () => {
      const entry: ThemeCacheEntry = {
        branding: mockBranding,
        tokens: mockTokens,
        timestamp: Date.now(),
      };
      localStorageMock.setItem('scgv_branding_cache', JSON.stringify(entry));

      const cached = loadCachedBranding();
      expect(cached).toEqual(entry);
    });

    it('returns null and clears cache when expired', () => {
      const entry: ThemeCacheEntry = {
        branding: mockBranding,
        tokens: mockTokens,
        timestamp: Date.now() - 25 * 60 * 60 * 1000, // 25 hours ago
      };
      localStorageMock.setItem('scgv_branding_cache', JSON.stringify(entry));

      const cached = loadCachedBranding();
      expect(cached).toBeNull();
      expect(localStorageMock.getItem('scgv_branding_cache')).toBeNull();
    });

    it('handles corrupted cache gracefully', () => {
      localStorageMock.setItem('scgv_branding_cache', 'invalid json');
      const cached = loadCachedBranding();
      expect(cached).toBeNull();
    });
  });

  describe('saveBrandingCache', () => {
    it('saves branding to localStorage', () => {
      saveBrandingCache(mockBranding, mockTokens);
      
      const stored = localStorageMock.getItem('scgv_branding_cache');
      expect(stored).toBeTruthy();
      
      const parsed = JSON.parse(stored!);
      expect(parsed.branding).toEqual(mockBranding);
      expect(parsed.tokens).toEqual(mockTokens);
      expect(parsed.timestamp).toBeCloseTo(Date.now(), -2); // Within 100ms
    });
  });

  describe('clearBrandingCache', () => {
    it('removes cache from localStorage', () => {
      saveBrandingCache(mockBranding, mockTokens);
      clearBrandingCache();
      
      expect(localStorageMock.getItem('scgv_branding_cache')).toBeNull();
    });
  });

  describe('fetchBranding', () => {
    it('fetches branding from API on success', async () => {
      (apiClient.get as jest.Mock).mockResolvedValue({ data: mockBranding });

      const result = await fetchBranding();

      expect(apiClient.get).toHaveBeenCalledWith('/api/org/branding/', expect.any(Object));
      expect(result.branding).toEqual(mockBranding);
      expect(result.tokens.colorPrimary).toBe('#ff0000');
    });

    it('uses cached data when API fails', async () => {
      const entry: ThemeCacheEntry = {
        branding: mockBranding,
        tokens: mockTokens,
        timestamp: Date.now(),
      };
      localStorageMock.setItem('scgv_branding_cache', JSON.stringify(entry));
      
      (apiClient.get as jest.Mock).mockRejectedValue(new Error('Network error'));

      const result = await fetchBranding();

      expect(result.branding).toEqual(mockBranding);
      expect(result.tokens).toEqual(mockTokens);
    });

    it('returns defaults when API fails and no cache', async () => {
      (apiClient.get as jest.Mock).mockRejectedValue(new Error('Network error'));

      const result = await fetchBranding();

      expect(result.branding.nombre_corto).toBe('SCGV');
      expect(result.tokens.colorPrimary).toBe('#1e3a8a');
    });

    it('includes X-Subdomain header when on subdomain', async () => {
      // Mock window.location
      Object.defineProperty(window, 'location', {
        value: { hostname: 'tenant.example.com' },
        writable: true,
      });

      (apiClient.get as jest.Mock).mockResolvedValue({ data: mockBranding });

      await fetchBranding();

      expect(apiClient.get).toHaveBeenCalledWith(
        '/api/org/branding/',
        expect.objectContaining({
          headers: expect.objectContaining({ 'X-Subdomain': 'tenant' }),
        })
      );
    });
  });

  describe('initializeTheme', () => {
    it('applies cached theme immediately', async () => {
      const entry: ThemeCacheEntry = {
        branding: mockBranding,
        tokens: mockTokens,
        timestamp: Date.now(),
      };
      localStorageMock.setItem('scgv_branding_cache', JSON.stringify(entry));

      const tokens = await initializeTheme();

      expect(tokens).toEqual(mockTokens);
      expect(document.documentElement.style.setProperty).toHaveBeenCalledWith('--color-primary', '#ff0000');
    });

    it('fetches from API when no cache', async () => {
      (apiClient.get as jest.Mock).mockResolvedValue({ data: mockBranding });

      const tokens = await initializeTheme();

      expect(tokens).toEqual(mockTokens);
      expect(document.documentElement.style.setProperty).toHaveBeenCalledWith('--color-primary', '#ff0000');
    });
  });

  describe('applyThemeTokens', () => {
    it('applies all CSS custom properties', () => {
      const { applyThemeTokens } = require('../services/branding');
      
      applyThemeTokens(mockTokens);

      expect(document.documentElement.style.setProperty).toHaveBeenCalledWith('--color-primary', '#ff0000');
      expect(document.documentElement.style.setProperty).toHaveBeenCalledWith('--color-secondary', '#00ff00');
      expect(document.documentElement.style.setProperty).toHaveBeenCalledWith('--color-accent', '#0000ff');
      expect(document.documentElement.style.setProperty).toHaveBeenCalledWith('--font-family', 'Roboto, system-ui, -apple-system, sans-serif');
    });
  });
});

describe('ThemeProvider integration', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    localStorageMock.clear();
  });

  it('initializes theme from cache on mount', async () => {
    const entry: ThemeCacheEntry = {
      branding: mockBranding,
      tokens: mockTokens,
      timestamp: Date.now(),
    };
    localStorageMock.setItem('scgv_branding_cache', JSON.stringify(entry));

    const TestComponent = () => {
      const { loading, branding, tokens } = useTheme();
      return (
        <div>
          <span data-testid="loading">{String(loading)}</span>
          <span data-testid="branding">{branding?.nombre_corto}</span>
          <span data-testid="tokens">{tokens?.colorPrimary}</span>
        </div>
      );
    };

    render(
      <ThemeProvider>
        <TestComponent />
      </ThemeProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId('loading')).toHaveTextContent('false');
    });

    expect(screen.getByTestId('branding')).toHaveTextContent('TEST');
    expect(screen.getByTestId('tokens')).toHaveTextContent('#ff0000');
  });

  it('fetches from API when no cache', async () => {
    (apiClient.get as jest.Mock).mockResolvedValue({ data: mockBranding });

    const TestComponent = () => {
      const { loading, branding, tokens } = useTheme();
      return (
        <div>
          <span data-testid="loading">{String(loading)}</span>
          <span data-testid="branding">{branding?.nombre_corto}</span>
          <span data-testid="tokens">{tokens?.colorPrimary}</span>
        </div>
      );
    };

    render(
      <ThemeProvider>
        <TestComponent />
      </ThemeProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId('loading')).toHaveTextContent('false');
    }, { timeout: 2000 });

    expect(screen.getByTestId('branding')).toHaveTextContent('TEST');
    expect(screen.getByTestId('tokens')).toHaveTextContent('#ff0000');
  });

  it('provides refreshTheme function', async () => {
    (apiClient.get as jest.Mock).mockResolvedValue({ data: mockBranding });

    const TestComponent = () => {
      const { refreshTheme } = useTheme();
      return <button onClick={refreshTheme} data-testid="refresh">Refresh</button>;
    };

    render(
      <ThemeProvider>
        <TestComponent />
      </ThemeProvider>
    );

    await waitFor(() => {
      expect(screen.getByTestId('refresh')).toBeInTheDocument();
    });
  });
});