import { apiClient } from '../api/client';

function urlBase64ToUint8Array(base64String: string): Uint8Array {
  const padding = '='.repeat((4 - (base64String.length % 4)) % 4);
  const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/');
  const rawData = window.atob(base64);
  const outputArray = new Uint8Array(rawData.length);
  for (let i = 0; i < rawData.length; ++i) {
    outputArray[i] = rawData.charCodeAt(i);
  }
  return outputArray;
}

export async function subscribeWebPush(
  sedeId: string,
  options?: { sede_unidad_id?: string; es_garita?: boolean }
): Promise<{ subscribed: boolean; reason?: string }> {
  if (!('serviceWorker' in navigator) || !('PushManager' in window)) {
    return { subscribed: false, reason: 'Web Push no soportado en este navegador' };
  }
  const permission = await Notification.requestPermission();
  if (permission !== 'granted') {
    return { subscribed: false, reason: 'Permiso de notificaciones denegado' };
  }

  const keyResp = await apiClient.get<{ data: { public_key: string } }>(
    `/sedes/${sedeId}/notificaciones/push/vapid-key/`
  );
  const publicKey = keyResp.data.data.public_key;
  const reg = await navigator.serviceWorker.ready;
  const sub = await reg.pushManager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: urlBase64ToUint8Array(publicKey).buffer as ArrayBuffer,
  });

  const subJson = sub.toJSON();
  await apiClient.post(`/sedes/${sedeId}/notificaciones/push/subscribe/`, {
    endpoint: subJson.endpoint,
    keys: subJson.keys,
    sede_unidad_id: options?.sede_unidad_id || null,
    es_garita: Boolean(options?.es_garita),
  });
  return { subscribed: true };
}
