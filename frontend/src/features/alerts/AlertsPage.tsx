import React, { useState, useEffect } from 'react';
import { useAuthStore } from '../../stores/authStore';
import { usePermissions } from '../../hooks/usePermissions';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { Modal } from '../../components/ui/Modal';
import { Input } from '../../components/ui/Input';
import {
  Bell,
  Clock,
  CheckCircle,
  XCircle,
  AlertTriangle,
  Phone,
  RefreshCcw,
  Filter,
} from 'lucide-react';
import { listAlertas, resolverAlerta } from '../../api/alerts';
import type { Alerta, AlertaPaginada } from '../../api/alerts';

export const AlertsPage: React.FC = () => {
  const { sedeActiva } = useAuthStore();
  const { tienePermiso } = usePermissions();
  const canResolveAlertas = tienePermiso('alertas.resolver');
  const sedeId = sedeActiva?.id || '';
  const [alertas, setAlertas] = useState<Alerta[]>([]);
  const [loading, setLoading] = useState(true);
  const [filtroEstado, setFiltroEstado] = useState<string>('');
  const [selectedAlerta, setSelectedAlerta] = useState<Alerta | null>(null);
  const [observaciones, setObservaciones] = useState('');
  const [isResolving, setIsResolving] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [pagination, setPagination] = useState({ page: 1, total: 0, total_pages: 1 });

  const fetchAlertas = async () => {
    if (!sedeId) return;
    setLoading(true);
    try {
      const params: Record<string, string | number> = { page: pagination.page };
      if (filtroEstado) params.estado = filtroEstado;
      const resp: AlertaPaginada = await listAlertas(sedeId, params);
      setAlertas(resp.data);
      setPagination((p) => ({ ...p, total: resp.pagination.total, total_pages: resp.pagination.total_pages }));
    } catch (err) {
      console.error('Error cargando alertas:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAlertas();
  }, [sedeId, filtroEstado, pagination.page]);

  const handleResolver = async (estado: 'RESUELTA_MANUAL' | 'CANCELADA') => {
    if (!selectedAlerta || !sedeId) return;
    setIsResolving(true);
    try {
      await resolverAlerta(sedeId, selectedAlerta.id, { estado, observaciones });
      setToast(`Alerta ${estado === 'RESUELTA_MANUAL' ? 'resuelta' : 'cancelada'} correctamente.`);
      setTimeout(() => setToast(null), 4000);
      setSelectedAlerta(null);
      setObservaciones('');
      fetchAlertas();
    } catch (err) {
      console.error('Error resolviendo alerta:', err);
    } finally {
      setIsResolving(false);
    }
  };

  const estadoVariant = (estado: string) => {
    switch (estado) {
      case 'PROGRAMADA': return 'warning';
      case 'ENVIADA': return 'info';
      case 'FALLIDA': return 'danger';
      case 'RESUELTA_MANUAL': case 'RESUELTA_AUTO': return 'success';
      case 'CANCELADA': return 'neutral';
      default: return 'neutral';
    }
  };

  return (
    <div className="space-y-6">
      {toast && (
        <div className="fixed top-20 right-6 z-50 flex items-center gap-2 px-4 py-3 bg-emerald-600 text-white rounded-xl shadow-lg text-sm font-medium">
          <CheckCircle className="w-5 h-5" /> {toast}
        </div>
      )}

      {/* Cabecera */}
      <div
        className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-6 rounded-2xl border shadow-sm"
        style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
      >
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-bold flex items-center gap-2" style={{ color: 'var(--color-text-primary)' }}>
              <Bell className="w-6 h-6" style={{ color: 'var(--color-primary)' }} /> Panel de Alertas WhatsApp
            </h2>
            <Badge variant="info">{sedeActiva?.codigo || 'N/A'}</Badge>
          </div>
          <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            Gestión de alertas de devolución de carnet enviadas al visitante vía WhatsApp. Resolución manual disponible.
          </p>
        </div>
        <Button variant="secondary" leftIcon={<RefreshCcw className="w-4 h-4" />} onClick={fetchAlertas}>
          Actualizar
        </Button>
      </div>

      {/* Filtros */}
      <Card className="p-4">
        <div className="flex flex-wrap gap-2">
          {['', 'PROGRAMADA', 'ENVIADA', 'FALLIDA', 'RESUELTA_MANUAL', 'CANCELADA'].map((est) => (
            <button
              key={est}
              onClick={() => { setFiltroEstado(est); setPagination((p) => ({ ...p, page: 1 })); }}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                filtroEstado === est ? 'text-white shadow-sm' : ''
              }`}
              style={{
                backgroundColor: filtroEstado === est ? 'var(--color-primary)' : 'var(--color-surface)',
                color: filtroEstado === est ? 'var(--color-text-on-primary)' : 'var(--color-text-secondary)',
              }}
            >
              {est || 'Todas'}
            </button>
          ))}
        </div>
      </Card>

      {/* Tabla */}
      <Card className="overflow-hidden p-0 shadow-sm" style={{ borderColor: 'var(--color-border)' }}>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm border-collapse">
            <thead style={{ backgroundColor: 'var(--color-surface)', borderBottom: '1px solid var(--color-border)' }}>
              <tr className="text-xs font-bold uppercase tracking-wider" style={{ color: 'var(--color-text-tertiary)' }}>
                <th className="py-3.5 px-4">Visitante</th>
                <th className="py-3.5 px-4">Teléfono</th>
                <th className="py-3.5 px-4">Carnet</th>
                <th className="py-3.5 px-4">Programada</th>
                <th className="py-3.5 px-4">Estado</th>
                <th className="py-3.5 px-4">Min. Rest.</th>
                <th className="py-3.5 px-4 text-right">Acción</th>
              </tr>
            </thead>
            <tbody className="divide-y" style={{ color: 'var(--color-text-primary)' }}>
              {loading ? (
                <tr><td colSpan={7} className="py-12 text-center" style={{ color: 'var(--color-text-tertiary)' }}>Cargando...</td></tr>
              ) : alertas.length === 0 ? (
                <tr><td colSpan={7} className="py-12 text-center" style={{ color: 'var(--color-text-tertiary)' }}>No hay alertas con los filtros seleccionados.</td></tr>
              ) : (
                alertas.map((a) => (
                  <tr key={a.id} className="transition-colors" style={{ borderColor: 'var(--color-border)' }}>
                    <td className="py-3.5 px-4">
                      <div className="font-semibold">{a.visitante_nombre}</div>
                      <div className="text-xs font-mono" style={{ color: 'var(--color-text-tertiary)' }}>{a.visita_codigo}</div>
                    </td>
                    <td className="py-3.5 px-4">
                      <span className="flex items-center gap-1 text-xs"><Phone className="w-3.5 h-3.5" /> {a.visitante_telefono || a.telefono_destino}</span>
                    </td>
                    <td className="py-3.5 px-4"><span className="font-mono font-bold text-xs">{a.carnet_numero}</span></td>
                    <td className="py-3.5 px-4 text-xs font-mono">
                      <Clock className="w-3.5 h-3.5 inline mr-1" />
                      {new Date(a.programada_para).toLocaleString('es-VE', { hour: 'numeric', minute: 'numeric', hour12: true })}
                    </td>
                    <td className="py-3.5 px-4"><Badge variant={estadoVariant(a.estado)} size="sm">{a.estado}</Badge></td>
                    <td className="py-3.5 px-4 text-xs font-mono">{a.tiempo_restante_minutos > 0 ? `${a.tiempo_restante_minutos} min` : '—'}</td>
                    <td className="py-3.5 px-4 text-right">
                      {canResolveAlertas && ['PROGRAMADA', 'ENVIADA', 'FALLIDA'].includes(a.estado) && (
                        <Button variant="outline" size="sm" onClick={() => { setSelectedAlerta(a); setObservaciones(''); }}>
                          Resolver
                        </Button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        {/* Paginación */}
        {pagination.total_pages > 1 && (
          <div className="flex items-center justify-between p-4 border-t" style={{ borderColor: 'var(--color-border)' }}>
            <span className="text-xs" style={{ color: 'var(--color-text-tertiary)' }}>
              Página {pagination.page} de {pagination.total_pages} · {pagination.total} alertas
            </span>
            <div className="flex gap-2">
              <Button variant="outline" size="sm" disabled={pagination.page <= 1} onClick={() => setPagination((p) => ({ ...p, page: p.page - 1 }))}>
                Anterior
              </Button>
              <Button variant="outline" size="sm" disabled={pagination.page >= pagination.total_pages} onClick={() => setPagination((p) => ({ ...p, page: p.page + 1 }))}>
                Siguiente
              </Button>
            </div>
          </div>
        )}
      </Card>

      {/* Modal Resolver */}
      {selectedAlerta && (
        <Modal isOpen={true} onClose={() => setSelectedAlerta(null)} title={`Resolver Alerta — ${selectedAlerta.visita_codigo}`}>
          <div className="space-y-4">
            <div className="text-sm space-y-1" style={{ color: 'var(--color-text-primary)' }}>
              <div><strong>Visitante:</strong> {selectedAlerta.visitante_nombre}</div>
              <div><strong>Carnet:</strong> {selectedAlerta.carnet_numero}</div>
              <div><strong>Estado actual:</strong> <Badge variant={estadoVariant(selectedAlerta.estado)} size="sm">{selectedAlerta.estado}</Badge></div>
            </div>
            <Input
              label="Observaciones (opcional)"
              placeholder="Describa el motivo de la resolución manual..."
              value={observaciones}
              onChange={(e) => setObservaciones(e.target.value)}
            />
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="secondary" onClick={() => handleResolver('CANCELADA')} isLoading={isResolving}>
                <XCircle className="w-4 h-4 mr-1" /> Cancelar Alerta
              </Button>
              <Button variant="primary" onClick={() => handleResolver('RESUELTA_MANUAL')} isLoading={isResolving}>
                <CheckCircle className="w-4 h-4 mr-1" /> Resolver Manualmente
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
};

export default AlertsPage;
