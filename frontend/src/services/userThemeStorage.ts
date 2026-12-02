import {
  DEFAULT_USER_THEME,
  applyUserThemeToDocument,
  type UserThemePreferences,
} from '../config/themePresets';

const LAST_THEME_KEY = 'scv_theme_last';
const userThemeKey = (userId: string) => `scv_theme_user_${userId}`;

export function loadLocalUserTheme(userId?: string | null): UserThemePreferences {
  try {
    const raw =
      (userId ? localStorage.getItem(userThemeKey(userId)) : null) ||
      localStorage.getItem(LAST_THEME_KEY);
    if (!raw) return DEFAULT_USER_THEME;
    const parsed = JSON.parse(raw);
    return {
      preset_id: parsed.preset_id || DEFAULT_USER_THEME.preset_id,
      mode: parsed.mode || DEFAULT_USER_THEME.mode,
      primary_color: parsed.primary_color || DEFAULT_USER_THEME.primary_color,
      border_radius: parsed.border_radius || DEFAULT_USER_THEME.border_radius,
      density: parsed.density || DEFAULT_USER_THEME.density,
    };
  } catch {
    return DEFAULT_USER_THEME;
  }
}

export function saveLocalUserTheme(prefs: UserThemePreferences, userId?: string | null): void {
  try {
    const serialized = JSON.stringify(prefs);
    localStorage.setItem(LAST_THEME_KEY, serialized);
    if (userId) {
      localStorage.setItem(userThemeKey(userId), serialized);
    }
    applyUserThemeToDocument(prefs);
  } catch {
    // Ignorar errores de cuota en storage
  }
}
