// API helpers for Audit module
import { apiClient } from './client';
import type { Auditoria, Incidente } from '../types/audit';

export const listAuditorias = async (): Promise<Auditoria[]> =>
  (await apiClient.get('/api/audit/logs/')).data;

export const listIncidentes = async (params?: { status?: string; tipo?: string }): Promise<Incidente[]> =>
  (await apiClient.get('/api/audit/incidentes/', { params })).data;

export const createIncidente = async (data: {
  tipo: string;
  descripcion: string;
  prioridad?: string;
  usuario?: string;
}): Promise<Incidente> =>
  (await apiClient.post('/api/audit/incidentes/', data)).data;

export const updateIncidente = async (id: number, data: Partial<Incidente>): Promise<Incidente> =>
  (await apiClient.patch(`/api/audit/incidentes/${id}/`, data)).data;

export const deleteIncidente = async (id: number): Promise<void> =>
  await apiClient.delete(`/api/audit/incidentes/${id}/`);
