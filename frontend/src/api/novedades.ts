// ==============================================================================
// API: Libro de Novedades
// ==============================================================================
import { apiClient } from './client';
import type { EntradaNovedad, PaginatedResponseCustom } from '../types';

export type { EntradaNovedad };

export interface TurnoGuardia {
  id: string;
  numero_folio: string;
  turno: string;
  turno_display: string;
  fecha: string;
  hora_inicio: string;
  hora_fin: string | null;
  guardia_relevo_nombre: string;
  supervisor_cierre_nombre: string | null;
  is_closed: boolean;
  seal_hash: string | null;
  total_entradas: number;
  created_at: string;
}

/** Listar turnos de guardia */
export const listTurnos = async (
  sedeId: string,
  params?: { fecha?: string; is_closed?: boolean; page?: number; page_size?: number }
): Promise<TurnoGuardia[]> =>
  (await apiClient.get(`/sedes/${sedeId}/novedades/turnos/`, { params })).data.data;

/** Obtener turno activo actual */
export const getTurnoActivo = async (
  sedeId: string
): Promise<TurnoGuardia | null> => {
  const resp = await apiClient.get(`/sedes/${sedeId}/novedades/turnos/activo/`);
  return resp.data.data ?? null;
};

/** Obtener detalle de un turno */
export const getTurno = async (
  sedeId: string,
  turnoId: string
): Promise<TurnoGuardia> => {
  const resp = await apiClient.get(`/sedes/${sedeId}/novedades/turnos/${turnoId}/`);
  return resp.data.data;
};

/** Crear un nuevo turno (abrir turno) */
export const crearTurno = async (
  sedeId: string,
  data: {
    guardia_id?: string;
    turno?: string;
    fecha?: string;
    observaciones?: string;
  }
): Promise<TurnoGuardia> => {
  const resp = await apiClient.post(`/sedes/${sedeId}/novedades/turnos/`, data);
  return resp.data.data;
};

/** Cerrar un turno */
export const cerrarTurno = async (
  sedeId: string,
  turnoId: string,
  data: { supervisor_id?: string; observaciones?: string }
): Promise<TurnoGuardia> => {
  const resp = await apiClient.post(`/sedes/${sedeId}/novedades/turnos/${turnoId}/cerrar/`, data);
  return resp.data.data;
};

/** Generar PDF de un turno */
export const generarPDF = async (
  sedeId: string,
  turnoId: string
): Promise<Blob> => {
  const response = await apiClient.get(`/sedes/${sedeId}/novedades/turnos/${turnoId}/pdf/`, {
    responseType: 'blob',
  });
  return response.data;
};

/** Listar entradas de novedad */
export const listEntradas = async (
  sedeId: string,
  params?: { turno_id?: string; tipo?: string; severidad?: string; page?: number; page_size?: number }
): Promise<EntradaNovedad[]> => {
  const resp = await apiClient.get(`/sedes/${sedeId}/novedades/entradas/`, { params });
  return resp.data.data;
};

