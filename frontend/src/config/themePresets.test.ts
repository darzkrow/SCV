import { describe, it, expect } from 'vitest';
import {
  THEME_PRESETS,
  getContrastText,
  generateHarmonicPalette,
} from './themePresets';

describe('Dynamic Theme Engine (Presets, Dark Mode & WCAG)', () => {
  it('provides at least 5 predefined theme presets', () => {
    expect(THEME_PRESETS.length).toBeGreaterThanOrEqual(5);
  });

  it('computes WCAG contrast text automatically for light and dark primary colors', () => {
    expect(getContrastText('#1e3a8a')).toBe('#ffffff');
    expect(getContrastText('#fef08a')).toBe('#0f172a');
  });

  it('never uses pure black (#000000) for dark mode surfaces', () => {
    const pal = generateHarmonicPalette('#1e3a8a', true, 'corporate-blue');
    expect(pal.surface.toLowerCase()).not.toBe('#000000');
    expect(pal.surfaceCard.toLowerCase()).not.toBe('#000000');
    expect(pal.surface).not.toBe(pal.surfaceCard);
  });
});
