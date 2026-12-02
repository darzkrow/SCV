// API helpers for Configuración y Departamentos
import { apiClient } from './client';
import type { ConfiguracionSede, Departamento, PaginatedResponseCustom, AreaFuncional, SedeUnidad, TerritorioEstado } from '../types';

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

// ==============================================================================
// MATRIZ TERRITORIAL / FUNCIONAL (Áreas Funcionales, SedeUnidades, Territorio)
// ==============================================================================

export const listAreas = async (naturaleza?: string): Promise<AreaFuncional[]> =>
  (await apiClient.get('/organizacion/areas/', { params: naturaleza ? { naturaleza } : undefined })).data.data;

export const createArea = async (data: {
  codigo: string;
  nombre: string;
  naturaleza: string;
  activa?: boolean;
}): Promise<AreaFuncional> =>
  (await apiClient.post('/organizacion/areas/', data)).data.data;

export const deleteArea = async (areaId: string): Promise<void> =>
  await apiClient.delete(`/organizacion/areas/${areaId}/`);

export const listSedeUnidades = async (sedeId: string, areaId?: string): Promise<SedeUnidad[]> =>
  (await apiClient.get(`/sedes/${sedeId}/unidades/`, { params: areaId ? { area: areaId } : undefined })).data.data;

export const createSedeUnidad = async (
  sedeId: string,
  data: { area: string; nombre_local: string; piso_ubicacion?: string; activa?: boolean }
): Promise<SedeUnidad> =>
  (await apiClient.post(`/sedes/${sedeId}/unidades/`, data)).data.data;

export const deleteSedeUnidad = async (sedeId: string, unidadId: string): Promise<void> =>
  await apiClient.delete(`/sedes/${sedeId}/unidades/${unidadId}/`);

export const getTerritorioCascade = async (soloMiArea = false): Promise<{ estados: TerritorioEstado[] }> =>
  (await apiClient.get('/organizacion/territorio/', { params: soloMiArea ? { solo_mi_area: '1' } : undefined })).data;

// ==============================================================================
// MÓDULO DE ALERTA DE ESTADÍA
// ==============================================================================

export interface VisitaEstadiaExcedida {
  id: string;
  codigo_visita: string;
  visitante_nombre: string;
  visitante_dni: string;
  carnet_numero?: string | null;
  oficina: string;
  hora_entrada: string | null;
  minutos_estadia: number;
}

export interface AlertaEstadiaConfig {
  activa: boolean;
  tiempo_max_minutos: number;
  visitas_excedidas: VisitaEstadiaExcedida[];
}

export const getAlertaEstadiaConfig = async (sedeId: string): Promise<AlertaEstadiaConfig> =>
  (await apiClient.get(`/sedes/${sedeId}/alerta-estadia/`)).data.data;

export const updateAlertaEstadiaConfig = async (
  sedeId: string,
  data: { activa?: boolean; tiempo_max_minutos?: number }
): Promise<AlertaEstadiaConfig> =>
  (await apiClient.patch(`/sedes/${sedeId}/alerta-estadia/`, data)).data.data;