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
  id?: number | null;
  sede_id: string;
  sede_codigo?: string;
  sede_nombre?: string;
  nombre?: string;
  tipo?: string;
  version: number;
  documento: any | null;
  actualizado_en: string | null;
}

export type TipoSubEstacionamiento = 'SOTANO' | 'PATIO' | 'EDIFICIO' | 'ANEXO' | 'OTRO';

export interface SubEstacionamiento {
  id: number;
  sede_id: string;
  sede_codigo?: string;
  sede_nombre?: string;
  nombre: string;
  tipo: TipoSubEstacionamiento;
  descripcion?: string;
  es_principal: boolean;
  activo: boolean;
  version: number;
  puestos_count: number;
  actualizado_en: string | null;
  documento?: any;
}

/** Obtener croquis vectorial persistido para la sede/sucursal */
export const getCroquisSede = async (sedeId: string, subId?: number): Promise<CroquisSedeResponse> => {
  const resp = (await apiClient.get<{ data: CroquisSedeResponse }>(`/sedes/${sedeId}/estacionamiento/croquis/`, {
    params: subId ? { sub_id: subId } : undefined,
  })).data;
  return resp.data ?? (resp as unknown as CroquisSedeResponse);
};

/** Guardar croquis vectorial de la sede/sucursal y sincronizar puestos */
export const saveCroquisSede = async (sedeId: string, documento: unknown, subId?: number): Promise<CroquisSedeResponse> => {
  const resp = (await apiClient.put<{ data: CroquisSedeResponse }>(`/sedes/${sedeId}/estacionamiento/croquis/`, {
    documento,
    ...(subId ? { sub_id: subId } : {}),
  })).data;
  return resp.data ?? (resp as unknown as CroquisSedeResponse);
};

export const listSubEstacionamientos = async (sedeId: string): Promise<SubEstacionamiento[]> => {
  const resp = (await apiClient.get<{ data: SubEstacionamiento[] }>(`/sedes/${sedeId}/estacionamiento/subestacionamientos/`)).data;
  return resp.data ?? (resp as unknown as SubEstacionamiento[]);
};

export const createSubEstacionamiento = async (
  sedeId: string,
  data: { nombre: string; tipo: TipoSubEstacionamiento; descripcion?: string; documento?: unknown }
): Promise<SubEstacionamiento> => {
  const resp = (await apiClient.post<{ data: SubEstacionamiento }>(`/sedes/${sedeId}/estacionamiento/subestacionamientos/`, data)).data;
  return resp.data ?? (resp as unknown as SubEstacionamiento);
};

export const getSubEstacionamiento = async (sedeId: string, subId: number): Promise<SubEstacionamiento> => {
  const resp = (await apiClient.get<{ data: SubEstacionamiento }>(`/sedes/${sedeId}/estacionamiento/subestacionamientos/${subId}/`)).data;
  return resp.data ?? (resp as unknown as SubEstacionamiento);
};

export const saveSubEstacionamiento = async (
  sedeId: string,
  subId: number,
  data: { nombre?: string; tipo?: TipoSubEstacionamiento; descripcion?: string; documento?: unknown }
): Promise<SubEstacionamiento> => {
  const resp = (await apiClient.patch<{ data: SubEstacionamiento }>(`/sedes/${sedeId}/estacionamiento/subestacionamientos/${subId}/`, data)).data;
  return resp.data ?? (resp as unknown as SubEstacionamiento);
};

export const deleteSubEstacionamiento = async (sedeId: string, subId: number): Promise<void> => {
  await apiClient.delete(`/sedes/${sedeId}/estacionamiento/subestacionamientos/${subId}/`);
};

/** Listar catálogo oficial de puestos físicos de la sede/sucursal */
export const listPuestosSede = async (sedeId: string): Promise<PuestoSedeItem[]> => {
  const resp = (await apiClient.get<{ data: PuestoSedeItem[] }>(`/sedes/${sedeId}/estacionamiento/puestos/`)).data;
  return resp.data ?? (resp as unknown as PuestoSedeItem[]);
};
