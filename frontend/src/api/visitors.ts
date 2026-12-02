// ==============================================================================
// API: Visitas y Visitantes
// ==============================================================================
import { apiClient } from './client';
import type { Visita, Visitante, Sede, PaginatedResponseCustom } from '../types';

// --- Sedes ---

/** Obtener lista de sedes */
export const listSedes = async (
  sedeId: string,
  params?: { page?: number; page_size?: number }
): Promise<PaginatedResponseCustom<Sede>> =>
  (await apiClient.get(`/organizacion/sedes/`, { params })).data;

// --- Visitas ---

/** Obtener todas las visitas de la sede (paginado) */
export const listVisitas = async (
  sedeId: string,
  params?: { page?: number; page_size?: number; estado?: string; fecha_cita?: string }
): Promise<PaginatedResponseCustom<Visita>> =>
  (await apiClient.get(`/sedes/${sedeId}/visitas/`, { params })).data;

/** Obtener visitas activas de la sede */
export const getVisitasActivas = async (sedeId: string): Promise<Visita[]> =>
  (await apiClient.get(`/sedes/${sedeId}/visitas/activas/`)).data;

/** Buscar visitas con filtros */
export const buscarVisitas = async (
  sedeId: string,
  params: { q?: string; estado?: string; fecha?: string }
): Promise<PaginatedResponseCustom<Visita>> =>
  (await apiClient.get(`/sedes/${sedeId}/visitas/buscar/`, { params })).data;

/** Pre-registro de visita */
export const preRegistrarVisita = async (
  sedeId: string,
  data: {
    tipo_documento: string;
    dni: string;
    nombre_completo: string;
    telefono_e164: string;
    departamento: string;  // UUID del departamento
    anfitrion_nombre: string;
    fecha_cita: string;
    hora_cita_estimada?: string;
    tipo_ingreso: string;
    numero_acompanantes?: number;
    observaciones_recepcion?: string;
    consentimiento_datos: boolean;
  }
): Promise<{ codigo_visita: string; visita: Visita }> =>
  (await apiClient.post(`/sedes/${sedeId}/visitas/pre-registro/`, data)).data;

