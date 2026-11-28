/**
 * OfflineIndicator - Componente para mostrar estado de red en la UI
 * Parte de la arquitectura PWA Offline-First del SCGV
 */

import React from 'react';
import { AlertCircle, Loader2 } from 'lucide-react';
import { useNetworkStatus, usePendingSync } from '../../hooks/useNetworkStatus';

interface OfflineIndicatorProps {
  showPendingCount?: boolean;
  compact?: boolean;
}

export const OfflineIndicator: React.FC<OfflineIndicatorProps> = ({
  showPendingCount = true,
  compact = false,
}) => {
  const { isOnline, status, pendingSyncCount, lastError } = useNetworkStatus();
  const { count, isPending } = usePendingSync();

  if (compact) {
    return (
      <div className="flex items-center gap-1">
        <span
          className={`w-2 h-2 rounded-full transition-colors ${
            status === 'online' ? 'bg-success' : status === 'offline' ? 'bg-danger' : 'bg-warning'
          }`}
          title={isOnline ? 'Conectado' : 'Sin conexión'}
        />
        {showPendingCount && isPending && (
          <span className="text-xs font-medium text-warning bg-warning/10 px-1.5 py-0.5 rounded-full">
            {count}
          </span>
        )}
      </div>
    );
  }

  if (status === 'checking') {
    return (
      <div className="flex items-center gap-2 px-3 py-1.5 bg-warning/10 text-warning rounded-lg">
        <Loader2 className="w-4 h-4 animate-spin" />
        <span className="text-sm font-medium">Verificando conexión...</span>
      </div>
    );
  }

  if (!isOnline) {
    return (
      <div className="flex items-center gap-2 px-3 py-2 bg-danger/10 text-danger rounded-lg border border-danger/20">
        <AlertCircle className="w-5 h-5 flex-shrink-0" />
        <div className="flex flex-col">
          <span className="text-sm font-medium text-danger">Sin Conexión</span>
          <span className="text-xs text-danger/80">Operando en modo local</span>
          {showPendingCount && isPending && (
            <span className="text-xs text-warning bg-warning/10 px-1.5 py-0.5 rounded-full">
              {count} pendiente{count > 1 ? 's' : ''} de sincronizar
            </span>
          )}
        </div>
      </div>
    );
  }

  if (lastError) {
    return (
      <div className="flex items-center gap-2 px-3 py-2 bg-warning/10 text-warning rounded-lg border border-warning/20">
        <AlertCircle className="w-5 h-5 flex-shrink-0" />
        <span className="text-sm text-warning">{lastError}</span>
      </div>
    );
  }

  return (
    <div className="flex items-center gap-2 px-3 py-1.5 bg-success/10 text-success rounded-lg">
      <span className="relative">
        <span className="w-2 h-2 bg-success rounded-full" />
        <span className="absolute -top-0.5 -right-0.5 w-1.5 h-1.5 bg-success rounded-full" />
      </span>
      <span className="text-sm font-medium text-success">Conectado</span>
      {showPendingCount && isPending && (
        <span className="text-xs text-warning bg-warning/10 px-1.5 py-0.5 rounded-full">
          {count} pendiente{count > 1 ? 's' : ''}
        </span>
      )}
    </div>
  );
};

export default OfflineIndicator;