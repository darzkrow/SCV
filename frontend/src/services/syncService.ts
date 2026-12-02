/**
 * Sync Service - Outbox Pattern Implementation
 * Handles background synchronization of offline data
 */

import axios from 'axios';
import { apiClient } from '../api/client';
import { getOutboxPendientes, removeFromOutbox, incrementarIntentosOutbox } from '../lib/db';
import type { SCGVDatabase } from '../lib/db';

interface SyncResult {
  success: number;
  failed: number;
  errors: string[];
}

/**
 * Cliente API configurado para sincronización
 */
const syncApi = axios.create({
  baseURL: '/api',
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Agregar interceptor para token JWT
syncApi.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

/**
 * Sincroniza todos los elementos pendientes en el outbox
 */
export async function sincronizarOutbox(): Promise<SyncResult> {
  const outbox = await getOutboxPendientes();

  if (outbox.length === 0) {
    return { success: 0, failed: 0, errors: [] };
  }

  console.log(`[SyncService] Iniciando sincronización de ${outbox.length} elementos`);

  const result: SyncResult = {
    success: 0,
    failed: 0,
    errors: [],
  };

  // Procesar en orden FIFO (primero los más antiguos)
  const sortedOutbox = [...outbox].sort((a, b) => a.timestamp - b.timestamp);

  for (const item of sortedOutbox) {
    try {
      await procesarItemOutbox(item);
      await removeFromOutbox(item.id);
      result.success++;
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : 'Error desconocido';
      console.error(`[SyncService] Error sincronizando item ${item.id}:`, errorMsg);

      await incrementarIntentosOutbox(item.id, errorMsg);
      result.failed++;
      result.errors.push(`${item.id}: ${errorMsg}`);
    }
  }

  console.log(`[SyncService] Sincronización completada: ${result.success} éxitos, ${result.failed} fallos`);
  return result;
}

/**
 * Procesa un item individual del outbox
 */
async function procesarItemOutbox(item: SCGVDatabase['outbox']['value']): Promise<void> {
  const { endpoint, method, payload } = item;

  // Reparar endpoints antiguos con doble slash (visitas//check-in/) usando payload.id
  let cleanEndpoint = endpoint;
  if (cleanEndpoint.includes('//check-in/') && payload && typeof (payload as Record<string, unknown>).id === 'string') {
    cleanEndpoint = cleanEndpoint.replace('//check-in/', `/${(payload as Record<string, unknown>).id}/check-in/`);
  }

  // apiClient ya tiene baseURL='/api'; evitar prefijo duplicado /api/api/
  const relativeUrl = cleanEndpoint.startsWith('/api/') ? cleanEndpoint.slice(4) : cleanEndpoint;

  // Configurar petición según método usando apiClient (inyecta JWT y X-Sede-Id)
  const response = await apiClient.request({
    method: method.toUpperCase(),
    url: relativeUrl,
    data: method !== 'GET' && method !== 'DELETE' ? payload : undefined,
    params: method === 'GET' ? payload : undefined,
  });

  // Verificar respuesta exitosa
  if (response.status >= 200 && response.status < 300) {
    return;
  }

  throw new Error(`HTTP ${response.status}: ${response.statusText}`);
}

/**
 * Sincroniza un tipo específico de entidad (visitas, novedades, etc.)
 */
export async function sincronizarEntidad(
  tipo: 'visitas' | 'novedades',
  endpoint: string,
  transformer: (item: unknown) => Record<string, unknown>
): Promise<SyncResult> {
  // Esta función es un placeholder para sincronización específica por tipo
  // En una implementación completa, consultaría la tabla correspondiente
  // y usaría el transformer para preparar el payload
  console.warn('[SyncService] sincronizarEntidad no completamente implementada');
  return { success: 0, failed: 0, errors: ['No implementado'] };
}

/**
 * Fuerza la sincronización inmediata (para uso manual)
 */
export async function forzarSincronizacion(): Promise<SyncResult> {
  console.log('[SyncService] Sincronización forzada iniciada');
  return sincronizarOutbox();
}

/**
 * Obtiene estadísticas del outbox
 */
export async function getOutboxStats(): Promise<{
  total: number;
  pendientes: number;
  enProceso: number;
  errores: number;
}> {
  const outbox = await getOutboxPendientes();

  const stats = {
    total: 0,
    pendientes: 0,
    enProceso: 0,
    errores: 0,
  };

  for (const item of outbox) {
    stats.total++;
    if (item.intentos === 0) {
      stats.pendientes++;
    } else if (item.intentos < item.max_intentos) {
      stats.enProceso++;
    } else {
      stats.errores++;
    }
  }

  return stats;
}

/**
 * Limpia items del outbox que han superado el máximo de intentos
 */
export async function limpiarOutboxCaducados(): Promise<number> {
  const outbox = await getOutboxPendientes();
  let eliminados = 0;

  for (const item of outbox) {
    if (item.intentos >= item.max_intentos) {
      await removeFromOutbox(item.id);
      eliminados++;
    }
  }

  return eliminados;
}

/**
 * Reintenta items fallidos manualmente
 */
export async function reintentarFallidos(): Promise<SyncResult> {
  const outbox = await getOutboxPendientes();
  const fallidos = outbox.filter((item) => item.intentos >= item.max_intentos);

  if (fallidos.length === 0) {
    return { success: 0, failed: 0, errors: [] };
  }

  // Resetear intentos
  for (const item of fallidos) {
    const db = await (await import('../lib/db')).getDB();
    await db.put('outbox', { ...item, intentos: 0, last_error: undefined });
  }

  return sincronizarOutbox();
}

/**
 * Configura sincronización periódica automática
 */
export function iniciarSincronizacionPeriodica(intervaloMs: number = 60000): () => void {
  console.log(`[SyncService] Sincronización periódica iniciada cada ${intervaloMs}ms`);

  const intervalId = setInterval(async () => {
    if (navigator.onLine) {
      try {
        await sincronizarOutbox();
      } catch (error) {
        console.error('[SyncService] Error en sincronización periódica:', error);
      }
    }
  }, intervaloMs);

  // Retornar función de limpieza
  return () => {
    clearInterval(intervalId);
    console.log('[SyncService] Sincronización periódica detenida');
  };
}