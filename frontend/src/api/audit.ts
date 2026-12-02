// API helpers for Audit module
import { apiClient } from './client';
import type { AuditoriaPaginada, Incidente } from '../types/audit';

export const listAuditorias = async (
  sedeId: string,
  params?: {
    accion?: string;
    entidad?: string;
    username?: string;
    search?: string;
    fecha_inicio?: string;
    fecha_fin?: string;
    page?: number;
    page_size?: number;
  }
): Promise<AuditoriaPaginada> =>
  (await apiClient.get(`/sedes/${sedeId}/auditoria/`, { params })).data;

export const exportAuditoriasCsv = async (
  sedeId: string,
  params?: {
    fecha_inicio?: string;
    fecha_fin?: string;
    accion?: string;
    entidad?: string;
    usuario?: string;
  }
): Promise<Blob> => {
  const response = await apiClient.get(`/sedes/${sedeId}/auditoria/export/`, {
    params,
    responseType: 'blob',
  });
  return response.data;
};

export const verificarIntegridadAuditoria = async (
  sedeId: string
): Promise<{ valid: boolean; checked: number; errors: any[]; last_hash: string }> =>
  (await apiClient.get(`/sedes/${sedeId}/auditoria/integridad/`)).data.data;

export const listIncidentes = async (
  sedeId: string,
  params?: { severidad?: string; visita_id?: string }
): Promise<{ data: Incidente[] }> =>
  (await apiClient.get(`/sedes/${sedeId}/auditoria/incidentes/`, { params })).data;

export const getIncidente = async (
  sedeId: string,
  incidenteId: string
): Promise<{ data: Incidente }> =>
  (await apiClient.get(`/sedes/${sedeId}/auditoria/incidentes/${incidenteId}/`)).data;

export const updateIncidente = async (
  sedeId: string,
  incidenteId: string,
  data: { severidad?: string; descripcion?: string }
): Promise<{ data: Incidente }> =>
  (await apiClient.patch(`/sedes/${sedeId}/auditoria/incidentes/${incidenteId}/`, data)).data;

export const createIncidente = async (
  sedeId: string,
  data: {
    visita: string;
    descripcion: string;
    severidad: string;
  }
): Promise<{ data: Incidente }> =>
  (await apiClient.post(`/sedes/${sedeId}/auditoria/incidentes/`, data)).data;