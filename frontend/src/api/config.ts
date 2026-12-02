// API helpers for Configuración y Departamentos
import { apiClient } from './client';
import type { ConfiguracionSede, Departamento, PaginatedResponseCustom } from '../types';

export const listConfigSede = async (
  sedeId: string
): Promise<ConfiguracionSede[]> =>
  (await apiClient.get(`/sedes/${sedeId}/config/`)).data.data;

export const createConfigSede = async (
  sedeId: string,
  data: { clave: string; valor: any; descripcion?: string }
): Promise<ConfiguracionSede> =>
  (await apiClient.post(`/sedes/${sedeId}/config/`, data)).data.data;

export const getConfigSede = async (
  sedeId: string,
  configId: string
): Promise<ConfiguracionSede> =>
  (await apiClient.get(`/sedes/${sedeId}/config/${configId}/`)).data.data;

export const updateConfigSede = async (
  sedeId: string,
  configId: string,
  data: Partial<ConfiguracionSede>
): Promise<ConfiguracionSede> =>
  (await apiClient.patch(`/sedes/${sedeId}/config/${configId}/`, data)).data.data;

export const deleteConfigSede = async (sedeId: string, configId: string): Promise<void> =>
  await apiClient.delete(`/sedes/${sedeId}/config/${configId}/`);

// ==============================================================================
// DEPARTAMENTOS
// ==============================================================================

export const listDepartamentos = async (
  sedeId: string,
  params?: { page?: number; page_size?: number }
): Promise<PaginatedResponseCustom<Departamento>> =>
  (await apiClient.get(`/sedes/${sedeId}/departamentos/`, { params })).data;

export const createDepartamento = async (
  sedeId: string,
  data: { codigo: string; nombre: string; activo?: boolean }
): Promise<Departamento> =>
  (await apiClient.post(`/sedes/${sedeId}/departamentos/`, data)).data.data;

export const getDepartamento = async (
  sedeId: string,
  deptoId: string
): Promise<Departamento> =>
  (await apiClient.get(`/sedes/${sedeId}/departamentos/${deptoId}/`)).data.data;

export const updateDepartamento = async (
  sedeId: string,
  deptoId: string,
  data: Partial<Departamento>
): Promise<Departamento> =>
  (await apiClient.patch(`/sedes/${sedeId}/departamentos/${deptoId}/`, data)).data.data;

export const deleteDepartamento = async (sedeId: string, deptoId: string): Promise<void> =>
  await apiClient.delete(`/sedes/${sedeId}/departamentos/${deptoId}/`);