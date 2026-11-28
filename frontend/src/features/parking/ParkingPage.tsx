import React, { useState } from 'react';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { Modal } from '../../components/ui/Modal';
import { Car, Clock, ShieldCheck, MapPin, CheckCircle, AlertCircle, XCircle } from 'lucide-react';

interface PuestoItem {
  codigo: string;
  zona: string;
  estado: 'LIBRE' | 'OCUPADO' | 'RESERVADO';
  placa?: string;
  visitante?: string;
  hora_ingreso?: string;
  tiempo?: string;
}

export const ParkingPage: React.FC = () => {
  const [selectedZona, setSelectedZona] = useState<'TODAS' | 'ZONA_A' | 'ZONA_B' | 'VIP'>('TODAS');
  const [selectedPuesto, setSelectedPuesto] = useState<PuestoItem | null>(null);

  const [puestos, setPuestos] = useState<PuestoItem[]>([
    { codigo: 'A-01', zona: 'ZONA_A', estado: 'LIBRE' },
    { codigo: 'A-02', zona: 'ZONA_A', estado: 'OCUPADO', placa: 'ABC-1234', visitante: 'Carlos Mendoza', hora_ingreso: '08:15 AM', tiempo: '1h 45m' },
    { codigo: 'A-03', zona: 'ZONA_A', estado: 'LIBRE' },
    { codigo: 'A-04', zona: 'ZONA_A', estado: 'OCUPADO', placa: 'XYZ-7890', visitante: 'Mariana Valero', hora_ingreso: '09:05 AM', tiempo: '55m' },
    { codigo: 'A-05', zona: 'ZONA_A', estado: 'LIBRE' },
    { codigo: 'A-06', zona: 'ZONA_A', estado: 'LIBRE' },
    { codigo: 'B-01', zona: 'ZONA_B', estado: 'LIBRE' },
    { codigo: 'B-02', zona: 'ZONA_B', estado: 'OCUPADO', placa: 'DEF-5521', visitante: 'Contratista Eléctrico', hora_ingreso: '07:20 AM', tiempo: '2h 40m' },
    { codigo: 'B-03', zona: 'ZONA_B', estado: 'LIBRE' },
    { codigo: 'B-04', zona: 'ZONA_B', estado: 'LIBRE' },
    { codigo: 'VIP-01', zona: 'VIP', estado: 'RESERVADO', visitante: 'Presidencia Hidroven' },
    { codigo: 'VIP-02', zona: 'VIP', estado: 'LIBRE' },
  ]);

  const libres = puestos.filter((p) => p.estado === 'LIBRE').length;
  const ocupados = puestos.filter((p) => p.estado === 'OCUPADO').length;
  const reservados = puestos.filter((p) => p.estado === 'RESERVADO').length;

  const handleLiberarPuesto = (codigo: string) => {
    setPuestos((prev) =>
      prev.map((p) =>
        p.codigo === codigo
          ? { ...p, estado: 'LIBRE', placa: undefined, visitante: undefined, hora_ingreso: undefined, tiempo: undefined }
          : p
      )
    );
    setSelectedPuesto(null);
  };

  const puestosFiltrados = puestos.filter((p) => {
    if (selectedZona === 'TODAS') return true;
    return p.zona === selectedZona;
  });

  return (
    <div className="space-y-6">
      {/* Cabecera */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
              <Car className="w-6 h-6 text-primary" /> Croquis Interactivo de Estacionamiento
            </h2>
            <Badge variant="info">Sede Central</Badge>
          </div>
          <p className="text-xs text-slate-500">
            Control visual de plazas en tiempo real con transacciones atómicas que impiden doble asignación.
          </p>
        </div>

        {/* Resumen de Capacidad */}
        <div className="flex gap-2">
          <div className="flex items-center gap-1.5 px-3 py-1.5 bg-emerald-50 text-emerald-700 rounded-lg text-xs font-bold border border-emerald-200">
            🟢 Libres: {libres}
          </div>
          <div className="flex items-center gap-1.5 px-3 py-1.5 bg-red-50 text-red-700 rounded-lg text-xs font-bold border border-red-200">
            🔴 Ocupados: {ocupados}
          </div>
          <div className="flex items-center gap-1.5 px-3 py-1.5 bg-amber-50 text-amber-700 rounded-lg text-xs font-bold border border-amber-200">
            🟡 Reservados: {reservados}
          </div>
        </div>
      </div>

      {/* Selector de Zonas */}
      <div className="flex gap-2 border-b border-slate-200 pb-2">
        {(['TODAS', 'ZONA_A', 'ZONA_B', 'VIP'] as const).map((zona) => (
          <button
            key={zona}
            onClick={() => setSelectedZona(zona)}
            className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-colors ${
              selectedZona === zona ? 'bg-primary text-white shadow-sm' : 'bg-white text-slate-600 border border-slate-200 hover:bg-slate-50'
            }`}
          >
            {zona === 'TODAS' ? 'Todas las Zonas' : zona.replace('_', ' ')}
          </button>
        ))}
      </div>

      {/* Croquis Vectorial Interactivo */}
      <Card className="p-6 bg-slate-950 text-white border-slate-800 shadow-xl">
        <div className="flex items-center justify-between mb-4 border-b border-slate-800 pb-3">
          <span className="text-xs font-mono font-bold text-slate-400 flex items-center gap-2">
            <MapPin className="w-4 h-4 text-primary" /> CROQUIS PLANTA GARITA PRINCIPAL
          </span>
          <span className="text-[11px] text-slate-400">
            Haga click en cualquier puesto para ver detalles o liberar plaza
          </span>
        </div>

        {/* Layout de Puestos */}
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-3 pt-2">
          {puestosFiltrados.map((p) => {
            const isLibre = p.estado === 'LIBRE';
            const isOcupado = p.estado === 'OCUPADO';

            return (
              <button
                key={p.codigo}
                onClick={() => setSelectedPuesto(p)}
                className={`p-4 rounded-xl border text-center transition-all transform hover:scale-[1.02] cursor-pointer flex flex-col justify-between h-28 ${
                  isLibre
                    ? 'border-emerald-500/40 bg-emerald-950/20 hover:bg-emerald-950/40'
                    : isOcupado
                    ? 'border-red-500/40 bg-red-950/20 hover:bg-red-950/40'
                    : 'border-amber-500/40 bg-amber-950/20 hover:bg-amber-950/40'
                }`}
              >
                <div className="flex justify-between items-center w-full">
                  <span className="font-mono font-bold text-xs text-white">{p.codigo}</span>
                  <span className="text-xs">{isLibre ? '🟢' : isOcupado ? '🔴' : '🟡'}</span>
                </div>

                {isOcupado ? (
                  <div className="space-y-0.5 text-left">
                    <span className="block text-xs font-bold text-red-400 font-mono">{p.placa}</span>
                    <span className="block text-[10px] text-slate-400 truncate">{p.visitante}</span>
                    <span className="block text-[10px] text-slate-500">{p.tiempo}</span>
                  </div>
                ) : isLibre ? (
                  <div className="text-[11px] text-emerald-400 font-semibold text-center">
                    DISPONIBLE
                  </div>
                ) : (
                  <div className="text-[11px] text-amber-400 font-semibold text-center">
                    RESERVADO
                  </div>
                )}
              </button>
            );
          })}
        </div>
      </Card>

      {/* Modal Detalle de Puesto */}
      {selectedPuesto && (
        <Modal
          isOpen={true}
          onClose={() => setSelectedPuesto(null)}
          title={`Detalle de Puesto ${selectedPuesto.codigo}`}
        >
          <div className="space-y-4">
            <div className="flex items-center justify-between p-3 bg-slate-50 rounded-xl border border-slate-200">
              <span className="text-xs font-semibold text-slate-500">Estado Actual:</span>
              <Badge
                variant={
                  selectedPuesto.estado === 'LIBRE'
                    ? 'success'
                    : selectedPuesto.estado === 'OCUPADO'
                    ? 'danger'
                    : 'warning'
                }
              >
                {selectedPuesto.estado}
              </Badge>
            </div>

            {selectedPuesto.estado === 'OCUPADO' ? (
              <div className="space-y-2 text-sm text-slate-700 bg-white p-3 rounded-xl border border-slate-100">
                <div><strong>Placa Vehicular:</strong> <span className="font-mono font-bold">{selectedPuesto.placa}</span></div>
                <div><strong>Conductor / Visitante:</strong> {selectedPuesto.visitante}</div>
                <div><strong>Hora de Ingreso:</strong> {selectedPuesto.hora_ingreso}</div>
                <div><strong>Tiempo en Instalaciones:</strong> {selectedPuesto.tiempo}</div>
                <div className="pt-3">
                  <Button
                    variant="danger"
                    className="w-full"
                    onClick={() => handleLiberarPuesto(selectedPuesto.codigo)}
                  >
                    Liberar Puesto Ahora (Salida de Vehículo)
                  </Button>
                </div>
              </div>
            ) : (
              <div className="text-center py-4 text-slate-500 text-sm">
                Este puesto se encuentra libre y disponible para asignación automática durante el check-in.
              </div>
            )}
          </div>
        </Modal>
      )}
    </div>
  );
};
export default ParkingPage;
