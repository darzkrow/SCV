// ==============================================================================
// API: Alertas WhatsApp
// ==============================================================================
import { apiClient } from './client';

export interface Alerta {
  id: string;
  visita: string;
  visita_codigo: string;
  visitante_nombre: string;
  visitante_telefono: string;
  telefono_destino: string;
  carnet_numero: string;
  sede_codigo: string;
  estado: string;
  intentos: number;
  max_intentos: number;
  programada_para: string;
  enviada_en: string | null;
  resuelta_en: string | null;
  ultimo_error: string | null;
  tiempo_restante_minutos: number;
  creado_en: string;
  actualizado_en: string;
}

export interface AlertaPaginada {
  data: Alerta[];
  pagination: {
    page: number;
    page_size: number;
    total: number;
    total_pages: number;
  };
}

/** Listar alertas de una sede */
export const listAlertas = async (
  sedeId: string,
  params?: { estado?: string; solo_activas?: string; page?: number }
): Promise<AlertaPaginada> =>
  (await apiClient.get(`/sedes/${sedeId}/alertas/`, { params })).data;

/** Obtener detalle de una alerta */
export const getAlerta = async (
  sedeId: string,
  alertaId: string
): Promise<{ data: Alerta }> =>
  (await apiClient.get(`/sedes/${sedeId}/alertas/${alertaId}/`)).data;

/** Resolver/cancelar una alerta manualmente */
export const resolverAlerta = async (
  sedeId: string,
  alertaId: string,
  data: { estado: 'RESUELTA_MANUAL' | 'CANCELADA'; observaciones?: string }
): Promise<{ data: Alerta }> =>
  (await apiClient.patch(`/sedes/${sedeId}/alertas/${alertaId}/`, data)).data;

/** Listar alertas activas (para dashboard) */
export const getAlertasActivas = async (
  sedeId: string
): Promise<{ data: Alerta[]; total: number }> =>
  (await apiClient.get(`/sedes/${sedeId}/alertas/activas/`)).data;
