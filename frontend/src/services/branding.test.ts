/**
 * Unit Tests for Branding Service
 * Tests API integration, caching, transformation, and error handling
 */

import { 
  fetchBranding, 
  initializeTheme, 
  applyThemeTokens, 
  loadCachedBranding, 
  saveBrandingCache, 
  clearBrandingCache,
  transformBrandingToTokens,
  getSubdomain,
  adjustColor,
  extractFontFamily,
} from './branding';
import type { BrandingConfig, ThemeTokens, ThemeCacheEntry } from '../types/branding';
import { apiClient } from '../api/client';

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

// Mock document.head.appendChild for font loading
const originalAppendChild = document.head.appendChild;
document.head.appendChild = jest.fn();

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

// Test data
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

describe('Branding Service', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    localStorageMock.clear();
    document.documentElement.style.setProperty = jest.fn();
    document.head.appendChild = jest.fn();
    
    // Reset location
    Object.defineProperty(window, 'location', {
      value: { hostname: 'localhost' },
      writable: true,
    });
  });

  describe('getSubdomain', () => {
    it('returns subdomain for tenant.example.com', () => {
      Object.defineProperty(window, 'location', {
        value: { hostname: 'tenant.example.com' },
        writable: true,
      });
      expect(getSubdomain()).toBe('tenant');
    });

    it('returns null for localhost', () => {
      Object.defineProperty(window, 'location', {
        value: { hostname: 'localhost' },
        writable: true,
      });
      expect(getSubdomain()).toBeNull();
    });

    it('returns null for IP address', () => {
      Object.defineProperty(window, 'location', {
        value: { hostname: '192.168.1.100' },
        writable: true,
      });
      expect(getSubdomain()).toBeNull();
    });

    it('returns null for 127.0.0.1', () => {
      Object.defineProperty(window, 'location', {
        value: { hostname: '127.0.0.1' },
        writable: true,
      });
      expect(getSubdomain()).toBeNull();
    });

    it('returns subdomain for multi-level domain', () => {
      Object.defineProperty(window, 'location', {
        value: { hostname: 'client.scgv.com' },
        writable: true,
      });
      expect(getSubdomain()).toBe('client');
    });

    it('returns null for two-part domain', () => {
      Object.defineProperty(window, 'location', {
        value: { hostname: 'example.com' },
        writable: true,
      });
      expect(getSubdomain()).toBeNull();
    });
  });

  describe('adjustColor', () => {
    it('lightens color with positive percent', () => {
      // #ff0000 (red) lightened by 20%
      const result = adjustColor('#ff0000', 20);
      // R: 255 * 1.2 = 306 -> 255 (clamped)
      // G: 0 * 1.2 = 0
      // B: 0 * 1.2 = 0
      expect(result).toBe('#ff0000');
    });

    it('darkens color with negative percent', () => {
      // #ff0000 (red) darkened by 20%
      const result = adjustColor('#ff0000', -20);
      // R: 255 * 0.8 = 204
      expect(result).toBe('#cc0000');
    });

    it('handles 3-digit hex', () => {
      const result = adjustColor('#f00', -50);
      expect(result).toBe('#800000');
    });

    it('clamps values to 0-255', () => {
      const result = adjustColor('#ffffff', 100);
      expect(result).toBe('#ffffff');
      
      const result2 = adjustColor('#000000', -100);
      expect(result2).toBe('#000000');
    });
  });

  describe('extractFontFamily', () => {
    it('extracts font family from Google Fonts URL', () => {
      const url = 'https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap';
      const result = extractFontFamily(url);
      expect(result).toBe('Inter, system-ui, -apple-system, sans-serif');
    });

    it('handles font family with plus signs', () => {
      const url = 'https://fonts.googleapis.com/css2?family=Open+Sans:wght@400;600&display=swap';
      const result = extractFontFamily(url);
      expect(result).toBe('Open Sans, system-ui, -apple-system, sans-serif');
    });

    it('returns default for empty URL', () => {
      const result = extractFontFamily('');
      expect(result).toBe('Inter, system-ui, -apple-system, sans-serif');
    });

    it('returns default for invalid URL', () => {
      const result = extractFontFamily('not-a-google-fonts-url');
      expect(result).toBe('Inter, system-ui, -apple-system, sans-serif');
    });
  });

  describe('transformBrandingToTokens', () => {
    it('transforms branding config to theme tokens', () => {
      const tokens = transformBrandingToTokens(mockBranding);
      
      expect(tokens.colorPrimary).toBe('#ff0000');
      expect(tokens.colorSecondary).toBe('#00ff00');
      expect(tokens.colorAccent).toBe('#0000ff');
      expect(tokens.colorBackground).toBe('#ffffff');
      expect(tokens.colorText).toBe('#000000');
      expect(tokens.colorBorder).toBe('#333333'); // 20% lighter than texto
      expect(tokens.colorSurface).toBe('#ffffff');
      expect(tokens.colorSurfaceCard).toBe('#ffffff');
      expect(tokens.colorTextPrimary).toBe('#000000');
      expect(tokens.colorTextSecondary).toBe('#666666'); // 40% lighter than texto
      expect(tokens.fontFamily).toBe('Roboto, system-ui, -apple-system, sans-serif');
      expect(tokens.nombreOrganizacion).toBe('Test Organization');
      expect(tokens.nombreSistema).toBe('TEST');
      expect(tokens.urlLogo).toBe('https://example.com/logo.png');
      expect(tokens.urlFavicon).toBe('https://example.com/favicon.ico');
    });

    it('calculates border and secondary text colors correctly', () => {
      const branding: BrandingConfig = {
        ...mockBranding,
        colores: {
          ...mockBranding.colores,
          texto: '#000000',
        },
      };
      
      const tokens = transformBrandingToTokens(branding);
      
      // Border should be 20% lighter than text
      expect(tokens.colorBorder).toBe('#333333');
      // Secondary text should be 40% lighter than text
      expect(tokens.colorTextSecondary).toBe('#666666');
    });
  });

  describe('loadCachedBranding', () => {
    it('returns null when no cache', () => {
      expect(loadCachedBranding()).toBeNull();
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

    it('returns null and clears when expired (>24h)', () => {
      const entry: ThemeCacheEntry = {
        branding: mockBranding,
        tokens: mockTokens,
        timestamp: Date.now() - 25 * 60 * 60 * 1000,
      };
      localStorageMock.setItem('scgv_branding_cache', JSON.stringify(entry));

      const cached = loadCachedBranding();
      expect(cached).toBeNull();
      expect(localStorageMock.getItem('scgv_branding_cache')).toBeNull();
    });

    it('returns valid cache at exactly 24h', () => {
      const entry: ThemeCacheEntry = {
        branding: mockBranding,
        tokens: mockTokens,
        timestamp: Date.now() - 24 * 60 * 60 * 1000,
      };
      localStorageMock.setItem('scgv_branding_cache', JSON.stringify(entry));

      const cached = loadCachedBranding();
      expect(cached).toEqual(entry);
    });

    it('handles JSON parse error', () => {
      localStorageMock.setItem('scgv_branding_cache', 'invalid');
      expect(loadCachedBranding()).toBeNull();
    });

    it('handles missing timestamp', () => {
      localStorageMock.setItem('scgv_branding_cache', JSON.stringify({ branding: mockBranding, tokens: mockTokens }));
      expect(loadCachedBranding()).toBeNull();
    });
  });

  describe('saveBrandingCache', () => {
    it('saves branding and tokens with timestamp', () => {
      saveBrandingCache(mockBranding, mockTokens);
      
      const stored = localStorageMock.getItem('scgv_branding_cache');
      expect(stored).toBeTruthy();
      
      const parsed = JSON.parse(stored!);
      expect(parsed.branding).toEqual(mockBranding);
      expect(parsed.tokens).toEqual(mockTokens);
      expect(parsed.timestamp).toBeCloseTo(Date.now(), -2);
    });

    it('handles localStorage errors gracefully', () => {
      localStorageMock.setItem = jest.fn(() => { throw new Error('Quota exceeded'); });
      expect(() => saveBrandingCache(mockBranding, mockTokens)).not.toThrow();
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
    it('fetches from API and transforms on success', async () => {
      (apiClient.get as jest.Mock).mockResolvedValue({ data: mockBranding });

      const result = await fetchBranding();

      expect(apiClient.get).toHaveBeenCalledWith('/api/org/branding/', expect.any(Object));
      expect(result.branding).toEqual(mockBranding);
      expect(result.tokens.colorPrimary).toBe('#ff0000');
      expect(localStorageMock.setItem).toHaveBeenCalled();
    });

    it('includes X-Subdomain header when available', async () => {
      Object.defineProperty(window, 'location', {
        value: { hostname: 'tenant.scgv.com' },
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

    it('uses cache when API fails', async () => {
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
  });

  describe('applyThemeTokens', () => {
    it('applies all CSS custom properties to document root', () => {
      applyThemeTokens(mockTokens);

      expect(document.documentElement.style.setProperty).toHaveBeenCalledWith('--color-primary', '#ff0000');
      expect(document.documentElement.style.setProperty).toHaveBeenCalledWith('--color-secondary', '#00ff00');
      expect(document.documentElement.style.setProperty).toHaveBeenCalledWith('--color-accent', '#0000ff');
      expect(document.documentElement.style.setProperty).toHaveBeenCalledWith('--color-background', '#ffffff');
      expect(document.documentElement.style.setProperty).toHaveBeenCalledWith('--color-text', '#000000');
      expect(document.documentElement.style.setProperty).toHaveBeenCalledWith('--color-border', '#333333');
      expect(document.documentElement.style.setProperty).toHaveBeenCalledWith('--color-surface', '#ffffff');
      expect(document.documentElement.style.setProperty).toHaveBeenCalledWith('--color-surface-card', '#ffffff');
      expect(document.documentElement.style.setProperty).toHaveBeenCalledWith('--color-text-primary', '#000000');
      expect(document.documentElement.style.setProperty).toHaveBeenCalledWith('--color-text-secondary', '#666666');
      expect(document.documentElement.style.setProperty).toHaveBeenCalledWith('--color-danger', '#ef4444');
      expect(document.documentElement.style.setProperty).toHaveBeenCalledWith('--color-success', '#10b981');
      expect(document.documentElement.style.setProperty).toHaveBeenCalledWith('--color-warning', '#f59e0b');
      expect(document.documentElement.style.setProperty).toHaveBeenCalledWith('--font-family', 'Roboto, system-ui, -apple-system, sans-serif');
    });

    it('loads custom font when fontUrl differs from default', () => {
      const tokensWithCustomFont = {
        ...mockTokens,
        fontUrl: 'https://fonts.googleapis.com/css2?family=Custom:wght@400&display=swap',
      };
      
      applyThemeTokens(tokensWithCustomFont);
      
      expect(document.head.appendChild).toHaveBeenCalledWith(
        expect.objectContaining({
          rel: 'stylesheet',
          href: tokensWithCustomFont.fontUrl,
        })
      );
    });

    it('does not load default font again', () => {
      const defaultTokens = { ...mockTokens, fontUrl: 'https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap' };
      
      applyThemeTokens(defaultTokens);
      
      // Should not append font link for default font
      expect(document.head.appendChild).not.toHaveBeenCalled();
    });
  });

  describe('initializeTheme', () => {
    it('applies cached theme immediately and returns tokens', async () => {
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

    it('triggers background refresh when cache exists', async () => {
      const entry: ThemeCacheEntry = {
        branding: mockBranding,
        tokens: mockTokens,
        timestamp: Date.now(),
      };
      localStorageMock.setItem('scgv_branding_cache', JSON.stringify(entry));
      
      // Mock fetch to return different data
      const updatedBranding = { ...mockBranding, nombre_corto: 'UPDATED' };
      (apiClient.get as jest.Mock).mockResolvedValue({ data: updatedBranding });

      const tokens = await initializeTheme();

      // Should return cached tokens immediately
      expect(tokens.nombreSistema).toBe('TEST');
      
      // Wait for background refresh
      await act(async () => {
        await new Promise(resolve => setTimeout(resolve, 10));
      });
      
      // Background fetch should have been called
      expect(apiClient.get).toHaveBeenCalled();
    });
  });
});

// Helper for act
function act(callback: () => Promise<void>): Promise<void> {
  return callback();
}