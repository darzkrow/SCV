import React, { useRef, useState, useCallback, useEffect } from 'react';
import { ZoomIn, ZoomOut, Maximize2 } from 'lucide-react';
import type {
  CroquisDocument,
  CroquisPuesto,
  CroquisElementoVial,
  EditorTool,
  PuestoCategoria,
  PuestoOcupacionMap,
  PuestoEstadoOperativo,
} from '../../../types/croquis';

interface CroquisCanvasProps {
  doc: CroquisDocument;
  mode: 'operation' | 'edit';
  tool: EditorTool;
  ocupacion: PuestoOcupacionMap;
  selectedId: string | null;
  highlightIds?: Set<string>;
  defaultPuestoConfig: {
    width: number;
    height: number;
    angle: number;
    category: PuestoCategoria;
    prefix: string;
    startNumber: number;
  };
  onSelectElement: (id: string | null) => void;
  onAddPuesto: (puesto: CroquisPuesto) => void;
  onAddPuestosBatch: (puestos: CroquisPuesto[]) => void;
  onAddVial: (elem: CroquisElementoVial) => void;
  onMoveElement: (id: string, x: number, y: number) => void;
  onDuplicateSelected: () => void;
  onDeleteSelected: () => void;
  onPuestoOperationClick?: (puesto: CroquisPuesto) => void;
}

const ESTADO_COLORS: Record<PuestoEstadoOperativo, { fill: string; stroke: string; text: string }> = {
  LIBRE: { fill: 'rgba(16, 185, 129, 0.16)', stroke: '#10b981', text: '#34d399' },
  OCUPADO: { fill: 'rgba(239, 68, 68, 0.22)', stroke: '#ef4444', text: '#fca5a5' },
  RESERVADO: { fill: 'rgba(245, 158, 11, 0.22)', stroke: '#f59e0b', text: '#fcd34d' },
  MANTENIMIENTO: { fill: 'rgba(249, 115, 22, 0.22)', stroke: '#f97316', text: '#fdba74' },
};

/** Ícono vectorial de vehículo centrado en (0,0), orientado verticalmente dentro del puesto */
function VehicleSvgIcon({ category }: { category: PuestoCategoria }) {
  if (category === 'moto') {
    return (
      <g fill="#fca5a5" stroke="#ef4444" strokeWidth={1.2}>
        <rect x={-5} y={-18} width={10} height={36} rx={4} fill="#7f1d1d" />
        <circle cx={0} cy={-14} r={3.5} fill="#fca5a5" />
        <circle cx={0} cy={14} r={3.5} fill="#fca5a5" />
      </g>
    );
  }
  if (category === 'carga') {
    return (
      <g>
        <rect x={-20} y={-40} width={40} height={54} rx={4} fill="#7f1d1d" stroke="#ef4444" strokeWidth={1.5} />
        <rect x={-18} y={16} width={36} height={22} rx={5} fill="#991b1b" stroke="#fca5a5" strokeWidth={1.2} />
        <rect x={-14} y={20} width={28} height={8} rx={2} fill="#fecaca" opacity={0.7} />
      </g>
    );
  }
  return (
    <g>
      <rect x={-17} y={-34} width={34} height={68} rx={8} fill="#7f1d1d" stroke="#ef4444" strokeWidth={1.5} />
      {/* Parabrisas delantero y trasero */}
      <path d="M-12,-14 L12,-14 L10,-4 L-10,-4 Z" fill="#fecaca" opacity={0.75} />
      <path d="M-10,12 L10,12 L12,21 L-12,21 Z" fill="#fecaca" opacity={0.55} />
      {/* Techo */}
      <rect x={-10} y={-3} width={20} height={14} rx={3} fill="#991b1b" />
    </g>
  );
}