/** Ejecutar check-in de una visita (multipart/form-data) */
export const checkIn = async (
  sedeId: string,
  visitaId: string,
  data: FormData  // carnet_id, foto, observaciones_recepcion?, observaciones_seguridad?, placa?, marca_modelo?, color?, zona?, nivel?, plaza_numero?
): Promise<Visita> => {
  const response = await apiClient.post(`/sedes/${sedeId}/visitas/${visitaId}/check-in/`, data, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return response.data;
};

/** Ejecutar check-out de una visita */
export const checkOut = async (
  sedeId: string,
  visitaId: string,
  data: { estado_carnet: 'DEVUELTO' | 'EXTRAVIADO' | 'RETENIDO' | 'DAÑADO'; observaciones_seguridad?: string; incidente_descripcion?: string }
): Promise<Visita> =>
  (await apiClient.post(`/sedes/${sedeId}/visitas/${visitaId}/check-out/`, data)).data;

/** Subir foto de visitante */
export const subirFotoVisitante = async (
  sedeId: string,
  visitanteId: string,
  foto: Blob
): Promise<{ url: string }> => {
  const formData = new FormData();
  formData.append('foto', foto, 'foto.jpg');
  return (
    await apiClient.post(`/sedes/${sedeId}/visitantes/${visitanteId}/foto/`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  ).data;
};

// --- Visitantes (Directorio Global) ---

/** Buscar visitantes globalmente (paginado) */
export const buscarVisitantes = async (
  sedeId: string,
  params?: { q?: string; page?: number; page_size?: number }
): Promise<PaginatedResponseCustom<Visitante>> =>
  (await apiClient.get(`/sedes/${sedeId}/visitantes/`, { params })).data;

/** Obtener historial de visitas de un visitante */
export const getHistorialVisitante = async (
  sedeId: string,
  visitanteId: string,
  params?: { page?: number; page_size?: number }
): Promise<PaginatedResponseCustom<Visita>> =>
  (await apiClient.get(`/sedes/${sedeId}/visitantes/${visitanteId}/visitas/`, { params })).data;

export interface EmpresaItem {
  id: string;
  nombre: string;
  rif: string;
  activa: boolean;
}

/** Buscar o listar empresas procedentes de la organización */
export const listEmpresas = async (
  sedeId: string,
  q?: string
): Promise<EmpresaItem[]> => {
  const resp = (await apiClient.get<{ data: EmpresaItem[] }>(`/sedes/${sedeId}/empresas/`, { params: q ? { q } : undefined })).data;
  return resp.data ?? (resp as unknown as EmpresaItem[]);
};

/** Registrar nueva empresa (detecta duplicados normalizados) */
export const createEmpresa = async (
  sedeId: string,
  data: { nombre: string; rif?: string }
): Promise<EmpresaItem> => {
  const resp = (await apiClient.post<{ data: EmpresaItem }>(`/sedes/${sedeId}/empresas/`, data)).data;
  return resp.data ?? (resp as unknown as EmpresaItem);
};

// --- Autoridades / Acceso Directo VIP ---

export interface AutoridadVIP {
  id: string;
  tipo_documento: 'V' | 'E' | 'P' | 'J';
  dni: string;
  nombre_completo: string;
  cargo_institucional: string;
  telefono_e164: string;
  carnet_permanente?: string | null;
  carnet_permanente_id?: string | null;
  carnet_permanente_numero: string | null;
  en_instalaciones: boolean;
  visita_activa_id: string | null;
  visita_activa_entrada?: string | null;
  ultima_entrada?: string | null;
}

/** Listar autoridades / VIPs con pase directo */
export const listVIPs = async (sedeId: string): Promise<AutoridadVIP[]> => {
  const resp = (await apiClient.get<{ data: AutoridadVIP[] }>(`/sedes/${sedeId}/vip/`)).data;
  return resp.data ?? [];
};

/** Pre-registrar autoridad / VIP con carnet permanente */
export const createVIP = async (
  sedeId: string,
  data: {
    tipo_documento?: 'V' | 'E' | 'P' | 'J';
    dni: string;
    nombre_completo: string;
    cargo_institucional: string;
    telefono_e164?: string;
    carnet_id?: string | null;
    carnet_numero?: string;
  }
): Promise<AutoridadVIP> => {
  const resp = (await apiClient.post<{ data: AutoridadVIP }>(`/sedes/${sedeId}/vip/`, data)).data;
  return resp.data;
};

/** Actualizar autoridad / VIP o cambiar su carnet permanente */
export const updateVIP = async (
  sedeId: string,
  id: string,
  data: Partial<{
    nombre_completo: string;
    cargo_institucional: string;
    telefono_e164: string;
    carnet_id: string | null;
    carnet_numero: string;
  }>
): Promise<AutoridadVIP> => {
  const resp = (await apiClient.patch<{ data: AutoridadVIP }>(`/sedes/${sedeId}/vip/${id}/`, data)).data;
  return resp.data;
};

/** Retirar perfil VIP (libera carnet permanente) */
export const deleteVIP = async (sedeId: string, id: string): Promise<void> => {
  await apiClient.delete(`/sedes/${sedeId}/vip/${id}/`);
};

/** Registrar pase directo de entrada (1 clic) para una autoridad VIP */
export const ingresoDirectoVIP = async (
  sedeId: string,
  id: string,
  data?: {
    carnet_id?: string;
    carnet_numero?: string;
    departamento_id?: string;
    anfitrion_nombre?: string;
    tipo_ingreso?: 'PEATONAL' | 'VEHICULAR';
    numero_acompanantes?: number;
  }
): Promise<{ vip: AutoridadVIP; visita: Visita }> => {
  const resp = (
    await apiClient.post<{ data: { vip: AutoridadVIP; visita: Visita } }>(
      `/sedes/${sedeId}/vip/${id}/ingreso-directo/`,
      data ?? {}
    )
  ).data;
  return resp.data;
};

/** Registrar salida directa (1 clic) para una autoridad VIP sin liberar su carnet permanente */
export const salidaDirectaVIP = async (sedeId: string, id: string): Promise<AutoridadVIP> => {
  const resp = (
    await apiClient.post<{ data: AutoridadVIP }>(`/sedes/${sedeId}/vip/${id}/salida-directa/`, {})
  ).data;
  return resp.data;
};

// ─────────────────────────────────────────────────────────────────────────────
// Catálogo Estructurado de Vehículos (Tipo -> Marca -> Modelo)
// ─────────────────────────────────────────────────────────────────────────────

export type VehiculoTipoCode = 'AUTOMOVIL' | 'CAMIONETA' | 'SUV' | 'MOTO' | 'CARGA' | 'OTRO';

export interface VehiculoTipoOption {
  value: VehiculoTipoCode;
  label: string;
}

export interface VehiculoCatalogoModelo {
  id: string;
  nombre: string;
}

export interface VehiculoCatalogoMarca {
  id: string;
  tipo_vehiculo: VehiculoTipoCode;
  nombre: string;
  modelos: VehiculoCatalogoModelo[];
}

export interface VehiculoCatalogoResponse {
  tipos: VehiculoTipoOption[];
  marcas: VehiculoCatalogoMarca[];
}

export const getVehiculoCatalogo = async (
  sedeId: string,
  tipoVehiculo?: VehiculoTipoCode
): Promise<VehiculoCatalogoResponse> => {
  const params = tipoVehiculo ? { tipo_vehiculo: tipoVehiculo } : undefined;
  const resp = (
    await apiClient.get<{ data: VehiculoCatalogoResponse }>(
      `/sedes/${sedeId}/vehiculos/catalogo/`,
      { params }
    )
  ).data;
  return resp.data;
};

export const addVehiculoCatalogo = async (
  sedeId: string,
  payload: { tipo_vehiculo: VehiculoTipoCode; marca: string; modelo?: string }
): Promise<{
  marca: { id: string; tipo_vehiculo: VehiculoTipoCode; nombre: string };
  modelo: VehiculoCatalogoModelo | null;
}> => {
  const resp = (
    await apiClient.post<{
      data: {
        marca: { id: string; tipo_vehiculo: VehiculoTipoCode; nombre: string };
        modelo: VehiculoCatalogoModelo | null;
      };
    }>(`/sedes/${sedeId}/vehiculos/catalogo/`, payload)
  ).data;
  return resp.data;
};

export interface ReportesMetricasData {
  alcance: 'GLOBAL' | 'SEDE';
  can_global: boolean;
  periodo: 'HOY' | 'SEMANA' | 'MES';
  kpis: {
    total: number;
    en_sitio: number;
    avg_minutos: number;
    pct_vehicular: number;
    retorno_carnets_pct: number;
    incidencias_carnets: number;
    total_carnets: number;
  };
  hourly: Array<{ hora: string; visitas: number }>;
  por_departamento: Array<{ nombre: string; total: number; pct: string }>;
  por_motivo: Array<{ categoria: string; label: string; total: number }>;
  por_sede: Array<{
    sede_id: string;
    codigo: string;
    nombre: string;
    total: number;
    en_sitio: number;
    vehiculares: number;
    carnets_total: number;
    incidencias_carnets: number;
  }>;
  visitas_export: Array<{
    codigo_visita: string;
    visitante_nombre: string;
    visitante_dni: string;
    sede_nombre: string;
    departamento_nombre: string;
    tipo_ingreso: string;
    motivo_categoria: string;
    estado: string;
    hora_entrada: string;
    hora_salida: string;
  }>;
}

export const getReportesMetricas = async (
  sedeId: string,
  params?: { alcance?: 'GLOBAL' | 'SEDE'; periodo?: 'HOY' | 'SEMANA' | 'MES'; filter_sede_id?: string }
): Promise<ReportesMetricasData> => {
  const resp = (
    await apiClient.get<{ data: ReportesMetricasData }>(`/sedes/${sedeId}/reportes/metricas/`, {
      params,
    })
  ).data;
  return resp.data;
};
