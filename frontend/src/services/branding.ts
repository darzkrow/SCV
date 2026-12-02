/**
 * Organization Branding API Service
 * Fetches and caches branding configuration for white-label theming
 */

import { apiClient } from '../api/client';
import type {
  BrandingConfig,
  ThemeTokens,
  ThemeCacheEntry,
} from '../types/branding';
import {
  DEFAULT_BRANDING_CONFIG,
  DEFAULT_THEME_TOKENS,
  CACHE_TTL_MS,
} from '../types/branding';

// Re-export constants for convenience
export { DEFAULT_BRANDING_CONFIG, DEFAULT_THEME_TOKENS, CACHE_TTL_MS } from '../types/branding';

const CACHE_KEY = 'scgv_branding_cache';
const API_ENDPOINT = '/org/branding/';

/**
 * Extract subdomain from current hostname for multi-tenant support
 * e.g., cliente1.scgv.com -> 'cliente1'
 */
export function getSubdomain(): string | null {
  if (typeof window === 'undefined') return null;
  
  const hostname = window.location.hostname;
  const parts = hostname.split('.');
  
  // Handle localhost and IP addresses
  if (hostname === 'localhost' || hostname === '127.0.0.1' || /^\d+\.\d+\.\d+\.\d+$/.test(hostname)) {
    return null;
  }
  
  // For subdomain-based multi-tenancy: sub.domain.tld
  if (parts.length >= 3) {
    return parts[0];
  }
  
  return null;
}

/**
 * Transform API branding response to internal ThemeTokens
 */
export function transformBrandingToTokens(branding: BrandingConfig): ThemeTokens {
  return {
    colorPrimary: branding.colores.primario,
    colorSecondary: branding.colores.secundario,
    colorAccent: branding.colores.acento,
    colorBackground: branding.colores.fondo,
    colorText: branding.colores.texto,
    colorBorder: adjustColor(branding.colores.texto, 20), // Lighter version for borders
    colorSurface: branding.colores.fondo,
    colorSurfaceCard: '#ffffff',
    colorTextPrimary: branding.colores.texto,
    colorTextSecondary: adjustColor(branding.colores.texto, 40), // Lighter version for secondary text
    colorDanger: '#ef4444',
    colorSuccess: '#10b981',
    colorWarning: '#f59e0b',
    fontFamily: extractFontFamily(branding.fuente_url),
    fontUrl: branding.fuente_url,
    nombreOrganizacion: branding.nombre_completo,
    nombreSistema: branding.nombre_corto,
    urlLogo: branding.logo_url,
    urlFavicon: branding.favicon_url,
  };
}

/**
 * Adjust color brightness (positive = lighter, negative = darker)
 */
export function adjustColor(hex: string, percent: number): string {
  // Remove # if present
  let color = hex.replace('#', '');
  
  // Handle 3-digit hex (e.g., #f00 -> #ff0000)
  if (color.length === 3) {
    color = color.split('').map(c => c + c).join('');
  }
  
  // Parse RGB
  const num = parseInt(color, 16);
  const r = (num >> 16) & 255;
  const g = (num >> 8) & 255;
  const b = num & 255;
  
  // For very dark colors (including black), use additive adjustment instead of multiplicative
  // This ensures black (#000000) becomes a dark gray when lightened
  const isVeryDark = (r + g + b) < 50;
  
  const adjust = (channel: number) => {
    if (isVeryDark && percent > 0) {
      // For very dark colors, use additive adjustment based on percentage of 255
      // This ensures black (#000000) becomes a dark gray when lightened
      // e.g., 20% lighter = 20% of 255 = 51 = #333333
      const newValue = Math.round(255 * percent / 100);
      return Math.max(0, Math.min(255, newValue));
    } else {
      // Standard multiplicative adjustment
      const newValue = Math.round(channel * (100 + percent) / 100);
      return Math.max(0, Math.min(255, newValue));
    }
  };
  
  const newR = adjust(r);
  const newG = adjust(g);
  const newB = adjust(b);
  
  return `#${((1 << 24) + (newR << 16) + (newG << 8) + newB).toString(16).slice(1)}`;
}

/**
 * Extract font family name from Google Fonts URL or return default
 */
export function extractFontFamily(fontUrl: string): string {
  if (!fontUrl) return 'Inter, system-ui, -apple-system, sans-serif';
  
  // Try to extract from Google Fonts URL: family=Inter:wght@400;500;600;700
  const familyMatch = fontUrl.match(/family=([^&]+)/);
  if (familyMatch) {
    const family = familyMatch[1].split(':')[0].replace(/\+/g, ' ');
    return `${family}, system-ui, -apple-system, sans-serif`;
  }
  
  return 'Inter, system-ui, -apple-system, sans-serif';
}

/**
 * Load cached branding from localStorage
 */
