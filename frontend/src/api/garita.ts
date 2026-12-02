import { apiClient } from './client';
import type { VehiculoCatalogoResponse } from './visitors';

export interface GaritaPreRegistro {
  id: string;
  codigo_visita: string;
  cedula: string;
  nombre_completo: string;
  sede_id: string;
  departamento_id: string;
  departamento_nombre: string;
  sede_unidad_id: string | null;
  anfitrion_nombre: string;
  motivo_categoria: string;
  placa_vehiculo: string;
  vehiculo_marca_modelo?: string;
  vehiculo_color?: string;
  tipo_ingreso: 'PEATONAL' | 'VEHICULAR' | 'ACOMPAÑADO';
}

export interface GaritaVisitaActiva {
  id: string;
  codigo_visita: string;
  visitante_id: string;
  cedula: string;
  nombre_completo: string;
  sede_id: string;
  departamento_nombre: string;
  sede_unidad_id: string | null;
  carnet_id: string | null;
  carnet_numero: string | null;
  placa_vehiculo: string;
  vehiculo_marca_modelo?: string;
  vehiculo_color?: string;
  rol_vehiculo: 'N/A' | 'CONDUCTOR' | 'ACOMPANANTE';
  grupo_vehiculo_id: string | null;
  equipos_declarados: string[];
  hora_entrada: string | null;
}

export interface GaritaCarnet {
  id: string;
  sede_id: string;
  numero: string;
  estado: 'DISPONIBLE' | 'ASIGNADO' | 'VIP_PERMANENTE' | 'EXTRAVIADO' | 'DAÑADO' | 'RETENIDO';
}

export interface GaritaSedeUnidad {
  id: string;
  sede_id: string;
  area_id: string;
  area_nombre: string;
  naturaleza: 'CENTRAL' | 'DESCONCENTRADA' | 'DESCENTRALIZADA' | 'ADJUNTA';
  nombre_local: string;
}

export interface SeedNacionalRecord {
  cedula: string;
  tipo_doc: string;
  nombres: string;
  apellidos: string;
  nombre_completo: string;
}

export interface GaritaBundle {
  sede: {
    id: string;
    codigo: string;
    nombre: string;
    estado: string;
    sede_ids_alcance: string[];
  };
  sync_ts: string;
  pre_registros_hoy: GaritaPreRegistro[];
  visitas_activas: GaritaVisitaActiva[];
  carnets: GaritaCarnet[];
  sede_unidades: GaritaSedeUnidad[];
  departamentos: Array<{ id: string; sede_id: string; nombre: string }>;
  seed_local: SeedNacionalRecord[];
  vehiculos_catalogo?: VehiculoCatalogoResponse;
  empresas?: Array<{ id: string; nombre: string; rif?: string }>;
}

export interface OutboxEventoPayload {
  evento_id: string;
  tipo_evento: 'CHECK_IN' | 'CHECK_OUT' | 'CIERRE_GRUPAL' | 'INCIDENCIA_CARNET';
  timestamp_local: string;
  payload: Record<string, any>;
}

export interface OutboxSyncResultado {
  evento_id: string;
  estado: 'SYNCED' | 'CONFLICT' | 'REJECTED';
  detalle: string;
}

export interface KpisResumen {
  visitas_activas: number;
  entradas_hoy: number;
  pre_registros_hoy: number;
  contingencias_hoy: number;
  tiempo_excedido: number;
  alerta_estadia_activa?: boolean;
  tiempo_max_visita_min?: number;
  por_motivo_hoy?: Record<string, number>;
}

export const getGaritaBundle = async (sedeId: string): Promise<GaritaBundle> => {
  const resp = await apiClient.get<{ data: GaritaBundle }>(`/sedes/${sedeId}/garita/bundle/`);
  return resp.data.data;
};

export const lookupSeedNacional = async (
  sedeId: string,
  cedula: string
): Promise<{ data: SeedNacionalRecord; source: string }> => {
  const resp = await apiClient.get<{ data: SeedNacionalRecord; source: string }>(
    `/sedes/${sedeId}/seed-nacional/${encodeURIComponent(cedula)}/`
  );
  return resp.data;
};

export const syncOutboxBatch = async (
  sedeId: string,
  eventos: OutboxEventoPayload[]
): Promise<OutboxSyncResultado[]> => {
  const resp = await apiClient.post<{ data: { resultados: OutboxSyncResultado[] } }>(
    `/sedes/${sedeId}/sync/outbox/`,
    { eventos }
  );
  return resp.data.data.resultados;
};

export const salidaGrupal = async (
  sedeId: string,
  body: {
    visita_ids?: string[];
    grupo_vehiculo_id?: string;
    carnet_extraviado?: boolean;
    motivo_incidencia?: string;
  }
): Promise<{ cerradas: number; carnet_extraviado: boolean }> => {
  const resp = await apiClient.post<{ data: { cerradas: number; carnet_extraviado: boolean } }>(
    `/sedes/${sedeId}/visitas/salida-grupal/`,
    body
  );
  return resp.data.data;
};

export const getKpisResumen = async (
  sedeId: string,
  params?: { estado?: string; filter_sede_id?: string; area_id?: string }
): Promise<{ data: KpisResumen; scope: Record<string, any> }> => {
  const resp = await apiClient.get(`/sedes/${sedeId}/kpis/resumen/`, { params });
  return resp.data;
};
