import React, { useEffect, useState } from 'react';
import { Car, Clock, User, CheckCircle, LogOut, Search } from 'lucide-react';
import { Button, Badge, Card } from '../../../design-system';
import type { CroquisPuesto, PuestoOcupacionState } from '../../../types/croquis';

interface LiveMetricsBarProps {
  total: number;
  libres: number;
  ocupados: number;
  searchQuery: string;
  onSearchChange: (q: string) => void;
}

export const LiveMetricsBar: React.FC<LiveMetricsBarProps> = ({
  total,
  libres,
  ocupados,
  searchQuery,
  onSearchChange,
}) => {
  const pct = total > 0 ? Math.round((ocupados / total) * 100) : 0;

  return (
    <Card className="p-4">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-3 text-xs font-bold">
          <div className="px-3 py-1.5 rounded-lg bg-slate-100 text-slate-800 border border-slate-200">
            Total Puestos: <span className="font-mono text-sm ml-1">{total}</span>
          </div>
          <div className="px-3 py-1.5 rounded-lg bg-emerald-50 text-emerald-700 border border-emerald-200">
            Libres: <span className="font-mono text-sm ml-1">{libres}</span>
          </div>
          <div className="px-3 py-1.5 rounded-lg bg-red-50 text-red-700 border border-red-200">
            Ocupados: <span className="font-mono text-sm ml-1">{ocupados}</span>
          </div>
          <div className="px-3 py-1.5 rounded-lg bg-blue-50 text-blue-700 border border-blue-200">
            % Ocupación: <span className="font-mono text-sm ml-1">{pct}%</span>
          </div>
        </div>

        <div className="relative w-full lg:w-80">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Buscar placa o código (ej. A-01)..."
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            className="w-full pl-9 pr-3 py-2 text-xs border border-slate-300 rounded-xl bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/30"
          />
        </div>
      </div>
    </Card>
  );
};

function formatElapsed(iso?: string): string {
  if (!iso) return '00:00:00';
  const diffSec = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 1000));
  const h = String(Math.floor(diffSec / 3600)).padStart(2, '0');
  const m = String(Math.floor((diffSec % 3600) / 60)).padStart(2, '0');
  const s = String(diffSec % 60).padStart(2, '0');
  return `${h}:${m}:${s}`;
}

interface OcupacionDetailCardProps {
  puesto: CroquisPuesto;
  estado?: PuestoOcupacionState;
  onAssign: (puesto: CroquisPuesto) => void;
  onRelease: (puesto: CroquisPuesto, estado: PuestoOcupacionState) => void;
}

export const OcupacionDetailCard: React.FC<OcupacionDetailCardProps> = ({
  puesto,
  estado,
  onAssign,
  onRelease,
}) => {
  const [, setTick] = useState(0);
  const status = estado?.status || 'LIBRE';

  // Contador en vivo HH:MM:SS cada segundo cuando está ocupado
  useEffect(() => {
    if (status !== 'OCUPADO' || !estado?.horaIngreso) return;
    const id = setInterval(() => setTick((t) => t + 1), 1000);
    return () => clearInterval(id);
  }, [status, estado?.horaIngreso]);

  return (
    <Card className="p-4 space-y-3 border-slate-200">
      <div className="flex items-center justify-between border-b border-slate-100 pb-2">
        <div>
          <span className="text-xs font-mono font-bold text-slate-500 uppercase">Puesto Seleccionado</span>
          <h4 className="text-lg font-bold text-slate-900 font-mono">
            {puesto.code}{' '}
            <span className="text-xs font-sans font-normal text-slate-500">({puesto.category})</span>
          </h4>
        </div>
        <Badge variant={status === 'LIBRE' ? 'success' : status === 'OCUPADO' ? 'danger' : 'warning'}>
          {status}
        </Badge>
      </div>

      {status === 'OCUPADO' && estado ? (
        <div className="space-y-2 text-xs text-slate-700">
          <div className="flex items-center justify-between bg-slate-50 p-2 rounded-lg">
            <span className="text-slate-500 flex items-center gap-1"><Car className="w-3.5 h-3.5" /> Placa:</span>
            <span className="font-mono font-bold text-slate-900">{estado.placa || '—'}</span>
          </div>
          {estado.modelo && (
            <div className="flex items-center justify-between bg-slate-50 p-2 rounded-lg">
              <span className="text-slate-500">Tipo / Modelo:</span>
              <span className="font-medium">{estado.modelo}</span>
            </div>
          )}
          <div className="flex items-center justify-between bg-slate-50 p-2 rounded-lg">
            <span className="text-slate-500 flex items-center gap-1"><User className="w-3.5 h-3.5" /> Visitante:</span>
            <span className="font-medium">{estado.visitante || 'Visitante registrado'}</span>
          </div>
          <div className="flex items-center justify-between bg-slate-50 p-2 rounded-lg">
            <span className="text-slate-500 flex items-center gap-1"><Clock className="w-3.5 h-3.5" /> Hora Ingreso:</span>
            <span className="font-mono">
              {estado.horaIngreso ? new Date(estado.horaIngreso).toLocaleTimeString('es-VE') : '—'}
            </span>
          </div>
          <div className="flex items-center justify-between bg-red-50 border border-red-200 p-2.5 rounded-lg">
            <span className="text-red-700 font-semibold">Tiempo Transcurrido:</span>
            <span className="font-mono font-bold text-sm text-red-700">
              {formatElapsed(estado.horaIngreso)}
            </span>
          </div>
          <Button
            variant="danger"
            className="w-full mt-2"
            leftIcon={<LogOut className="w-4 h-4" />}
            onClick={() => onRelease(puesto, estado)}
          >
            Registrar Salida y Liberar
          </Button>
        </div>
      ) : (
        <div className="space-y-3 text-xs text-slate-600">
          <p>Este espacio se encuentra disponible para asignación inmediata.</p>
          <Button
            variant="primary"
            className="w-full"
            leftIcon={<CheckCircle className="w-4 h-4" />}
            onClick={() => onAssign(puesto)}
          >
            Asignar Ingreso de Vehículo
          </Button>
        </div>
      )}
    </Card>
  );
};
