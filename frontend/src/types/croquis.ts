// ==============================================================================
// Esquema JSON Persistible y Tipos del Croquis Interactivo de Estacionamiento
// Separación estricta: Geometría (CroquisDocument) vs Estado Operativo (PuestoOcupacionMap)
// ==============================================================================

export type PuestoCategoria = 'regular' | 'vip' | 'discapacitados' | 'moto' | 'carga';

export type PuestoEstadoOperativo = 'LIBRE' | 'OCUPADO' | 'RESERVADO' | 'MANTENIMIENTO';

export type ElementoVialTipo = 'muro' | 'isla' | 'entrada' | 'salida' | 'flecha';

export type EditorTool =
  | 'select'
  | 'pan'
  | 'puesto'
  | 'fila'
  | 'muro'
  | 'isla'
  | 'entrada'
  | 'salida'
  | 'flecha';

export interface CroquisCanvasConfig {
  width: number;
  height: number;
  gridSize: number;
  snapToGrid: boolean;
  showGrid: boolean;
}

export interface CroquisBackgroundLayer {
  imageDataUrl: string | null; // Base64/DataURL de foto o plano de referencia (nunca SVG estático)
  fileName?: string;
  opacity: number; // 0.10 a 1.00
  visible: boolean;
  locked: boolean;
  scale: number;
  offsetX: number;
  offsetY: number;
}

export interface CroquisPuesto {
  id: string;
  code: string; // Ej: "A-01", "VIP-02", "MOTO-05"
  category: PuestoCategoria;
  /** Coordenada X del centroide en el lienzo SVG */
  x: number;
  /** Coordenada Y del centroide en el lienzo SVG */
  y: number;
  width: number;
  height: number;
  /** Ángulo de rotación en grados sobre su centroide (0°, 45°, -45°, 90°, etc.) */
  angle: number;
  zona?: string;
}

export interface CroquisElementoVial {
  id: string;
  type: ElementoVialTipo;
  /** Coordenada X del centroide */
  x: number;
  /** Coordenada Y del centroide */
  y: number;
  width: number;
  height: number;
  angle: number;
  label?: string;
}

/**
 * Documento JSON puro y persistible (PostgreSQL JSONB / SQLite TEXT / IndexedDB).
 */
export interface CroquisDocument {
  version: '1.0';
  sedeId: string;
  nombre: string;
  canvas: CroquisCanvasConfig;
  backgroundLayer: CroquisBackgroundLayer;
  puestos: CroquisPuesto[];
  vialidad: CroquisElementoVial[];
  updatedAt: string;
}

/**
 * Estado operativo en tiempo real ("Qué y Cuándo"), separado de la geometría vectorial.
 * La clave del mapa es el `code` (ej. "A-01") o `id` del puesto.
 */
export interface PuestoOcupacionState {
  status: PuestoEstadoOperativo;
  estacionamientoId?: string;
  placa?: string;
  modelo?: string;
  color?: string;
  visitante?: string;
  horaIngreso?: string; // ISO 8601 para calcular contador HH:MM:SS en vivo
  observaciones?: string;
}

export type PuestoOcupacionMap = Record<string, PuestoOcupacionState>;

export function createDefaultCroquis(sedeId: string): CroquisDocument {
  const now = new Date().toISOString();
  return {
    version: '1.0',
    sedeId,
    nombre: 'Planta Garita Principal',
    canvas: {
      width: 1200,
      height: 760,
      gridSize: 20,
      snapToGrid: true,
      showGrid: true,
    },
    backgroundLayer: {
      imageDataUrl: null,
      opacity: 0.45,
      visible: true,
      locked: false,
      scale: 1,
      offsetX: 0,
      offsetY: 0,
    },
    vialidad: [
      { id: 'v-muro-top', type: 'muro', x: 600, y: 20, width: 1120, height: 16, angle: 0, label: 'Límite Norte' },
      { id: 'v-entrada', type: 'entrada', x: 110, y: 380, width: 110, height: 50, angle: 0, label: 'ENTRADA' },
      { id: 'v-salida', type: 'salida', x: 1090, y: 380, width: 110, height: 50, angle: 0, label: 'SALIDA' },
      { id: 'v-flecha-1', type: 'flecha', x: 420, y: 380, width: 90, height: 32, angle: 0, label: 'CIRCULACIÓN' },
      { id: 'v-flecha-2', type: 'flecha', x: 760, y: 380, width: 90, height: 32, angle: 0, label: 'CIRCULACIÓN' },
      { id: 'v-isla-1', type: 'isla', x: 590, y: 380, width: 160, height: 36, angle: 0, label: 'ISLA CENTRAL' },
    ],
    puestos: [
      // Fila A (90° batería superior)
      { id: 'p-a01', code: 'A-01', category: 'regular', x: 220, y: 150, width: 64, height: 116, angle: 0, zona: 'ZONA_A' },
      { id: 'p-a02', code: 'A-02', category: 'regular', x: 300, y: 150, width: 64, height: 116, angle: 0, zona: 'ZONA_A' },
      { id: 'p-a03', code: 'A-03', category: 'regular', x: 380, y: 150, width: 64, height: 116, angle: 0, zona: 'ZONA_A' },
      { id: 'p-a04', code: 'A-04', category: 'vip', x: 460, y: 150, width: 64, height: 116, angle: 0, zona: 'VIP' },
      { id: 'p-a05', code: 'A-05', category: 'vip', x: 540, y: 150, width: 64, height: 116, angle: 0, zona: 'VIP' },
      { id: 'p-a06', code: 'A-06', category: 'discapacitados', x: 630, y: 150, width: 78, height: 116, angle: 0, zona: 'ZONA_A' },
      // Fila B (45° espiga / diagonal inferior)
      { id: 'p-b01', code: 'B-01', category: 'regular', x: 240, y: 580, width: 62, height: 116, angle: -45, zona: 'ZONA_B' },
      { id: 'p-b02', code: 'B-02', category: 'regular', x: 340, y: 580, width: 62, height: 116, angle: -45, zona: 'ZONA_B' },
      { id: 'p-b03', code: 'B-03', category: 'regular', x: 440, y: 580, width: 62, height: 116, angle: -45, zona: 'ZONA_B' },
      { id: 'p-b04', code: 'B-04', category: 'carga', x: 560, y: 580, width: 76, height: 130, angle: 0, zona: 'ZONA_B' },
      { id: 'p-m01', code: 'MOTO-01', category: 'moto', x: 740, y: 580, width: 42, height: 84, angle: 0, zona: 'ZONA_B' },
      { id: 'p-m02', code: 'MOTO-02', category: 'moto', x: 800, y: 580, width: 42, height: 84, angle: 0, zona: 'ZONA_B' },
    ],
    updatedAt: now,
  };
}