export function loadCachedBranding(): ThemeCacheEntry | null {
  if (typeof window === 'undefined') return null;
  
  try {
    const cached = localStorage.getItem(CACHE_KEY);
    if (!cached) return null;
    
    const entry: ThemeCacheEntry = JSON.parse(cached);
    const now = Date.now();
    
    // Check if timestamp is missing or invalid
    if (typeof entry.timestamp !== 'number' || isNaN(entry.timestamp)) {
      localStorage.removeItem(CACHE_KEY);
      return null;
    }
    
    // Check if cache is expired (24h TTL)
    if (now - entry.timestamp > CACHE_TTL_MS) {
      localStorage.removeItem(CACHE_KEY);
      return null;
    }
    
    return entry;
  } catch {
    return null;
  }
}

/**
 * Save branding to localStorage cache
 */
export function saveBrandingCache(branding: BrandingConfig, tokens: ThemeTokens): void {
  if (typeof window === 'undefined') return;
  
  try {
    const entry: ThemeCacheEntry = {
      branding,
      tokens,
      timestamp: Date.now(),
    };
    localStorage.setItem(CACHE_KEY, JSON.stringify(entry));
  } catch {
    // Silently fail if localStorage is unavailable
  }
}

/**
 * Clear branding cache
 */
export function clearBrandingCache(): void {
  if (typeof window === 'undefined') return;
  localStorage.removeItem(CACHE_KEY);
}

/**
 * Fetch branding configuration from API
 * Supports X-Subdomain header for multi-tenant deployments
 */
export async function fetchBranding(): Promise<{ branding: BrandingConfig; tokens: ThemeTokens }> {
  const subdomain = getSubdomain();
  
  const headers: Record<string, string> = {};
  if (subdomain) {
    headers['X-Subdomain'] = subdomain;
  }
  
  try {
    const response = await apiClient.get<BrandingConfig>(API_ENDPOINT, { headers });
    const raw: any = response.data;
    const branding: BrandingConfig = raw?.branding?.colores
      ? raw.branding
      : raw?.data?.colores
      ? raw.data
      : raw;
    const tokens = transformBrandingToTokens(branding);
    
    // Cache successful response
    saveBrandingCache(branding, tokens);
    
    return { branding, tokens };
  } catch (error) {
    // Try to load from cache on API failure
    const cached = loadCachedBranding();
    if (cached) {
      console.warn('Branding API failed, using cached data:', error);
      return { branding: cached.branding, tokens: cached.tokens };
    }
    
    // Return defaults as last resort
    console.error('Branding API failed and no cache available, using defaults:', error);
    return { 
      branding: DEFAULT_BRANDING_CONFIG, 
      tokens: DEFAULT_THEME_TOKENS 
    };
  }
}

/**
 * Apply theme tokens to CSS custom properties on document root
 */
export function applyThemeTokens(tokens: ThemeTokens): void {
  if (typeof document === 'undefined') return;
  
  const root = document.documentElement;
  
  // Core branding colors
  root.style.setProperty('--color-primary', tokens.colorPrimary);
  root.style.setProperty('--color-secondary', tokens.colorSecondary);
  root.style.setProperty('--color-accent', tokens.colorAccent);
  root.style.setProperty('--color-background', tokens.colorBackground);
  root.style.setProperty('--color-text', tokens.colorText);
  root.style.setProperty('--color-border', tokens.colorBorder);
  
  // Surface colors
  root.style.setProperty('--color-surface', tokens.colorSurface);
  root.style.setProperty('--color-surface-card', tokens.colorSurfaceCard);
  
  // Text colors
  root.style.setProperty('--color-text-primary', tokens.colorTextPrimary);
  root.style.setProperty('--color-text-secondary', tokens.colorTextSecondary);
  
  // Semantic colors
  root.style.setProperty('--color-danger', tokens.colorDanger);
  root.style.setProperty('--color-success', tokens.colorSuccess);
  root.style.setProperty('--color-warning', tokens.colorWarning);
  
  // Typography
  root.style.setProperty('--font-family', tokens.fontFamily);
  
  // Load custom font if provided
  if (tokens.fontUrl && tokens.fontUrl !== DEFAULT_THEME_TOKENS.fontUrl) {
    loadFont(tokens.fontUrl);
  }
}

/**
 * Load custom font from URL (Google Fonts or similar)
 */
function loadFont(fontUrl: string): void {
  if (typeof document === 'undefined') return;
  
  // Check if font is already loaded
  const existingLink = document.querySelector(`link[href="${fontUrl}"]`);
  if (existingLink) return;
  
  const link = document.createElement('link');
  link.rel = 'stylesheet';
  link.href = fontUrl;
  document.head.appendChild(link);
}

/**
 * Initialize theme on app startup
 * Returns the loaded tokens (from cache, API, or defaults)
 */
export async function initializeTheme(): Promise<ThemeTokens> {
  // Try cache first for instant paint
  const cached = loadCachedBranding();
  if (cached) {
    applyThemeTokens(cached.tokens);
    // Trigger background refresh
    fetchBranding().then(({ tokens }) => applyThemeTokens(tokens)).catch(console.error);
    return cached.tokens;
  }
  
  // No cache - fetch from API
  const { tokens } = await fetchBranding();
  applyThemeTokens(tokens);
  return tokens;
}