export const CroquisCanvas: React.FC<CroquisCanvasProps> = ({
  doc,
  mode,
  tool,
  ocupacion,
  selectedId,
  highlightIds,
  defaultPuestoConfig,
  onSelectElement,
  onAddPuesto,
  onAddPuestosBatch,
  onAddVial,
  onMoveElement,
  onDuplicateSelected,
  onDeleteSelected,
  onPuestoOperationClick,
}) => {
  const svgRef = useRef<SVGSVGElement | null>(null);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [isPanning, setIsPanning] = useState(false);
  const panStart = useRef({ clientX: 0, clientY: 0, panX: 0, panY: 0 });

  // Arrastre de elemento existente en modo edición
  const [draggingId, setDraggingId] = useState<string | null>(null);
  const dragOffset = useRef({ dx: 0, dy: 0 });

  // Trazado por arrastre (fila en lote o elemento vial)
  const [drawDraft, setDrawDraft] = useState<{ x1: number; y1: number; x2: number; y2: number } | null>(null);

  const snap = useCallback(
    (val: number) => {
      if (!doc.canvas.snapToGrid) return Math.round(val);
      const g = doc.canvas.gridSize || 20;
      return Math.round(val / g) * g;
    },
    [doc.canvas.snapToGrid, doc.canvas.gridSize]
  );

  // Convertir coordenadas de pantalla a coordenadas del lienzo SVG
  const screenToSvg = useCallback(
    (clientX: number, clientY: number) => {
      const svg = svgRef.current;
      if (!svg) return { x: 0, y: 0 };
      const rect = svg.getBoundingClientRect();
      const scaleX = doc.canvas.width / rect.width;
      const scaleY = doc.canvas.height / rect.height;
      const rawX = ((clientX - rect.left) * scaleX - pan.x) / zoom;
      const rawY = ((clientY - rect.top) * scaleY - pan.y) / zoom;
      return { x: rawX, y: rawY };
    },
    [doc.canvas.width, doc.canvas.height, pan.x, pan.y, zoom]
  );

  // Atajos de teclado en modo edición (Ctrl+D duplicar, Delete eliminar)
  useEffect(() => {
    if (mode !== 'edit') return;
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'd') {
        e.preventDefault();
        onDuplicateSelected();
      } else if (e.key === 'Delete' || e.key === 'Backspace') {
        if (selectedId) {
          e.preventDefault();
          onDeleteSelected();
        }
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [mode, selectedId, onDuplicateSelected, onDeleteSelected]);

  const handleWheel = (e: React.WheelEvent<SVGSVGElement>) => {
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.1 : 0.9;
    setZoom((z) => Math.min(3, Math.max(0.4, Number((z * factor).toFixed(2)))));
  };

  const handleSvgMouseDown = (e: React.MouseEvent<SVGSVGElement>) => {
    // Botón medio o herramienta pan
    if (e.button === 1 || tool === 'pan') {
      setIsPanning(true);
      panStart.current = { clientX: e.clientX, clientY: e.clientY, panX: pan.x, panY: pan.y };
      return;
    }

    if (mode !== 'edit') {
      if (e.target === svgRef.current) onSelectElement(null);
      return;
    }

    const pt = screenToSvg(e.clientX, e.clientY);
    const sx = snap(pt.x);
    const sy = snap(pt.y);

    if (tool === 'puesto') {
      const nextNum = defaultPuestoConfig.startNumber + doc.puestos.length;
      const code = `${defaultPuestoConfig.prefix}${String(nextNum).padStart(2, '0')}`;
      const nuevo: CroquisPuesto = {
        id: `p-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
        code,
        category: defaultPuestoConfig.category,
        x: sx,
        y: sy,
        width: defaultPuestoConfig.width,
        height: defaultPuestoConfig.height,
        angle: defaultPuestoConfig.angle,
      };
      onAddPuesto(nuevo);
      onSelectElement(nuevo.id);
      return;
    }

    if (tool === 'fila' || tool === 'muro' || tool === 'isla' || tool === 'entrada' || tool === 'salida' || tool === 'flecha') {
      setDrawDraft({ x1: sx, y1: sy, x2: sx, y2: sy });
      return;
    }

    // Deseleccionar si clic en fondo
    if (e.target === svgRef.current) {
      onSelectElement(null);
    }
  };

  const handleSvgMouseMove = (e: React.MouseEvent<SVGSVGElement>) => {
    if (isPanning) {
      const dx = e.clientX - panStart.current.clientX;
      const dy = e.clientY - panStart.current.clientY;
      setPan({ x: panStart.current.panX + dx, y: panStart.current.panY + dy });
      return;
    }

    const pt = screenToSvg(e.clientX, e.clientY);
    if (draggingId && mode === 'edit') {
      onMoveElement(draggingId, snap(pt.x - dragOffset.current.dx), snap(pt.y - dragOffset.current.dy));
      return;
    }

    if (drawDraft) {
      setDrawDraft({ ...drawDraft, x2: snap(pt.x), y2: snap(pt.y) });
    }
  };

  const handleSvgMouseUp = () => {
    if (isPanning) {
      setIsPanning(false);
      return;
    }
    if (draggingId) {
      setDraggingId(null);
      return;
    }
    if (drawDraft && mode === 'edit') {
      const dx = drawDraft.x2 - drawDraft.x1;
      const dy = drawDraft.y2 - drawDraft.y1;
      const dist = Math.hypot(dx, dy);

      if (tool === 'fila' && dist >= 40) {
        const stepSize = Math.max(defaultPuestoConfig.width + 14, 76);
        const count = Math.max(1, Math.min(30, Math.floor(dist / stepSize) + 1));
        const lineAngle = (Math.atan2(dy, dx) * 180) / Math.PI;
        const batch: CroquisPuesto[] = [];
        for (let i = 0; i < count; i++) {
          const t = count === 1 ? 0 : i / (count - 1);
          const cx = snap(drawDraft.x1 + dx * t);
          const cy = snap(drawDraft.y1 + dy * t);
          const num = defaultPuestoConfig.startNumber + doc.puestos.length + i;
          batch.push({
            id: `p-${Date.now()}-${i}-${Math.random().toString(36).slice(2, 5)}`,
            code: `${defaultPuestoConfig.prefix}${String(num).padStart(2, '0')}`,
            category: defaultPuestoConfig.category,
            x: cx,
            y: cy,
            width: defaultPuestoConfig.width,
            height: defaultPuestoConfig.height,
            angle: defaultPuestoConfig.angle !== 0 ? defaultPuestoConfig.angle : Math.round(lineAngle),
          });
        }
        onAddPuestosBatch(batch);
      } else if (tool !== 'fila' && dist >= 20) {
        const cx = (drawDraft.x1 + drawDraft.x2) / 2;
        const cy = (drawDraft.y1 + drawDraft.y2) / 2;
        const angle = Math.round((Math.atan2(dy, dx) * 180) / Math.PI);
        const defaultHeights: Record<string, number> = { muro: 14, isla: 34, entrada: 44, salida: 44, flecha: 28 };
        const labels: Record<string, string> = { muro: '', isla: 'ISLA', entrada: 'ENTRADA', salida: 'SALIDA', flecha: 'SENTIDO' };
        onAddVial({
          id: `v-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
          type: tool as CroquisElementoVial['type'],
          x: snap(cx),
          y: snap(cy),
          width: Math.max(40, Math.round(dist)),
          height: defaultHeights[tool] || 24,
          angle,
          label: labels[tool],
        });
      }
      setDrawDraft(null);
    }
  };

  const handleElementMouseDown = (e: React.MouseEvent, id: string, ex: number, ey: number, puesto?: CroquisPuesto) => {
    e.stopPropagation();
    if (mode === 'operation') {
      onSelectElement(id);
      if (puesto && onPuestoOperationClick) onPuestoOperationClick(puesto);
      return;
    }
    onSelectElement(id);
    if (tool === 'select') {
      const pt = screenToSvg(e.clientX, e.clientY);
      dragOffset.current = { dx: pt.x - ex, dy: pt.y - ey };
      setDraggingId(id);
    }
  };

  return (
    <div className="relative w-full rounded-2xl overflow-hidden border border-slate-800 bg-slate-950 shadow-xl select-none">
      {/* Controles de Zoom y Paneo */}
      <div className="absolute top-3 right-3 z-20 flex items-center gap-1.5 bg-slate-900/90 backdrop-blur border border-slate-700 rounded-xl p-1.5 text-slate-200">
        <button
          type="button"
          onClick={() => setZoom((z) => Math.max(0.4, Number((z - 0.15).toFixed(2))))}
          className="p-1.5 rounded-lg hover:bg-slate-800"
          title="Alejar"
        >
          <ZoomOut className="w-4 h-4" />
        </button>
        <span className="text-xs font-mono px-1.5 min-w-[48px] text-center">{Math.round(zoom * 100)}%</span>
        <button
          type="button"
          onClick={() => setZoom((z) => Math.min(3, Number((z + 0.15).toFixed(2))))}
          className="p-1.5 rounded-lg hover:bg-slate-800"
          title="Acercar"
        >
          <ZoomIn className="w-4 h-4" />
        </button>
        <button
          type="button"
          onClick={() => { setZoom(1); setPan({ x: 0, y: 0 }); }}
          className="p-1.5 rounded-lg hover:bg-slate-800"
          title="Restablecer vista"
        >
          <Maximize2 className="w-4 h-4" />
        </button>
      </div>

      <svg
        ref={svgRef}
        viewBox={`0 0 ${doc.canvas.width} ${doc.canvas.height}`}
        className={`w-full h-[540px] block ${tool === 'pan' || isPanning ? 'cursor-grab active:cursor-grabbing' : mode === 'edit' && tool !== 'select' ? 'cursor-crosshair' : 'cursor-default'}`}
        onWheel={handleWheel}
        onMouseDown={handleSvgMouseDown}
        onMouseMove={handleSvgMouseMove}
        onMouseUp={handleSvgMouseUp}
        onMouseLeave={handleSvgMouseUp}
      >
        <defs>
          <pattern
            id="croquis-grid"
            width={doc.canvas.gridSize}
            height={doc.canvas.gridSize}
            patternUnits="userSpaceOnUse"
          >
            <path
              d={`M ${doc.canvas.gridSize} 0 L 0 0 0 ${doc.canvas.gridSize}`}
              fill="none"
              stroke="rgba(148, 163, 184, 0.14)"
              strokeWidth="1"
            />
          </pattern>
        </defs>

        <g transform={`translate(${pan.x}, ${pan.y}) scale(${zoom})`}>
          {/* Fondo y Cuadrícula */}
          <rect width={doc.canvas.width} height={doc.canvas.height} fill="#0b1220" />
          {doc.canvas.showGrid && (
            <rect width={doc.canvas.width} height={doc.canvas.height} fill="url(#croquis-grid)" pointerEvents="none" />
          )}

          {/* Capa Base de Calco (Foto / Boceto) */}
          {doc.backgroundLayer.visible && doc.backgroundLayer.imageDataUrl && (
            <image
              href={doc.backgroundLayer.imageDataUrl}
              x={doc.backgroundLayer.offsetX}
              y={doc.backgroundLayer.offsetY}
              width={doc.canvas.width * doc.backgroundLayer.scale}
              height={doc.canvas.height * doc.backgroundLayer.scale}
              opacity={doc.backgroundLayer.opacity}
              preserveAspectRatio="xMidYMid meet"
              pointerEvents="none"
            />
          )}

          {/* Elementos de Vialidad y Delimitación */}
          {doc.vialidad.map((v) => {
            const isSel = selectedId === v.id;
            return (
              <g
                key={v.id}
                transform={`translate(${v.x}, ${v.y}) rotate(${v.angle})`}
                onMouseDown={(e) => handleElementMouseDown(e, v.id, v.x, v.y)}
                className="cursor-pointer"
              >
                {v.type === 'muro' && (
                  <rect x={-v.width / 2} y={-v.height / 2} width={v.width} height={v.height} rx={3} fill="#334155" stroke={isSel ? '#38bdf8' : '#64748b'} strokeWidth={isSel ? 2.5 : 1} />
                )}
                {v.type === 'isla' && (
                  <rect x={-v.width / 2} y={-v.height / 2} width={v.width} height={v.height} rx={12} fill="rgba(51, 65, 85, 0.7)" stroke={isSel ? '#38bdf8' : '#94a3b8'} strokeDasharray="6 4" strokeWidth={1.5} />
                )}
                {(v.type === 'entrada' || v.type === 'salida') && (
                  <rect
                    x={-v.width / 2}
                    y={-v.height / 2}
                    width={v.width}
                    height={v.height}
                    rx={8}
                    fill={v.type === 'entrada' ? 'rgba(16, 185, 129, 0.18)' : 'rgba(244, 63, 94, 0.18)'}
                    stroke={v.type === 'entrada' ? '#10b981' : '#f43f5e'}
                    strokeWidth={isSel ? 2.5 : 1.5}
                  />
                )}
                {v.type === 'flecha' && (
                  <g>
                    <line x1={-v.width / 2} y1={0} x2={v.width / 2 - 12} y2={0} stroke="#38bdf8" strokeWidth={3} strokeDasharray="8 4" />
                    <polygon points={`${v.width / 2},0 ${v.width / 2 - 14},-8 ${v.width / 2 - 14},8`} fill="#38bdf8" />
                  </g>
                )}
                {v.label && (
                  <text
                    x={0}
                    y={v.type === 'flecha' ? -10 : 4}
                    textAnchor="middle"
                    fill="#cbd5e1"
                    fontSize={10}
                    fontWeight="bold"
                    fontFamily="monospace"
                  >
                    {v.label}
                  </text>
                )}
              </g>
            );
          })}

          {/* Puestos de Estacionamiento (Rotación por centroide) */}
          {doc.puestos.map((p) => {
            const occ = ocupacion[p.code] || ocupacion[p.id];
            const status: PuestoEstadoOperativo = occ?.status || 'LIBRE';
            const colors = ESTADO_COLORS[status];
            const isSelected = selectedId === p.id;
            const isHighlighted = highlightIds?.has(p.id) || highlightIds?.has(p.code);

            return (
              <g
                key={p.id}
                transform={`translate(${p.x}, ${p.y}) rotate(${p.angle})`}
                onMouseDown={(e) => handleElementMouseDown(e, p.id, p.x, p.y, p)}
                className="cursor-pointer"
              >
                {/* Halo de enfoque en búsqueda o selección */}
                {(isSelected || isHighlighted) && (
                  <rect
                    x={-p.width / 2 - 5}
                    y={-p.height / 2 - 5}
                    width={p.width + 10}
                    height={p.height + 10}
                    rx={8}
                    fill="none"
                    stroke={isHighlighted ? '#38bdf8' : '#facc15'}
                    strokeWidth={2.5}
                    strokeDasharray={isHighlighted ? 'none' : '4 3'}
                  />
                )}

                {/* Contorno del puesto */}
                <rect
                  x={-p.width / 2}
                  y={-p.height / 2}
                  width={p.width}
                  height={p.height}
                  rx={6}
                  fill={colors.fill}
                  stroke={colors.stroke}
                  strokeWidth={isSelected ? 2.5 : 1.6}
                />

                {/* Ícono vehicular si está ocupado */}
                {status === 'OCUPADO' && <VehicleSvgIcon category={p.category} />}

                {/* Etiqueta central del puesto */}
                <text
                  x={0}
                  y={status === 'OCUPADO' ? -p.height / 2 + 13 : 2}
                  textAnchor="middle"
                  fill="#f8fafc"
                  fontSize={11}
                  fontWeight="bold"
                  fontFamily="monospace"
                >
                  {p.code}
                </text>

                {/* Categoría o Placa visible */}
                <text
                  x={0}
                  y={status === 'OCUPADO' ? p.height / 2 - 6 : 16}
                  textAnchor="middle"
                  fill={colors.text}
                  fontSize={9}
                  fontWeight="bold"
                  fontFamily="monospace"
                >
                  {status === 'OCUPADO' && occ?.placa ? occ.placa : p.category.toUpperCase()}
                </text>
              </g>
            );
          })}

          {/* Guía de trazado en vivo (Fila o Vialidad) */}
          {drawDraft && (
            <g pointerEvents="none">
              <line
                x1={drawDraft.x1}
                y1={drawDraft.y1}
                x2={drawDraft.x2}
                y2={drawDraft.y2}
                stroke="#38bdf8"
                strokeWidth={2.5}
                strokeDasharray="6 4"
              />
              <circle cx={drawDraft.x1} cy={drawDraft.y1} r={5} fill="#38bdf8" />
              <circle cx={drawDraft.x2} cy={drawDraft.y2} r={5} fill="#38bdf8" />
            </g>
          )}
        </g>
      </svg>
    </div>
  );
};
