import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Bell, CheckCircle2, Clock, Footprints, BellRing } from 'lucide-react';
import { useAuthStore } from '../../stores/authStore';
import {
  enviarAcuseNotificacion,
  listLlegadasNotificaciones,
  type NotificacionLlegadaItem,
} from '../../api/notifications';
import { subscribeWebPush } from '../../services/pushService';

export const NotificationsBell: React.FC = () => {
  const { sedeActiva } = useAuthStore();
  const sedeId = sedeActiva?.id || '';

  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<NotificacionLlegadaItem[]>([]);
  const [pendingCount, setPendingCount] = useState(0);
  const [pushStatus, setPushStatus] = useState<string | null>(null);
  const [notaDraft, setNotaDraft] = useState<Record<string, string>>({});
  const [sendingId, setSendingId] = useState<string | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  const loadNotifs = useCallback(async () => {
    if (!sedeId) return;
    try {
      const data = await listLlegadasNotificaciones(sedeId);
      setItems(data.items || []);
      setPendingCount(data.pending_count || 0);
    } catch {
      // Silencioso en polling
    }
  }, [sedeId]);

  useEffect(() => {
    loadNotifs();
    const timer = setInterval(loadNotifs, 20000);
    return () => clearInterval(timer);
  }, [loadNotifs]);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleEnablePush = async () => {
    if (!sedeId) return;
    const res = await subscribeWebPush(sedeId);
    setPushStatus(res.subscribed ? 'Notificaciones Push activadas' : res.reason || 'No disponible');
  };

  const handleAcuse = async (
    notifId: string,
    estado: 'EN_CAMINO' | 'ESPERA' | 'ATENDIDO'
  ) => {
    if (!sedeId) return;
    setSendingId(notifId);
    try {
      await enviarAcuseNotificacion(sedeId, notifId, {
        estado_acuse: estado,
        nota_acuse: notaDraft[notifId] || '',
      });
      await loadNotifs();
    } finally {
      setSendingId(null);
    }
  };

  const getAcuseBadge = (estado: NotificacionLlegadaItem['estado_acuse']) => {
    switch (estado) {
      case 'EN_CAMINO':
        return { label: 'En camino', color: '#0284c7', bg: 'rgba(2, 132, 199, 0.12)' };
      case 'ATENDIDO':
        return { label: 'Atendido', color: '#059669', bg: 'rgba(5, 150, 105, 0.12)' };
      case 'ESPERA':
        return { label: 'Espera breve', color: '#d97706', bg: 'rgba(217, 119, 6, 0.12)' };
      default:
        return { label: 'Pendiente', color: '#dc2626', bg: 'rgba(220, 38, 38, 0.12)' };
    }
  };

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => {
          setOpen((v) => !v);
          if (!open) loadNotifs();
        }}
        className="relative rounded-lg p-1.5 sm:px-2.5 sm:py-1.5 transition-colors flex items-center gap-1.5 text-xs font-semibold border"
        style={{
          color: 'var(--color-text-primary)',
          backgroundColor: 'var(--color-surface)',
          borderColor: 'var(--color-border)',
          borderRadius: 'var(--radius-lg)',
        }}
        title="Notificaciones de Llegada y Acuse"
        aria-label="Notificaciones"
      >
        <Bell className="w-4 h-4" style={{ color: pendingCount > 0 ? '#dc2626' : 'var(--color-primary)' }} />
        {pendingCount > 0 && (
          <span className="inline-flex items-center justify-center min-w-[18px] h-[18px] px-1 rounded-full text-[10px] font-bold bg-red-600 text-white">
            {pendingCount > 9 ? '9+' : pendingCount}
          </span>
        )}
      </button>

      {open && (
        <div
          className="absolute right-0 mt-2 w-80 sm:w-96 rounded-2xl border shadow-2xl z-50 overflow-hidden"
          style={{
            backgroundColor: 'var(--color-surface-card)',
            borderColor: 'var(--color-border)',
          }}
        >
          <div
            className="px-4 py-3 border-b flex items-center justify-between gap-2"
            style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}
          >
            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider" style={{ color: 'var(--color-text-primary)' }}>
                Llegadas en Recepción ({pendingCount} pendientes)
              </h4>
              <p className="text-[11px]" style={{ color: 'var(--color-text-tertiary)' }}>
                Confirme recepción o envíe acuse a garita/recepción
              </p>
            </div>
            <button
              type="button"
              onClick={handleEnablePush}
              className="inline-flex items-center gap-1 px-2 py-1 rounded-lg border text-[11px] font-semibold"
              style={{
                backgroundColor: 'var(--color-background)',
                borderColor: 'var(--color-border)',
                color: 'var(--color-primary)',
              }}
              title="Activar notificaciones Push del navegador"
            >
              <BellRing className="w-3 h-3" /> Push
            </button>
          </div>

          {pushStatus && (
            <div className="px-4 py-1.5 text-[11px] font-medium bg-sky-50 text-sky-800 border-b border-sky-200">
              {pushStatus}
            </div>
          )}

          <div className="max-h-96 overflow-y-auto divide-y" style={{ borderColor: 'var(--color-border)' }}>
            {items.length === 0 ? (
              <div className="py-10 px-4 text-center text-xs" style={{ color: 'var(--color-text-tertiary)' }}>
                Sin llegadas registradas recientemente en esta sede.
              </div>
            ) : (
              items.map((item) => {
                const badge = getAcuseBadge(item.estado_acuse);
                const busy = sendingId === item.id;
                return (
                  <div key={item.id} className="p-3.5 space-y-2">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="text-xs font-bold truncate" style={{ color: 'var(--color-text-primary)' }}>
                          {item.titulo}
                        </div>
                        <div className="text-[11px] mt-0.5" style={{ color: 'var(--color-text-secondary)' }}>
                          {item.mensaje}
                        </div>
                      </div>
                      <span
                        className="shrink-0 px-2 py-0.5 rounded-full text-[10px] font-bold"
                        style={{ backgroundColor: badge.bg, color: badge.color }}
                      >
                        {badge.label}
                      </span>
                    </div>

                    {item.acuse_por_nombre && (
                      <div className="text-[11px]" style={{ color: 'var(--color-text-tertiary)' }}>
                        Acuse: <strong>{item.acuse_por_nombre}</strong>
                        {item.nota_acuse ? ` · "${item.nota_acuse}"` : ''}
                      </div>
                    )}

                    {item.estado_acuse !== 'ATENDIDO' && (
                      <div className="space-y-1.5 pt-1">
                        <input
                          type="text"
                          value={notaDraft[item.id] || ''}
                          onChange={(e) => setNotaDraft((prev) => ({ ...prev, [item.id]: e.target.value }))}
                          placeholder="Nota breve para recepción (ej. Que suba al piso 3)..."
                          className="w-full px-2.5 py-1 rounded-lg border text-[11px]"
                          style={{
                            backgroundColor: 'var(--color-surface)',
                            borderColor: 'var(--color-border)',
                            color: 'var(--color-text-primary)',
                          }}
                        />
                        <div className="flex flex-wrap gap-1.5">
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => handleAcuse(item.id, 'EN_CAMINO')}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] font-semibold bg-sky-600 text-white hover:bg-sky-700 disabled:opacity-50"
                          >
                            <Footprints className="w-3 h-3" /> Voy en camino
                          </button>
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => handleAcuse(item.id, 'ESPERA')}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] font-semibold bg-amber-500 text-white hover:bg-amber-600 disabled:opacity-50"
                          >
                            <Clock className="w-3 h-3" /> Espera 10m
                          </button>
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => handleAcuse(item.id, 'ATENDIDO')}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] font-semibold bg-emerald-600 text-white hover:bg-emerald-700 disabled:opacity-50"
                          >
                            <CheckCircle2 className="w-3 h-3" /> Atendido
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })
            )}
          </div>
        </div>
      )}
    </div>
  );
};
