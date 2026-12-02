/**
 * OfflineIndicator - Componente para mostrar estado de red en la UI
 * Parte de la arquitectura PWA Offline-First del SCGV
 */

import React from 'react';
import { AlertCircle, Loader2, Wifi, WifiOff } from 'lucide-react';
import { useNetworkStatus } from '../../hooks/useNetworkStatus';

interface OfflineIndicatorProps {
  showPendingCount?: boolean;
  compact?: boolean;
}

export const OfflineIndicator: React.FC<OfflineIndicatorProps> = ({
  showPendingCount = true,
  compact = false,
}) => {
  const { isOnline, status, pendingSyncCount, isPending, lastError, checkNow } = useNetworkStatus();
  const count = pendingSyncCount;

  if (compact) {
    return (
      <div className="flex items-center gap-1">
        <span
          className={`w-2 h-2 rounded-full transition-colors ${
            status === 'online' ? 'bg-emerald-500' : status === 'offline' ? 'bg-red-500' : 'bg-amber-500'
          }`}
          title={isOnline ? 'Conectado' : 'Sin conexión'}
        />
        {showPendingCount && isPending && (
          <span className="text-xs font-medium text-amber-700 bg-amber-100 px-1.5 py-0.5 rounded-full">
            {count}
          </span>
        )}
      </div>
    );
  }

  if (status === 'checking') {
    return (
      <div className="flex items-center gap-2 px-3 py-1.5 bg-amber-50 text-amber-700 border border-amber-200 rounded-lg">
        <Loader2 className="w-4 h-4 animate-spin" />
        <span className="text-xs font-medium">Verificando conexión...</span>
      </div>
    );
  }

  if (!isOnline) {
    return (
      <button
        type="button"
        onClick={() => checkNow()}
        title="Clic para reintentar conexión"
        className="flex items-center gap-2 px-3 py-1.5 bg-red-50 text-red-700 rounded-lg border border-red-200 hover:bg-red-100 transition-colors"
      >
        <WifiOff className="w-4 h-4 flex-shrink-0" />
        <span className="text-xs font-semibold">Sin Conexión · Modo Local</span>
        {showPendingCount && isPending && (
          <span className="text-[11px] font-bold text-amber-800 bg-amber-100 px-1.5 py-0.5 rounded-full">
            {count} pendiente{count > 1 ? 's' : ''}
          </span>
        )}
      </button>
    );
  }

  if (lastError) {
    return (
      <button
        type="button"
        onClick={() => checkNow()}
        className="flex items-center gap-2 px-3 py-1.5 bg-amber-50 text-amber-700 rounded-lg border border-amber-200"
      >
        <AlertCircle className="w-4 h-4 flex-shrink-0" />
        <span className="text-xs font-medium">{lastError}</span>
      </button>
    );
  }

  return (
    <button
      type="button"
      onClick={() => checkNow()}
      title="Servidor en línea (clic para verificar)"
      className="flex items-center gap-2 px-3 py-1.5 bg-emerald-50 text-emerald-700 border border-emerald-200 rounded-lg hover:bg-emerald-100 transition-colors"
    >
      <Wifi className="w-4 h-4 flex-shrink-0 text-emerald-600" />
      <span className="text-xs font-semibold">En Línea</span>
      {showPendingCount && isPending && (
        <span className="text-[11px] font-bold text-amber-800 bg-amber-100 px-1.5 py-0.5 rounded-full">
          {count} pendiente{count > 1 ? 's' : ''}
        </span>
      )}
    </button>
  );
};

export default OfflineIndicator;