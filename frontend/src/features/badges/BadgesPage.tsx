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
  const [filtro, setFiltro] = useState<'TODOS' | 'DISPONIBLE' | 'ASIGNADO' | 'VIP_PERMANENTE' | 'RETENIDO'>('TODOS');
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
  const retenidosCount = carnets.filter((c) => c.estado === 'RETENIDO').length;

  const filtrados = carnets.filter((c) => {
    const match = c.numero.toLowerCase().includes(searchTerm.toLowerCase());
    if (!match) return false;
    if (filtro === 'TODOS') return true;
    return c.estado === filtro;
  });

  const carnetsPagination = useClientPagination(filtrados, 25);

  return (
    <div className="space-y-6">
      {/* Cabecera */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
              <CreditCard className="w-6 h-6 text-primary" /> Inventario de Carnets Físicos
            </h2>
            <Badge variant="info">{sedeActiva ? `${sedeActiva.codigo} - ${sedeActiva.nombre}` : 'Sin sede'}</Badge>
          </div>
          <p className="text-xs text-slate-500">
            Control de inventario numerado con prevención de colisiones concurrentes y alertas de retención.
          </p>
        </div>

        <div className="flex gap-2">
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

      {/* Tarjetas Métricas */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card className="flex items-center gap-4 bg-emerald-50/50 border-emerald-200">
          <div className="p-3 bg-emerald-600 text-white rounded-xl font-bold text-lg">
            {disponiblesCount}
          </div>
          <div>
            <span className="text-xs uppercase font-bold text-emerald-800 tracking-wider">Disponibles</span>
            <span className="block text-xs text-emerald-600">Listos en mostrador</span>
          </div>
        </Card>

        <Card className="flex items-center gap-4 bg-blue-50/50 border-blue-200">
          <div className="p-3 bg-blue-600 text-white rounded-xl font-bold text-lg">
            {asignadosCount}
          </div>
          <div>
            <span className="text-xs uppercase font-bold text-blue-800 tracking-wider">Asignados</span>
            <span className="block text-xs text-blue-600">En uso por visitantes</span>
          </div>
        </Card>

        <Card className="flex items-center gap-4 bg-red-50/50 border-red-200">
          <div className="p-3 bg-red-600 text-white rounded-xl font-bold text-lg">
            {retenidosCount}
          </div>
          <div>
            <span className="text-xs uppercase font-bold text-red-800 tracking-wider">Retenidos / Alerta</span>
            <span className="block text-xs text-red-600">Superaron tiempo límite</span>
          </div>
        </Card>
      </div>

      {/* Filtros */}
      <Card className="p-4">
        <div className="flex flex-col sm:flex-row items-center justify-between gap-3">
          <div className="w-full sm:w-80">
            <Input
              placeholder="Buscar por número..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              leftIcon={<Search className="w-4 h-4 text-slate-400" />}
            />
          </div>

          <div className="flex flex-wrap gap-2">
            {(['TODOS', 'DISPONIBLE', 'ASIGNADO', 'VIP_PERMANENTE', 'RETENIDO'] as const).map((opt) => (
              <button
                key={opt}
                onClick={() => setFiltro(opt)}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                  filtro === opt ? 'bg-primary text-white' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                {opt === 'VIP_PERMANENTE' ? 'VIP PERMANENTE' : opt}
              </button>
            ))}
          </div>
        </div>
      </Card>

      {/* Grid de Carnets Físicos */}
      {loading ? (
        <Card className="p-8 text-center text-sm text-slate-400">Cargando inventario de carnets...</Card>
      ) : filtrados.length === 0 ? (
        <Card className="p-8 text-center text-sm text-slate-400">No hay carnets registrados en esta sede.</Card>
      ) : (
        <div className="space-y-4">
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-3">
            {carnetsPagination.paginatedItems.map((carnet) => (
            <div
              key={carnet.id}
              className={`p-3 rounded-xl border text-center transition-all ${
                carnet.estado === 'DISPONIBLE'
                  ? 'bg-emerald-50/40 border-emerald-300 hover:border-emerald-500'
                  : carnet.estado === 'ASIGNADO'
                  ? 'bg-blue-50/40 border-blue-300'
                  : carnet.estado === 'VIP_PERMANENTE'
                  ? 'bg-amber-50/60 border-amber-400'
                  : 'bg-red-50/40 border-red-300'
              }`}
            >
              <div className="font-mono font-bold text-sm text-slate-900">{carnet.numero}</div>
              <div className="mt-1">
                <Badge
                  variant={
                    carnet.estado === 'DISPONIBLE'
                      ? 'success'
                      : carnet.estado === 'ASIGNADO'
                      ? 'info'
                      : 'danger'
                  }
                  size="sm"
                >
                  {carnet.estado}
                </Badge>
              </div>
              <div className="mt-2 flex items-center justify-center">
                <button
                  type="button"
                  onClick={() => setQrCarnet(carnet)}
                  className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-semibold border border-slate-200 bg-white hover:bg-slate-50 text-slate-700"
                  title="Ver / Imprimir QR del Carnet"
                >
                  <QrCode className="w-3 h-3 text-blue-600" /> QR
                </button>
              </div>
              {canCreateCarnets && carnet.estado !== 'ASIGNADO' && (
                <div className="mt-2 pt-2 border-t border-slate-200/70 flex items-center justify-center gap-1">
                  {carnet.estado === 'DISPONIBLE' ? (
                    <>
                      <button
                        type="button"
                        onClick={() => handleToggleEstadoCarnet(carnet, 'RETENIDO')}
                        className="p-1 text-amber-600 hover:bg-amber-100 rounded"
                        title="Marcar como Retenido / Inhabilitado"
                      >
                        <Ban className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDeleteCarnet(carnet)}
                        className="p-1 text-red-600 hover:bg-red-100 rounded"
                        title="Eliminar carnet"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </>
                  ) : (
                    <button
                      type="button"
                      onClick={() => handleToggleEstadoCarnet(carnet, 'DISPONIBLE')}
                      className="p-1 text-emerald-600 hover:bg-emerald-100 rounded text-[11px] font-semibold flex items-center gap-0.5"
                      title="Habilitar como Disponible"
                    >
                      <CheckCircle className="w-3.5 h-3.5" /> Habilitar
                    </button>
                  )}
                </div>
              )}
            </div>
          ))}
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
