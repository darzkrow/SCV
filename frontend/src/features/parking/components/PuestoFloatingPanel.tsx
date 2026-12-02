import React from 'react';
import { Copy, Trash2, X, RotateCw } from 'lucide-react';
import type { CroquisPuesto, PuestoCategoria } from '../../../types/croquis';

interface PuestoFloatingPanelProps {
  puesto: CroquisPuesto;
  onChange: (updated: Partial<CroquisPuesto>) => void;
  onDuplicate: () => void;
  onDelete: () => void;
  onClose: () => void;
}

const ANGLE_PRESETS = [
  { label: '0°', value: 0 },
  { label: '45°', value: 45 },
  { label: '-45°', value: -45 },
  { label: '90°', value: 90 },
];

export const PuestoFloatingPanel: React.FC<PuestoFloatingPanelProps> = ({
  puesto,
  onChange,
  onDuplicate,
  onDelete,
  onClose,
}) => {
  return (
    <div className="bg-white border border-slate-200 rounded-2xl shadow-lg p-4 space-y-3">
      <div className="flex items-center justify-between border-b border-slate-100 pb-2">
        <span className="text-xs font-bold uppercase tracking-wider text-slate-700">
          Propiedades del Puesto
        </span>
        <button type="button" onClick={onClose} className="text-slate-400 hover:text-slate-700">
          <X className="w-4 h-4" />
        </button>
      </div>

      <div className="grid grid-cols-2 gap-2.5">
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">Código</label>
          <input
            type="text"
            value={puesto.code}
            onChange={(e) => onChange({ code: e.target.value.toUpperCase() })}
            className="w-full px-2.5 py-1.5 text-xs font-mono font-bold border border-slate-300 rounded-lg"
          />
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">Categoría</label>
          <select
            value={puesto.category}
            onChange={(e) => onChange({ category: e.target.value as PuestoCategoria })}
            className="w-full px-2 py-1.5 text-xs border border-slate-300 rounded-lg bg-white"
          >
            <option value="regular">Regular</option>
            <option value="vip">VIP</option>
            <option value="discapacitados">Discapacitados</option>
            <option value="moto">Moto</option>
            <option value="carga">Carga</option>
          </select>
        </div>
      </div>

      <div>
        <div className="flex items-center justify-between mb-1">
          <label className="text-[11px] font-semibold text-slate-500 flex items-center gap-1">
            <RotateCw className="w-3 h-3" /> Rotación por Centroide ({puesto.angle}°)
          </label>
          <div className="flex gap-1">
            {ANGLE_PRESETS.map((a) => (
              <button
                key={a.value}
                type="button"
                onClick={() => onChange({ angle: a.value })}
                className={`px-1.5 py-0.5 text-[10px] font-mono rounded border ${
                  puesto.angle === a.value
                    ? 'bg-blue-600 text-white border-blue-600'
                    : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100'
                }`}
              >
                {a.label}
              </button>
            ))}
          </div>
        </div>
        <input
          type="range"
          min={-180}
          max={180}
          step={5}
          value={puesto.angle}
          onChange={(e) => onChange({ angle: Number(e.target.value) })}
          className="w-full"
        />
      </div>

      <div className="grid grid-cols-2 gap-2.5">
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">Ancho (px)</label>
          <input
            type="number"
            min={30}
            max={200}
            value={puesto.width}
            onChange={(e) => onChange({ width: Math.max(30, Number(e.target.value) || 64) })}
            className="w-full px-2.5 py-1.5 text-xs font-mono border border-slate-300 rounded-lg"
          />
        </div>
        <div>
          <label className="block text-[11px] font-semibold text-slate-500 mb-1">Alto (px)</label>
          <input
            type="number"
            min={40}
            max={240}
            value={puesto.height}
            onChange={(e) => onChange({ height: Math.max(40, Number(e.target.value) || 116) })}
            className="w-full px-2.5 py-1.5 text-xs font-mono border border-slate-300 rounded-lg"
          />
        </div>
      </div>

      <div className="flex gap-2 pt-2 border-t border-slate-100">
        <button
          type="button"
          onClick={onDuplicate}
          className="flex-1 flex items-center justify-center gap-1.5 px-3 py-1.5 text-xs font-semibold bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg"
        >
          <Copy className="w-3.5 h-3.5" /> Duplicar (Ctrl+D)
        </button>
        <button
          type="button"
          onClick={onDelete}
          className="flex items-center justify-center gap-1 px-3 py-1.5 text-xs font-semibold bg-red-50 hover:bg-red-100 text-red-600 rounded-lg"
        >
          <Trash2 className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  );
};
