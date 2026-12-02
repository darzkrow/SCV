import React, { useState, useEffect } from 'react';
import { useAuthStore } from '../../stores/authStore';
import { usePermissions } from '../../hooks/usePermissions';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Badge } from '../../components/ui/Badge';
import { Modal } from '../../components/ui/Modal';
import { PaginationBar, useClientPagination } from '../../components/ui/PaginationBar';
import { CreditCard, Plus, Search, RefreshCcw, Trash2, Ban, CheckCircle, QrCode } from 'lucide-react';
import { QrCodeBox } from '../../components/common/QrCodeBox';
import { listCarnets, createCarnet, createCarnetLote, updateCarnet, deleteCarnet } from '../../api/badges';
import type { Carnet } from '../../types';

export const BadgesPage: React.FC = () => {
  const { sedeActiva } = useAuthStore();
  const { tienePermiso } = usePermissions();
  const canCreateCarnets = tienePermiso('carnets.crear');
  const sedeId = sedeActiva?.id || '';
  const defaultPrefix =
    sedeActiva?.tipo_sede === 'SUCURSAL'
      ? `${sedeActiva.prefijo_carnet || sedeActiva.codigo}-`
      : sedeActiva?.prefijo_carnet
      ? `${sedeActiva.prefijo_carnet}-`
      : sedeActiva?.codigo
      ? `${sedeActiva.codigo.split('-')[0]}-`
      : 'CEN-';

  const [searchTerm, setSearchTerm] = useState('');
  const [filtro, setFiltro] = useState<
    'TODOS' | 'DISPONIBLE' | 'ASIGNADO' | 'VIP_PERMANENTE' | 'RETENIDO' | 'EXTRAVIADO'
  >('TODOS');
  const [isLoteModalOpen, setIsLoteModalOpen] = useState(false);
  const [isSingleModalOpen, setIsSingleModalOpen] = useState(false);
  const [qrCarnet, setQrCarnet] = useState<Carnet | null>(null);
  const [singleNumero, setSingleNumero] = useState('');
  const [prefijo, setPrefijo] = useState(defaultPrefix);
  const [inicio, setInicio] = useState(11);
  const [cantidad, setCantidad] = useState(10);
  const [carnets, setCarnets] = useState<Carnet[]>([]);
  const [loading, setLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    setPrefijo(defaultPrefix);
  }, [defaultPrefix]);

  const fetchCarnets = async () => {
    if (!sedeId) return;
    setLoading(true);
    try {
      const data = await listCarnets(sedeId);
      setCarnets(Array.isArray(data) ? data : []);
    } catch (err) {
      console.error('Error cargando carnets:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCarnets();
  }, [sedeId]);

  const handleCreateSingle = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!sedeId || !singleNumero.trim()) return;
    setErrorMsg(null);
    setIsSubmitting(true);
    try {
      await createCarnet(sedeId, { numero: singleNumero.trim().toUpperCase() });
      setSingleNumero('');
      setIsSingleModalOpen(false);
      await fetchCarnets();
    } catch (err: any) {
      setErrorMsg(err?.response?.data?.error?.message || 'Error creando el carnet.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleToggleEstadoCarnet = async (carnet: Carnet, nuevoEstado: Carnet['estado']) => {
    if (!sedeId) return;
    setErrorMsg(null);
    try {
      await updateCarnet(sedeId, carnet.id, { estado: nuevoEstado });
      await fetchCarnets();
    } catch (err: any) {
      setErrorMsg(err?.response?.data?.error?.message || 'No se pudo actualizar el estado del carnet.');
    }
  };

  const handleDeleteCarnet = async (carnet: Carnet) => {
    if (!sedeId) return;
    setErrorMsg(null);
    try {
      await deleteCarnet(sedeId, carnet.id);
      await fetchCarnets();
    } catch (err: any) {
      setErrorMsg(err?.response?.data?.error?.message || 'No se pudo eliminar el carnet.');
    }
  };

  const handleCreateLote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!sedeId) return;
    setErrorMsg(null);
    setIsSubmitting(true);
    try {
      await createCarnetLote(sedeId, { prefijo, inicio, cantidad });
      setIsLoteModalOpen(false);
      await fetchCarnets();
    } catch (err: any) {
      setErrorMsg(err?.response?.data?.error?.message || 'Error generando el lote de carnets.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const disponiblesCount = carnets.filter((c) => c.estado === 'DISPONIBLE').length;
  const asignadosCount = carnets.filter((c) => c.estado === 'ASIGNADO').length;
  const incidenciasCount = carnets.filter((c) =>
    ['RETENIDO', 'EXTRAVIADO', 'DAÑADO'].includes(c.estado),
  ).length;

  const filtrados = carnets.filter((c) => {
    const match = c.numero.toLowerCase().includes(searchTerm.toLowerCase());
    if (!match) return false;
    if (filtro === 'TODOS') return true;
    return c.estado === filtro;
  });

  const carnetsPagination = useClientPagination(filtrados, 25);

  const getEstadoAccent = (estado: Carnet['estado']) => {
    switch (estado) {
      case 'DISPONIBLE':
        return { border: '#10b981', badge: 'success' as const, label: 'Disponible' };
      case 'ASIGNADO':
        return { border: '#3b82f6', badge: 'info' as const, label: 'Asignado' };
      case 'VIP_PERMANENTE':
        return { border: '#f59e0b', badge: 'warning' as const, label: 'VIP' };
      default:
        return { border: '#ef4444', badge: 'danger' as const, label: estado };
    }
  };

  return (
    <div className="space-y-5">
      {/* Cabecera */}
      <div
        className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-5 rounded-2xl border shadow-sm"
        style={{
          backgroundColor: 'var(--color-surface-card)',
          borderColor: 'var(--color-border)',
        }}
      >
        <div>
          <div className="flex flex-wrap items-center gap-2 mb-1">
            <h2
              className="text-xl font-bold flex items-center gap-2"
              style={{ color: 'var(--color-text-primary)' }}
            >
              <CreditCard className="w-6 h-6" style={{ color: 'var(--color-primary)' }} />
              Inventario de Carnets Físicos
            </h2>
            <Badge variant="info">{sedeActiva ? `${sedeActiva.codigo} - ${sedeActiva.nombre}` : 'Sin sede'}</Badge>
          </div>
          <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            Control de inventario numerado con prevención de colisiones concurrentes y trazabilidad QR.
          </p>
        </div>

        <div className="flex flex-wrap gap-2 shrink-0">
          <Button variant="secondary" leftIcon={<RefreshCcw className="w-4 h-4" />} onClick={fetchCarnets}>
            Actualizar
          </Button>
          {canCreateCarnets && (
            <>
              <Button
                variant="outline"
                leftIcon={<Plus className="w-4 h-4" />}
                onClick={() => { setErrorMsg(null); setSingleNumero(defaultPrefix); setIsSingleModalOpen(true); }}
              >
                Nuevo Carnet
              </Button>
              <Button
                variant="primary"
                leftIcon={<Plus className="w-4 h-4" />}
                onClick={() => { setErrorMsg(null); setIsLoteModalOpen(true); }}
              >
                Registrar Lote de Carnets
              </Button>
            </>
          )}
        </div>
      </div>

      {errorMsg && !isSingleModalOpen && !isLoteModalOpen && (
        <div className="p-3 rounded-xl border border-red-200 bg-red-50 text-red-700 text-xs flex items-center justify-between gap-2">
          <span>{errorMsg}</span>
          <button type="button" onClick={() => setErrorMsg(null)} className="font-semibold underline">
            Cerrar
          </button>
        </div>
      )}

      {/* Tarjetas Métricas */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
        <div
          className="p-4 rounded-2xl border shadow-sm flex items-center justify-between gap-3"
          style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
        >
          <div>
            <span className="text-[11px] uppercase font-bold tracking-wider" style={{ color: 'var(--color-text-tertiary)' }}>
              Total Activos
            </span>
            <div className="text-2xl font-extrabold mt-0.5" style={{ color: 'var(--color-text-primary)' }}>
              {carnets.length}
            </div>
            <span className="text-[11px]" style={{ color: 'var(--color-text-secondary)' }}>En esta sede</span>
          </div>
          <div className="w-10 h-10 rounded-xl flex items-center justify-center shrink-0" style={{ backgroundColor: 'var(--color-surface)', color: 'var(--color-primary)' }}>
            <CreditCard className="w-5 h-5" />
          </div>
        </div>

        <div
          className="p-4 rounded-2xl border shadow-sm flex items-center justify-between gap-3"
          style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
        >
          <div>
            <span className="text-[11px] uppercase font-bold tracking-wider text-emerald-700">
              Disponibles
            </span>
            <div className="text-2xl font-extrabold text-emerald-600 mt-0.5">
              {disponiblesCount}
            </div>
            <span className="text-[11px]" style={{ color: 'var(--color-text-secondary)' }}>Listos en mostrador</span>
          </div>
          <div className="w-10 h-10 rounded-xl bg-emerald-500/10 text-emerald-600 flex items-center justify-center shrink-0">
            <CheckCircle className="w-5 h-5" />
          </div>
        </div>

        <div
          className="p-4 rounded-2xl border shadow-sm flex items-center justify-between gap-3"
          style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
        >
          <div>
            <span className="text-[11px] uppercase font-bold tracking-wider text-blue-700">
              Asignados
            </span>
            <div className="text-2xl font-extrabold text-blue-600 mt-0.5">
              {asignadosCount}
            </div>
            <span className="text-[11px]" style={{ color: 'var(--color-text-secondary)' }}>En uso por visitantes</span>
          </div>
          <div className="w-10 h-10 rounded-xl bg-blue-500/10 text-blue-600 flex items-center justify-center shrink-0">
            <QrCode className="w-5 h-5" />
          </div>
        </div>

        <div
          className="p-4 rounded-2xl border shadow-sm flex items-center justify-between gap-3"
          style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
        >
          <div>
            <span className="text-[11px] uppercase font-bold tracking-wider text-red-700">
              Incidencias / Retenidos
            </span>
            <div className="text-2xl font-extrabold text-red-600 mt-0.5">
              {incidenciasCount}
            </div>
            <span className="text-[11px]" style={{ color: 'var(--color-text-secondary)' }}>Extraviados, dañados o retenidos</span>
          </div>
          <div className="w-10 h-10 rounded-xl bg-red-500/10 text-red-600 flex items-center justify-center shrink-0">
            <Ban className="w-5 h-5" />
          </div>
        </div>
      </div>

      {/* Filtros */}
      <div
        className="p-3.5 rounded-2xl border shadow-sm flex flex-col lg:flex-row lg:items-center justify-between gap-3"
        style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
      >
        <div className="w-full lg:w-72">
          <Input
            placeholder="Buscar por número de carnet..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            leftIcon={<Search className="w-4 h-4" style={{ color: 'var(--color-text-tertiary)' }} />}
          />
        </div>

        <div className="flex flex-wrap gap-1.5">
          {([
            { id: 'TODOS', label: `Todos (${carnets.length})` },
            { id: 'DISPONIBLE', label: `Disponibles (${disponiblesCount})` },
            { id: 'ASIGNADO', label: `Asignados (${asignadosCount})` },
            { id: 'VIP_PERMANENTE', label: 'VIP Permanente' },
            { id: 'RETENIDO', label: 'Retenidos' },
            { id: 'EXTRAVIADO', label: 'Extraviados' },
          ] as const).map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => setFiltro(opt.id)}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors"
              style={
                filtro === opt.id
                  ? {
                      backgroundColor: 'var(--color-primary)',
                      borderColor: 'var(--color-primary)',
                      color: '#ffffff',
                    }
                  : {
                      backgroundColor: 'var(--color-surface)',
                      borderColor: 'var(--color-border)',
                      color: 'var(--color-text-secondary)',
                    }
              }
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {/* Grid de Carnets Físicos */}
      {loading ? (
        <Card className="p-8 text-center text-sm" style={{ color: 'var(--color-text-tertiary)' }}>
          Cargando inventario de carnets...
        </Card>
      ) : filtrados.length === 0 ? (
        <Card className="p-8 text-center text-sm" style={{ color: 'var(--color-text-tertiary)' }}>
          No hay carnets que coincidan con el filtro seleccionado.
        </Card>
      ) : (
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-3.5">
            {carnetsPagination.paginatedItems.map((carnet) => {
              const accent = getEstadoAccent(carnet.estado);
              return (
                <div
                  key={carnet.id}
                  className="p-3.5 rounded-xl border shadow-sm transition-all hover:shadow-md flex flex-col justify-between gap-3"
                  style={{
                    backgroundColor: 'var(--color-surface-card)',
                    borderColor: 'var(--color-border)',
                    borderLeftWidth: '4px',
                    borderLeftColor: accent.border,
                  }}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <span className="text-[10px] uppercase font-semibold tracking-wider block" style={{ color: 'var(--color-text-tertiary)' }}>
                        Credencial
                      </span>
                      <div className="font-mono font-extrabold text-base truncate" style={{ color: 'var(--color-text-primary)' }}>
                        {carnet.numero}
                      </div>
                    </div>
                    <Badge variant={accent.badge} size="sm">
                      {accent.label}
                    </Badge>
                  </div>

                  <div
                    className="pt-2.5 border-t flex items-center justify-between gap-2"
                    style={{ borderColor: 'var(--color-border)' }}
                  >
                    <button
                      type="button"
                      onClick={() => setQrCarnet(carnet)}
                      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-semibold border transition-colors hover:opacity-90"
                      style={{
                        backgroundColor: 'var(--color-surface)',
                        borderColor: 'var(--color-border)',
                        color: 'var(--color-text-primary)',
                      }}
                      title="Ver / Imprimir QR del Carnet"
                    >
                      <QrCode className="w-3.5 h-3.5" style={{ color: 'var(--color-primary)' }} />
                      Ver QR
                    </button>

                    {canCreateCarnets && carnet.estado !== 'ASIGNADO' && (
                      <div className="flex items-center gap-1">
                        {carnet.estado === 'DISPONIBLE' ? (
                          <>
                            <button
                              type="button"
                              onClick={() => handleToggleEstadoCarnet(carnet, 'RETENIDO')}
                              className="p-1.5 text-amber-600 hover:bg-amber-500/10 rounded-lg transition-colors"
                              title="Marcar como Retenido / Inhabilitado"
                            >
                              <Ban className="w-3.5 h-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() => handleDeleteCarnet(carnet)}
                              className="p-1.5 text-red-600 hover:bg-red-500/10 rounded-lg transition-colors"
                              title="Eliminar carnet"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </>
                        ) : (
                          <button
                            type="button"
                            onClick={() => handleToggleEstadoCarnet(carnet, 'DISPONIBLE')}
                            className="px-2 py-1 text-emerald-600 hover:bg-emerald-500/10 rounded-lg text-[11px] font-semibold flex items-center gap-1 transition-colors"
                            title="Habilitar como Disponible"
                          >
                            <CheckCircle className="w-3.5 h-3.5" /> Habilitar
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
          <PaginationBar
            page={carnetsPagination.page}
            totalPages={carnetsPagination.totalPages}
            totalItems={carnetsPagination.totalItems}
            pageSize={carnetsPagination.pageSize}
            pageSizeOptions={[15, 25, 50, 100]}
            onPageChange={carnetsPagination.setPage}
            onPageSizeChange={carnetsPagination.setPageSize}
            itemLabel="carnets"
          />
        </div>
      )}

      {/* Modal Lote */}
      <Modal isOpen={isLoteModalOpen} onClose={() => setIsLoteModalOpen(false)} title="Registrar Lote de Carnets">
        <form onSubmit={handleCreateLote} className="space-y-4">
          {errorMsg && (
            <div className="p-2.5 text-xs bg-red-50 text-red-700 border border-red-200 rounded-lg">{errorMsg}</div>
          )}
          <Input label="Prefijo de Sede" value={prefijo} onChange={(e) => setPrefijo(e.target.value)} required />
          <div className="grid grid-cols-2 gap-3">
            <Input
              label="Número Inicial"
              type="number"
              min={1}
              value={inicio}
              onChange={(e) => setInicio(parseInt(e.target.value) || 1)}
              required
            />
            <Input
              label="Cantidad"
              type="number"
              min={1}
              max={500}
              value={cantidad}
              onChange={(e) => setCantidad(parseInt(e.target.value) || 1)}
              required
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" type="button" onClick={() => setIsLoteModalOpen(false)}>
              Cancelar
            </Button>
            <Button variant="primary" type="submit" isLoading={isSubmitting}>
              Generar Lote
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal Carnet Individual */}
      <Modal isOpen={isSingleModalOpen} onClose={() => setIsSingleModalOpen(false)} title="Registrar Carnet Individual">
        <form onSubmit={handleCreateSingle} className="space-y-4">
          {errorMsg && (
            <div className="p-2.5 text-xs bg-red-50 text-red-700 border border-red-200 rounded-lg">{errorMsg}</div>
          )}
          <Input
            label="Número / Código de Carnet"
            placeholder="Ej. CEN-099"
            value={singleNumero}
            onChange={(e) => setSingleNumero(e.target.value)}
            required
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" type="button" onClick={() => setIsSingleModalOpen(false)}>
              Cancelar
            </Button>
            <Button variant="primary" type="submit" isLoading={isSubmitting}>
              Crear Carnet
            </Button>
          </div>
        </form>
      </Modal>

      <Modal isOpen={Boolean(qrCarnet)} onClose={() => setQrCarnet(null)} title={`Código QR — Carnet ${qrCarnet?.numero || ''}`} maxWidth="sm">
        {qrCarnet && (
          <div className="flex flex-col items-center gap-3 py-2 text-center">
            <p className="text-xs text-slate-600">
              Imprima y adhiera este código QR al carnet físico para registrar salidas automáticas sin pedir cédula.
            </p>
            <QrCodeBox
              value={`CARNET:${qrCarnet.numero}`}
              title={`Carnet ${qrCarnet.numero}`}
              subtitle={sedeActiva?.nombre || 'SCGV'}
              size={190}
            />
            <Button variant="secondary" type="button" className="w-full" onClick={() => setQrCarnet(null)}>
              Cerrar
            </Button>
          </div>
        )}
      </Modal>
    </div>
  );
};
export default BadgesPage;
