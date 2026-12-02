/**
 * Hook para monitorear el estado de la red y sincronización offline
 * Parte de la arquitectura PWA Offline-First del SCGV
 */

import { useState, useEffect, useCallback } from 'react';
import { getDBStats } from '../lib/db';

export type NetworkStatus = 'online' | 'offline' | 'checking';

export interface NetworkStatusState {
  isOnline: boolean;
  status: NetworkStatus;
  pendingSyncCount: number;
  lastSyncTimestamp: number | null;
  lastError: string | null;
}

export interface UseNetworkStatusReturn extends NetworkStatusState {
  checkNow: () => Promise<void>;
  isPending: boolean;
  isSyncing: boolean;
}

export function useNetworkStatus(pollInterval: number = 30000): UseNetworkStatusReturn {
  const [state, setState] = useState<NetworkStatusState>({
    isOnline: typeof navigator !== 'undefined' ? navigator.onLine : true,
    status: 'checking',
    pendingSyncCount: 0,
    lastSyncTimestamp: null,
    lastError: null,
  });

  const checkConnectivity = useCallback(async (): Promise<boolean> => {
    try {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 5000);
      const response = await fetch('/api/health/', {
        method: 'GET',
        cache: 'no-cache',
        signal: controller.signal,
      });
      clearTimeout(timeoutId);
      return response.ok;
    } catch {
      return false;
    }
  }, []);

  const updateOnlineStatus = useCallback(async () => {
    const isOnline = await checkConnectivity();
    const nextStatus: NetworkStatus = isOnline ? 'online' : 'offline';
    setState((prev) => {
      if (prev.isOnline !== isOnline || prev.status !== nextStatus) {
        return {
          ...prev,
          isOnline,
          status: nextStatus,
          lastError: isOnline ? null : 'Sin conexión con el servidor',
        };
      }
      return prev;
    });
  }, [checkConnectivity]);

  const updatePendingCount = useCallback(async () => {
    try {
      const stats = await getDBStats();
      setState((prev) => ({
        ...prev,
        pendingSyncCount: stats.visitas + stats.novedades,
      }));
    } catch (error) {
      console.warn('[NetworkStatus] Error getting pending count:', error);
    }
  }, []);

  const performSync = useCallback(async () => {
    if (state.isOnline) {
      // Sync logic would go here
    }
  }, [state.isOnline]);

  useEffect(() => {
    let isMounted = true;

    const handleOnline = () => {
      setState((prev) => ({
        ...prev,
        isOnline: true,
        status: 'online',
        lastError: null,
      }));
      window.dispatchEvent(new CustomEvent('network-status-change', { detail: { isOnline: true } }));
    };

    const handleOffline = () => {
      setState((prev) => ({
        ...prev,
        isOnline: false,
        status: 'offline',
        lastError: 'Sin conexión a internet',
      }));
    };

    window.addEventListener('online', handleOnline);
    window.addEventListener('offline', handleOffline);

    const intervalId = setInterval(() => {
      if (isMounted) {
        updateOnlineStatus();
        updatePendingCount();
      }
    }, pollInterval);

    const handleOnlineSync = () => {
      if (state.isOnline) {
        // Sync logic would go here
      }
    };

    window.addEventListener('online', handleOnlineSync);

    updateOnlineStatus();
    updatePendingCount();

    return () => {
      isMounted = false;
      clearInterval(intervalId);
      window.removeEventListener('online', handleOnline);
      window.removeEventListener('offline', handleOffline);
      window.removeEventListener('online', handleOnlineSync);
    };
  }, [pollInterval, updateOnlineStatus, updatePendingCount]);

  const checkNow = useCallback(async () => {
    setState((prev) => ({ ...prev, status: 'checking' }));
    await updateOnlineStatus();
    await updatePendingCount();
  }, [updateOnlineStatus, updatePendingCount]);

  return {
    isOnline: state.isOnline,
    status: state.status,
    pendingSyncCount: state.pendingSyncCount,
    lastSyncTimestamp: state.lastSyncTimestamp,
    lastError: state.lastError,
    checkNow,
    isPending: state.pendingSyncCount > 0,
    isSyncing: false,
  };
}

export function useIsOnline(): boolean {
  const { isOnline } = useNetworkStatus();
  return isOnline;
}

export function usePendingSync(): { count: number; isPending: boolean } {
  const { pendingSyncCount } = useNetworkStatus();
  return {
    count: pendingSyncCount,
    isPending: pendingSyncCount > 0,
  };
}