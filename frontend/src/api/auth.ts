// ==============================================================================
// API: Autenticación
// ==============================================================================
import { apiClient } from './client';
import type { LoginResponse, TokenRefreshResponse } from '../types';

/** Iniciar sesión */
export const login = async (
  username: string,
  password: string
): Promise<LoginResponse> =>
  (await apiClient.post<LoginResponse>('/auth/login/', { username, password })).data;

/** Refrescar el token de acceso */
export const refreshToken = async (refresh: string): Promise<TokenRefreshResponse> =>
  (await apiClient.post<TokenRefreshResponse>('/auth/refresh/', { refresh })).data;

/** Cerrar sesión (blacklist refresh token) */
export const logout = async (refresh: string): Promise<void> =>
  await apiClient.post('/auth/logout/', { refresh });