/** Crear una entrada de novedad */
export const crearEntrada = async (
  sedeId: string,
  formData: FormData
): Promise<EntradaNovedad> => {
  const response = await apiClient.post(`/sedes/${sedeId}/novedades/entradas/`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return response.data.data;
};

/** Generar y descargar PDF individual de un asiento */
export const generarEntradaPDF = async (sedeId: string, entradaId: string): Promise<Blob> => {
  const response = await apiClient.get(`/sedes/${sedeId}/novedades/entradas/${entradaId}/pdf/`, {
    responseType: 'blob',
  });
  return response.data;
};

/** Asentar Fe de Erratas vinculada a un asiento existente (sin modificar el original) */
export const crearFeErratas = async (
  sedeId: string,
  entradaId: string,
  descripcion: string,
  motivo = ''
): Promise<EntradaNovedad> => {
  const response = await apiClient.patch(`/sedes/${sedeId}/novedades/entradas/${entradaId}/`, {
    descripcion,
    motivo,
  });
  return response.data.data;
};

/** Validar QR de un folio (endpoint público) */
export const validarQR = async (
  folio: string,
  token: string
): Promise<{ valid: boolean; folio: string; seal_hash: string; match: boolean; timestamp?: string; turno?: TurnoGuardia }> => {
  const response = await apiClient.get(`/novedades/validate/${folio}/`, {
    params: token ? { token } : undefined,
  });
  return response.data?.data ?? response.data;
};

/** Validar QR y obtener turno actualizado (endpoint autenticado) */
export const validarQRTurno = async (
  sedeId: string,
  folio: string,
  token?: string
): Promise<{ valid: boolean; folio: string; seal_hash: string; match: boolean; timestamp?: string; turno?: TurnoGuardia }> => {
  const response = await apiClient.get(`/sedes/${sedeId}/novedades/validate/${folio}/`, {
    params: token ? { token } : undefined,
  });
  return response.data?.data ?? response.data;
};

// --- Cronograma de Guardia ---

export type TurnoCodigo = 'manana' | 'tarde' | 'noche';

export interface CronogramaGuardiaItem {
  id: string;
  sede: string;
  fecha: string;
  turno: TurnoCodigo;
  turno_display: string;
  guardia_usuario: string | null;
  guardia_usuario_username: string | null;
  guardia_nombre: string;
  guardia_dni: string;
  guardia_telefono: string;
  puesto_area?: string | null;
  puesto_area_nombre?: string | null;
  puesto: string;
  observaciones: string;
  activo: boolean;
  creado_en: string;
}

export interface PuestoVigilancia {
  id: string;
  nombre: string;
  codigo: string;
  descripcion?: string;
}

export interface PuestoCoberturaItem extends PuestoVigilancia {
  guardia_actual: CronogramaGuardiaItem | null;
}

export interface EnTurnoResponse {
  fecha: string;
  turno_actual: TurnoCodigo;
  turno_actual_display: string;
  en_turno_ahora: CronogramaGuardiaItem[];
  programados_hoy: CronogramaGuardiaItem[];
  puestos_cobertura?: PuestoCoberturaItem[];
}

export interface GuardiaSistema {
  id: string;
  username: string;
  nombre_completo: string;
  rol: string;
}

/** Listar cronograma de guardia por sede y rango de fechas/turno */
export const listCronograma = async (
  sedeId: string,
  params?: { fecha?: string; fecha_inicio?: string; fecha_fin?: string; turno?: TurnoCodigo }
): Promise<CronogramaGuardiaItem[]> => {
  const resp = await apiClient.get(`/sedes/${sedeId}/novedades/cronograma/`, { params });
  return resp.data.data ?? [];
};

/** Consultar quién está de guardia en el turno actual */
export const getEnTurno = async (sedeId: string): Promise<EnTurnoResponse> => {
  const resp = await apiClient.get(`/sedes/${sedeId}/novedades/cronograma/en-turno/`);
  return resp.data.data;
};

/** Listar usuarios del sistema habilitados como guardias en la sede */
export const listGuardiasSistema = async (sedeId: string): Promise<GuardiaSistema[]> => {
  const resp = await apiClient.get(`/sedes/${sedeId}/novedades/cronograma/guardias/`);
  return resp.data.data ?? [];
};

/** Crear asignación en el cronograma de guardia */
export const createCronograma = async (
  sedeId: string,
  data: {
    fecha: string;
    turno: TurnoCodigo;
    guardia_usuario?: string | null;
    guardia_nombre: string;
    guardia_dni?: string;
    guardia_telefono: string;
    puesto_area?: string | null;
    puesto?: string;
    observaciones?: string;
  }
): Promise<CronogramaGuardiaItem> => {
  const resp = await apiClient.post(`/sedes/${sedeId}/novedades/cronograma/`, data);
  return resp.data.data;
};

/** Actualizar asignación del cronograma de guardia */
export const updateCronograma = async (
  sedeId: string,
  id: string,
  data: Partial<{
    fecha: string;
    turno: TurnoCodigo;
    guardia_usuario: string | null;
    guardia_nombre: string;
    guardia_dni: string;
    guardia_telefono: string;
    puesto: string;
    observaciones: string;
    activo: boolean;
  }>
): Promise<CronogramaGuardiaItem> => {
  const resp = await apiClient.patch(`/sedes/${sedeId}/novedades/cronograma/${id}/`, data);
  return resp.data.data;
};

/** Eliminar asignación del cronograma de guardia */
export const deleteCronograma = async (sedeId: string, id: string): Promise<void> => {
  await apiClient.delete(`/sedes/${sedeId}/novedades/cronograma/${id}/`);
};

/** Listar puestos / puntos de vigilancia de la sede */
export const listPuestosVigilancia = async (sedeId: string): Promise<PuestoVigilancia[]> => {
  const resp = await apiClient.get(`/sedes/${sedeId}/novedades/cronograma/puestos/`);
  return resp.data.data ?? [];
};

/** Crear un puesto / punto de vigilancia en la sede */
export const createPuestoVigilancia = async (
  sedeId: string,
  data: { nombre: string; descripcion?: string }
): Promise<PuestoVigilancia> => {
  const resp = await apiClient.post(`/sedes/${sedeId}/novedades/cronograma/puestos/`, data);
  return resp.data.data;
};

/** Desactivar un puesto de vigilancia en la sede */
export const deletePuestoVigilancia = async (sedeId: string, id: string): Promise<void> => {
  await apiClient.delete(`/sedes/${sedeId}/novedades/cronograma/puestos/`, { params: { id } });
};
