// ==============================================================================
// API: Notificaciones (SMS / WhatsApp)
// ==============================================================================
import { apiClient } from './client';

export interface NotificationConfig {
  sms_enabled: boolean;
  alerts_enabled: boolean;
  sms_provider: string;
}

export interface NotificationResult {
  channel: 'sms' | 'whatsapp_delegated' | 'none';
  success: boolean;
  message_id: string | null;
  error: string | null;
}

/** Enviar una notificación SMS/WhatsApp */
export const sendNotification = async (
  sedeId: string,
  data: { to: string; body: string; prefer_whatsapp?: boolean }
): Promise<NotificationResult> =>
  (await apiClient.post(`/sedes/${sedeId}/notificaciones/enviar/`, data)).data;

/** Obtener la configuración actual de notificaciones */
export const getNotificationConfig = async (
  sedeId: string
): Promise<NotificationConfig> =>
  (await apiClient.get(`/sedes/${sedeId}/notificaciones/config/`)).data;
