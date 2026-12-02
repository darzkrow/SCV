/**
 * Offline-Aware API Client
 * Wrapper around apiClient that provides offline-first capabilities:
 * - Queues mutations in IndexedDB when offline
 * - Serves cached reads when offline
 * - Auto-syncs when connection restored
 */

import { apiClient } from './client';
import { useNetworkStatus, usePendingSync } from '../hooks/useNetworkStatus';
import {
  addToOutbox,
  getOutboxPendientes,
  getConfigCache,
  saveConfigCache,
} from '../lib/db';
import type { SCGVDatabase } from '../lib/db';
import { useAuthStore } from '../stores/authStore';

interface OfflineQueueItem {
  id: string;
  endpoint: string;
  method: string;
  payload?: unknown;
  timestamp: number;
  intentos: number;
  max_intentos: number;
  sede_id?: string;
}

/**
 * Determina si un endpoint es una mutación (POST, PUT, PATCH, DELETE)
 */
function esMutacion(method: string): boolean {
  return ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method.toUpperCase());
}

/**
 * Determina si un endpoint debe ser cacheado para lectura offline
 */
function esCacheable(endpoint: string): boolean {
  const cacheableEndpoints = [
    '/branding/',
    '/sedes/',
    '/departamentos/',
    '/carnets/',
    '/puestos/',
    '/config/',
    '/organizacion/',
  ];
  return cacheableEndpoints.some(e => endpoint.includes(e));
}

/**
 * Genera clave de cache para un endpoint
 */
function getCacheKey(endpoint: string, params?: unknown): string {
  return `cache:${endpoint}:${JSON.stringify(params || {})}`;
}

/**
 * Cliente API con soporte offline
 */
export const offlineApiClient = {
  /**
   * GET con soporte offline - intenta servidor, fallback a cache
   */
  async get<T>(endpoint: string, params?: unknown): Promise<T> {
    const isOnline = navigator.onLine;
    const cacheKey = getCacheKey(endpoint, params);

    if (isOnline) {
      try {
        const response = await apiClient.get<T>(endpoint, { params });
        
        // Cachear respuestas GET exitosas
        if (esCacheable(endpoint)) {
          await saveConfigCache(cacheKey, response.data, 10 * 60 * 1000); // 10 min TTL
        }
        
        return response.data;
      } catch (error) {
        // Si falla por red, intentar cache
        if (!navigator.onLine) {
          const cached = await getConfigCache(cacheKey);
          if (cached) {
            console.log('[OfflineAPI] Sirviendo desde cache:', endpoint);
            return cached as T;
          }
        }
        throw error;
      }
    } else {
      // Offline: servir desde cache directamente
      const cached = await getConfigCache(cacheKey);
      if (cached) {
        console.log('[OfflineAPI] Offline - sirviendo desde cache:', endpoint);
        return cached as T;
      }
      throw new Error('Sin conexión y sin datos en cache');
    }
  },

  /**
   * POST/PUT/PATCH/DELETE con soporte offline - encola en outbox si offline
   */
  async mutate<T>(
    endpoint: string,
    method: 'POST' | 'PUT' | 'PATCH' | 'DELETE',
    payload?: unknown
  ): Promise<T> {
    const isOnline = navigator.onLine;

    if (isOnline) {
      try {
        let response;
        switch (method.toUpperCase()) {
          case 'POST':
            response = await apiClient.post<T>(endpoint, payload);
            break;
          case 'PUT':
            response = await apiClient.put<T>(endpoint, payload);
            break;
          case 'PATCH':
            response = await apiClient.patch<T>(endpoint, payload);
            break;
          case 'DELETE':
            response = await apiClient.delete<T>(endpoint);
            break;
          default:
            throw new Error(`Método no soportado: ${method}`);
        }
        return response.data;
      } catch (error) {
        // Si falla por red, encolar para sync posterior
        if (!navigator.onLine) {
          await encolarMutacion(endpoint, method, payload);
          throw new Error('Sin conexión - operación encolada para sincronización');
        }
        throw error;
      }
    } else {
      // Offline: encolar en outbox
      await encolarMutacion(endpoint, method, payload);
      throw new Error('Sin conexión - operación encolada para sincronización cuando haya conexión');
    }
  },

  /**
   * Métodos de conveniencia
   */
  post<T>(endpoint: string, payload?: unknown): Promise<T> {
    return this.mutate<T>(endpoint, 'POST', payload);
  },
  put<T>(endpoint: string, payload?: unknown): Promise<T> {
    return this.mutate<T>(endpoint, 'PUT', payload);
  },
  patch<T>(endpoint: string, payload?: unknown): Promise<T> {
    return this.mutate<T>(endpoint, 'PATCH', payload);
  },
  delete<T>(endpoint: string): Promise<T> {
    return this.mutate<T>(endpoint, 'DELETE');
  },
};

/**
 * Encola una mutación en el outbox para sincronización posterior
 */
async function encolarMutacion(
  endpoint: string,
  method: string,
  payload?: unknown
): Promise<void> {
  const { sedeActiva } = useAuthStore.getState();
  
  const item: SCGVDatabase['outbox']['value'] = {
    id: crypto.randomUUID(),
    endpoint,
    method: method.toUpperCase(),
    payload,
    timestamp: Date.now(),
    intentos: 0,
    max_intentos: 3,
    created_at: Date.now(),
  };

  await addToOutbox(item);
  console.log('[OfflineAPI] Mutación encolada:', method, endpoint);
}

/**
 * Hook para usar el cliente offline en componentes
 */
export function useOfflineApi() {
  const { isOnline, status, pendingSyncCount, checkNow } = useNetworkStatus();
  const { count: pendingCount, isPending } = usePendingSync();

  return {
    // Cliente API con soporte offline
    api: offlineApiClient,
    
    // Estado de red
    isOnline,
    status,
    pendingSyncCount,
    
    // Acciones
    checkNow,
    
    // Métricas
    pendingCount,
    isPending,
  };
}

/**
 * Inicializa la sincronización periódica automática
 */
export function initOfflineSync(intervalMs: number = 60000): () => void {
  console.log('[OfflineAPI] Iniciando sincronización periódica cada', intervalMs, 'ms');
  
  const intervalId = setInterval(async () => {
    if (navigator.onLine) {
      try {
        const outbox = await getOutboxPendientes();
        if (outbox.length > 0) {
          console.log('[OfflineAPI] Sincronizando', outbox.length, 'elementos pendientes');
          // La sincronización real se hace en syncService.sincronizarOutbox()
          const { sincronizarOutbox } = await import('../services/syncService');
          await sincronizarOutbox();
        }
      } catch (error) {
        console.error('[OfflineAPI] Error en sincronización periódica:', error);
      }
    }
  }, intervalMs);

  // También sincronizar al recuperar conexión
  window.addEventListener('online', async () => {
    console.log('[OfflineAPI] Conexión restaurada - sincronizando...');
    try {
      const { sincronizarOutbox } = await import('../services/syncService');
      await sincronizarOutbox();
    } catch (error) {
      console.error('[OfflineAPI] Error sincronizando al recuperar conexión:', error);
    }
  });

  return () => clearInterval(intervalId);
}

export default offlineApiClient;