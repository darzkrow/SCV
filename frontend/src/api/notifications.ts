import { apiClient } from './client';

export type EstadoAcuse = 'PENDIENTE' | 'EN_CAMINO' | 'ESPERA' | 'ATENDIDO';

export interface NotificacionLlegadaItem {
  id: string;
  visita_id: string;
  codigo_visita: string;
  visitante_nombre: string;
  anfitrion_nombre: string;
  destino_nombre: string;
  titulo: string;
  mensaje: string;
  estado_acuse: EstadoAcuse;
  nota_acuse: string;
  acuse_por_nombre: string;
  acuse_en: string | null;
  leida: boolean;
  creado_en: string;
}

export const listLlegadasNotificaciones = async (
  sedeId: string
): Promise<{ items: NotificacionLlegadaItem[]; pending_count: number }> => {
  const resp = (
    await apiClient.get<{ data: { items: NotificacionLlegadaItem[]; pending_count: number } }>(
      `/sedes/${sedeId}/notificaciones/llegadas/`
    )
  ).data;
  return resp.data ?? { items: [], pending_count: 0 };
};

export const enviarAcuseNotificacion = async (
  sedeId: string,
  notifId: string,
  data: { estado_acuse: 'EN_CAMINO' | 'ESPERA' | 'ATENDIDO'; nota_acuse?: string }
): Promise<{
  id: string;
  estado_acuse: EstadoAcuse;
  nota_acuse: string;
  acuse_por_nombre: string;
  acuse_en: string;
}> => {
  const resp = (
    await apiClient.post(`/sedes/${sedeId}/notificaciones/llegadas/${notifId}/acuse/`, data)
  ).data;
  return resp.data;
};
