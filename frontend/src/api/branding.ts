// ==============================================================================
// API: Branding / Temas
// ==============================================================================
import { apiClient } from './client';
import type { BrandingConfig } from '../types';

/** Obtener branding activo (público, sin auth) */
export const getBrandingActivo = async (): Promise<BrandingConfig> =>
  (await apiClient.get('/branding/active/')).data;

/** Obtener configuración efectiva de una sede */
export const getConfigEfectiva = async (
  sedeId: string
): Promise<Record<string, unknown>> =>
  (await apiClient.get(`/sedes/${sedeId}/configuracion-efectiva/`)).data;
