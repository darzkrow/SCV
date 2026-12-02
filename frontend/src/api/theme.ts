import { apiClient } from './client';
import type { UserThemePreferences } from '../config/themePresets';

export interface UserThemeConfigResponse extends UserThemePreferences {
  user_id: string;
  actualizado_en: string | null;
}

export const getUserThemeConfig = async (): Promise<UserThemeConfigResponse> => {
  const resp = await apiClient.get<{ data: UserThemeConfigResponse }>('/usuarios/me/tema/');
  return resp.data.data;
};

export const saveUserThemeConfig = async (
  prefs: UserThemePreferences
): Promise<UserThemeConfigResponse> => {
  const resp = await apiClient.put<{ data: UserThemeConfigResponse }>('/usuarios/me/tema/', prefs);
  return resp.data.data;
};
