import React, { useState } from 'react';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Badge } from '../../components/ui/Badge';
import { Modal } from '../../components/ui/Modal';
import { CreditCard, Plus, CheckCircle, AlertTriangle, Search, Filter } from 'lucide-react';

interface CarnetItem {
  id: string;
  numero: string;
  estado: 'DISPONIBLE' | 'ASIGNADO' | 'RETENIDO' | 'EXTRAVIADO';
  asignado_a?: string;
  hora_entrega?: string;
}

export const BadgesPage: React.FC = () => {
  const [searchTerm, setSearchTerm] = useState('');
  const [filtro, setFiltro] = useState<'TODOS' | 'DISPONIBLE' | 'ASIGNADO' | 'RETENIDO'>('TODOS');
  const [isLoteModalOpen, setIsLoteModalOpen] = useState(false);
  const [prefijo, setPrefijo] = useState('CEN-');
  const [inicio, setInicio] = useState(21);
  const [fin, setFin] = useState(30);

  const [carnets, setCarnets] = useState<CarnetItem[]>([
    { id: '1', numero: 'CEN-001', estado: 'DISPONIBLE' },
    { id: '2', numero: 'CEN-002', estado: 'DISPONIBLE' },
    { id: '3', numero: 'CEN-008', estado: 'DISPONIBLE' },
    { id: '4', numero: 'CEN-012', estado: 'ASIGNADO', asignado_a: 'Carlos Mendoza', hora_entrega: '08:15 AM' },
    { id: '5', numero: 'CEN-014', estado: 'DISPONIBLE' },
    { id: '6', numero: 'CEN-015', estado: 'ASIGNADO', asignado_a: 'Mariana Valero', hora_entrega: '09:05 AM' },
    { id: '7', numero: 'CEN-016', estado: 'DISPONIBLE' },
    { id: '8', numero: 'CEN-017', estado: 'DISPONIBLE' },
    { id: '9', numero: 'CEN-018', estado: 'RETENIDO', asignado_a: 'Retenido en Garita Sur', hora_entrega: 'Ayer' },
    { id: '10', numero: 'CEN-020', estado: 'DISPONIBLE' },
  ]);

  const handleCreateLote = (e: React.FormEvent) => {
    e.preventDefault();
    const nuevos: CarnetItem[] = [];
    for (let i = inicio; i <= fin; i++) {
      const numStr = i < 10 ? `00${i}` : i < 100 ? `0${i}` : `${i}`;
      nuevos.push({
        id: crypto.randomUUID(),
        numero: `${prefijo}${numStr}`,
        estado: 'DISPONIBLE',
      });
    }
    setCarnets([...carnets, ...nuevos]);
    setIsLoteModalOpen(false);
  };

  const disponiblesCount = carnets.filter((c) => c.estado === 'DISPONIBLE').length;
  const asignadosCount = carnets.filter((c) => c.estado === 'ASIGNADO').length;
  const retenidosCount = carnets.filter((c) => c.estado === 'RETENIDO').length;

  const filtrados = carnets.filter((c) => {
    const match = c.numero.toLowerCase().includes(searchTerm.toLowerCase()) ||
      (c.asignado_a && c.asignado_a.toLowerCase().includes(searchTerm.toLowerCase()));
    if (!match) return false;
    if (filtro === 'TODOS') return true;
    return c.estado === filtro;
  });

  return (
    <div className="space-y-6">
      {/* Cabecera */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
              <CreditCard className="w-6 h-6 text-primary" /> Inventario de Carnets Físicos
            </h2>
            <Badge variant="info">Sede Central</Badge>
          </div>
          <p className="text-xs text-slate-500">
            Control de inventario numerado con prevención de colisiones concurrentes y alertas de retención.
          </p>
        </div>

        <Button
          variant="primary"
          leftIcon={<Plus className="w-4 h-4" />}
          onClick={() => setIsLoteModalOpen(true)}
        >
          Registrar Lote de Carnets
        </Button>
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
              placeholder="Buscar por número o portador..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              leftIcon={<Search className="w-4 h-4 text-slate-400" />}
            />
          </div>

          <div className="flex gap-2">
            {(['TODOS', 'DISPONIBLE', 'ASIGNADO', 'RETENIDO'] as const).map((opt) => (
              <button
                key={opt}
                onClick={() => setFiltro(opt)}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                  filtro === opt ? 'bg-primary text-white' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                {opt}
              </button>
            ))}
          </div>
        </div>
      </Card>

      {/* Grid de Carnets Físicos */}
      <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-3">
        {filtrados.map((carnet) => (
          <div
            key={carnet.id}
            className={`p-3 rounded-xl border text-center transition-all ${
              carnet.estado === 'DISPONIBLE'
                ? 'bg-emerald-50/40 border-emerald-300 hover:border-emerald-500'
                : carnet.estado === 'ASIGNADO'
                ? 'bg-blue-50/40 border-blue-300'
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
            {carnet.asignado_a && (
              <div className="text-[10px] text-slate-500 mt-2 truncate font-medium">
                {carnet.asignado_a}
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Modal Lote */}
      <Modal isOpen={isLoteModalOpen} onClose={() => setIsLoteModalOpen(false)} title="Registrar Lote de Carnets">
        <form onSubmit={handleCreateLote} className="space-y-4">
          <Input label="Prefijo de Sede" value={prefijo} onChange={(e) => setPrefijo(e.target.value)} required />
          <div className="grid grid-cols-2 gap-3">
            <Input
              label="Número Inicial"
              type="number"
              value={inicio}
              onChange={(e) => setInicio(parseInt(e.target.value))}
              required
            />
            <Input
              label="Número Final"
              type="number"
              value={fin}
              onChange={(e) => setFin(parseInt(e.target.value))}
              required
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" type="button" onClick={() => setIsLoteModalOpen(false)}>
              Cancelar
            </Button>
            <Button variant="primary" type="submit">
              Generar Lote
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
export default BadgesPage;
