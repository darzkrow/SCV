// ==============================================================================
// API: Carnets / Credenciales
// ==============================================================================
import { apiClient } from './client';
import type { Carnet } from '../types';

/** Listar carnets de la sede */
export const listCarnets = async (
  sedeId: string,
  params?: { estado?: string; activo?: boolean }
): Promise<Carnet[]> => {
  const resp = (await apiClient.get<{ data: Carnet[] }>(`/sedes/${sedeId}/carnets/`, { params })).data;
  return resp.data ?? (resp as unknown as Carnet[]);
};

/** Crear un carnet individual */
export const createCarnet = async (
  sedeId: string,
  data: { numero: string }
): Promise<Carnet> => {
  const resp = (await apiClient.post<{ data: Carnet }>(`/sedes/${sedeId}/carnets/`, data)).data;
  return resp.data ?? (resp as unknown as Carnet);
};

/** Crear un lote de carnets usando ?lote=true del backend */
export const createCarnetLote = async (
  sedeId: string,
  data: { prefijo: string; inicio: number; cantidad: number }
): Promise<Carnet[]> => {
  const resp = (await apiClient.post<{ data: Carnet[] }>(`/sedes/${sedeId}/carnets/?lote=true`, data)).data;
  return resp.data ?? (resp as unknown as Carnet[]);
};

/** Actualizar estado de un carnet */
export const updateCarnet = async (
  sedeId: string,
  carnetId: string,
  data: Partial<Pick<Carnet, 'estado' | 'activo'>>
): Promise<Carnet> => {
  const resp = (await apiClient.patch<{ data: Carnet }>(`/sedes/${sedeId}/carnets/${carnetId}/`, data)).data;
  return resp.data ?? (resp as unknown as Carnet);
};

/** Eliminar un carnet */
export const deleteCarnet = async (sedeId: string, carnetId: string): Promise<void> =>
  await apiClient.delete(`/sedes/${sedeId}/carnets/${carnetId}/`);

/** Carnets disponibles (para selector en check-in) */
export const getCarnetsDisponibles = async (sedeId: string): Promise<Carnet[]> => {
  const resp = (await apiClient.get<{ data: Carnet[] }>(`/sedes/${sedeId}/carnets/disponibles/`)).data;
  return resp.data ?? (resp as unknown as Carnet[]);
};
