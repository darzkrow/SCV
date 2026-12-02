// ==============================================================================
// API: Estacionamiento
// ==============================================================================
import { apiClient } from './client';

export interface EstacionamientoItem {
  id: string;
  visita: string;
  visita_codigo?: string;
  visitante_nombre?: string;
  carnet_numero?: string;
  placa: string;
  zona: string;
  plaza_numero: string;
  marca_modelo?: string;
  color?: string;
  nivel?: string;
  estado: 'OCUPADO' | 'LIBERADO' | string;
  hora_ingreso: string;
  hora_salida?: string | null;
}

/** Listar registros de estacionamiento */
export const listPuestos = async (
  sedeId: string,
  params?: { zona?: string; estado?: string; placa?: string }
): Promise<EstacionamientoItem[]> => {
  const resp = (await apiClient.get<{ data: EstacionamientoItem[] }>(`/sedes/${sedeId}/estacionamiento/`, { params })).data;
  return resp.data ?? (resp as unknown as EstacionamientoItem[]);
};

/** Obtener vehículos actualmente activos en estacionamiento (para dashboard) */
export const getPuestosActivos = async (
  sedeId: string
): Promise<EstacionamientoItem[]> => {
  const resp = (await apiClient.get<{ data: EstacionamientoItem[] }>(`/sedes/${sedeId}/estacionamiento/activos/`)).data;
  return resp.data ?? (resp as unknown as EstacionamientoItem[]);
};

/** Registrar ingreso vehicular (check-in vehicular) */
export const ocuparPuesto = async (
  sedeId: string,
  data: { visita_id: string; placa: string; zona: string; plaza_numero: string; marca_modelo?: string; color?: string; nivel?: string }
): Promise<EstacionamientoItem> => {
  const resp = (await apiClient.post<{ data: EstacionamientoItem }>(`/sedes/${sedeId}/estacionamiento/`, data)).data;
  return resp.data ?? (resp as unknown as EstacionamientoItem);
};

/** Liberar un puesto (salida vehicular) - requiere estado_carnet */
export const liberarPuesto = async (
  sedeId: string,
  estacionamientoId: string,
  estado_carnet: 'DEVUELTO' | 'EXTRAVIADO' | 'RETENIDO' | 'DAÑADO',
  observaciones_seguridad?: string
): Promise<EstacionamientoItem> => {
  const resp = (await apiClient.patch<{ data: EstacionamientoItem }>(`/sedes/${sedeId}/estacionamiento/${estacionamientoId}/`, {
    estado_carnet,
    observaciones_seguridad,
  })).data;
  return resp.data ?? (resp as unknown as EstacionamientoItem);
};

export interface PuestoSedeItem {
  id: string;
  numero: string;
  zona: string;
  nivel?: string;
  ocupado: boolean;
  estado_actual: 'DISPONIBLE' | 'OCUPADO';
}

export interface CroquisSedeResponse {
  sede_id: string;
  sede_codigo?: string;
  sede_nombre?: string;
  version: number;
  documento: any | null;
  actualizado_en: string | null;
}

/** Obtener croquis vectorial persistido para la sede/sucursal */
export const getCroquisSede = async (sedeId: string): Promise<CroquisSedeResponse> => {
  const resp = (await apiClient.get<{ data: CroquisSedeResponse }>(`/sedes/${sedeId}/estacionamiento/croquis/`)).data;
  return resp.data ?? (resp as unknown as CroquisSedeResponse);
};

/** Guardar croquis vectorial de la sede/sucursal y sincronizar puestos */
export const saveCroquisSede = async (sedeId: string, documento: unknown): Promise<CroquisSedeResponse> => {
  const resp = (await apiClient.put<{ data: CroquisSedeResponse }>(`/sedes/${sedeId}/estacionamiento/croquis/`, {
    documento,
  })).data;
  return resp.data ?? (resp as unknown as CroquisSedeResponse);
};

/** Listar catálogo oficial de puestos físicos de la sede/sucursal */
export const listPuestosSede = async (sedeId: string): Promise<PuestoSedeItem[]> => {
  const resp = (await apiClient.get<{ data: PuestoSedeItem[] }>(`/sedes/${sedeId}/estacionamiento/puestos/`)).data;
  return resp.data ?? (resp as unknown as PuestoSedeItem[]);
};
