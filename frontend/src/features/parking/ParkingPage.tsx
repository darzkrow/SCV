import React, { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import { useAuthStore } from '../../stores/authStore';
import { Button, Card, Badge, Modal, Input, Select } from '../../design-system';
import { VehiculoCatalogoSelector } from '../../components/visitors/VehiculoCatalogoSelector';
import {
  Car,
  Edit3,
  Eye,
  Upload,
  EyeOff,
  Lock,
  Unlock,
  Trash2,
  Grid,
  MousePointer,
  Hand,
  Square,
  Columns,
  Minus,
  ArrowRight,
  LogIn,
  LogOut,
  Download,
  RefreshCw,
  Plus,
} from 'lucide-react';
import {
  listPuestos,
  liberarPuesto,
  ocuparPuesto,
  getCroquisSede,
  saveCroquisSede,
  listSubEstacionamientos,
  createSubEstacionamiento,
  getSubEstacionamiento,
  saveSubEstacionamiento,
  deleteSubEstacionamiento,
  type SubEstacionamiento,
  type TipoSubEstacionamiento,
} from '../../api/parking';
import type { EstacionamientoItem } from '../../api/parking';
import { getVisitasActivas } from '../../api/visitors';
import { swalConfirm, swalToast } from '../../utils/swal';
import {
  createDefaultCroquis,
  type CroquisDocument,
  type CroquisPuesto,
  type CroquisElementoVial,
  type EditorTool,
  type PuestoCategoria,
  type PuestoOcupacionMap,
  type PuestoOcupacionState,
} from '../../types/croquis';
import { CroquisCanvas } from './components/CroquisCanvas';
import { PuestoFloatingPanel } from './components/PuestoFloatingPanel';
import { LiveMetricsBar, OcupacionDetailCard } from './components/OcupacionPanel';

const storageKeyCroquis = (sedeId: string, subId?: number | null) =>
  `scgv:croquis:${sedeId || 'default'}:${subId ?? 'main'}`;
const storageKeyLocalOcc = (sedeId: string) => `scgv:croquis_occ:${sedeId || 'default'}`;

function normalizeCroquisDoc(raw: any, sedeId: string): CroquisDocument {
  const base = createDefaultCroquis(sedeId);
  if (!raw || typeof raw !== 'object') return { ...base, puestos: [], vialidad: [] };
  return {
    ...base,
    ...raw,
    sedeId,
    canvas: { ...base.canvas, ...(raw.canvas || {}) },
    backgroundLayer: { ...base.backgroundLayer, ...(raw.backgroundLayer || raw.background || {}) },
    puestos: Array.isArray(raw.puestos) ? raw.puestos : [],
    vialidad: Array.isArray(raw.vialidad) ? raw.vialidad : (Array.isArray(raw.viales) ? raw.viales : []),
  };
}

export const ParkingPage: React.FC = () => {
  const { sedeActiva } = useAuthStore();
  const sedeId = sedeActiva?.id || '';

  const [subEstacionamientos, setSubEstacionamientos] = useState<SubEstacionamiento[]>([]);
  const [activeSubId, setActiveSubId] = useState<number | null>(null);
  const [showNewSubModal, setShowNewSubModal] = useState(false);
  const [newSubForm, setNewSubForm] = useState<{ nombre: string; tipo: TipoSubEstacionamiento; descripcion: string }>({
    nombre: '',
    tipo: 'SOTANO',
    descripcion: '',
  });
  const [subSaving, setSubSaving] = useState(false);

  const [mode, setMode] = useState<'operation' | 'edit'>('operation');
  const [tool, setTool] = useState<EditorTool>('select');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [croquisSyncMsg, setCroquisSyncMsg] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const skipNextSaveRef = useRef(true);

  // Documento JSON puro del croquis (anclado obligatoriamente a sedeId)
  const [doc, setDoc] = useState<CroquisDocument>(() => {
    if (sedeId) {
      try {
        const saved = localStorage.getItem(storageKeyCroquis(sedeId));
        if (saved) return JSON.parse(saved) as CroquisDocument;
      } catch { /* fallback */ }
    }
    return createDefaultCroquis(sedeId);
  });

  // Estado operativo separado del vector (sincronizado con API + offline local)
  const [backendPuestos, setBackendPuestos] = useState<EstacionamientoItem[]>([]);
  const [localOcc, setLocalOcc] = useState<PuestoOcupacionMap>(() => {
    try {
      const saved = localStorage.getItem(storageKeyLocalOcc(sedeId));
      if (saved) return JSON.parse(saved) as PuestoOcupacionMap;
    } catch { /* fallback */ }
    return {
      'A-02': {
        status: 'OCUPADO',
        placa: 'ABC-1234',
        modelo: 'Toyota Corolla Gris',
        visitante: 'Carlos Eduardo Mendoza',
        horaIngreso: new Date(Date.now() - 42 * 60 * 1000).toISOString(),
      },
      'A-04': {
        status: 'RESERVADO',
        visitante: 'Presidencia Hidroven',
      },
    };
  });

  // Configuración por defecto para nuevos puestos trazados
  const [defaultPuestoConfig, setDefaultPuestoConfig] = useState<{
    width: number;
    height: number;
    angle: number;
    category: PuestoCategoria;
    prefix: string;
    startNumber: number;
  }>({
    width: 64,
    height: 116,
    angle: 0,
    category: 'regular',
    prefix: 'A-',
    startNumber: 1,
  });

  // Modal de asignación rápida en modo operación
  const [assignTarget, setAssignTarget] = useState<CroquisPuesto | null>(null);
  const [assignForm, setAssignForm] = useState({ visita_id: '', placa: '', modelo: '', visitante: '' });
  const [visitasActivas, setVisitasActivas] = useState<any[]>([]);
  const [assignError, setAssignError] = useState<string | null>(null);

  // Recargar sub-estacionamientos y croquis al cambiar de sede
  useEffect(() => {
    if (!sedeId) return;
    let cancelled = false;
    setSelectedId(null);
    setActiveSubId(null);

    try {
      const savedOcc = localStorage.getItem(storageKeyLocalOcc(sedeId));
      setLocalOcc(savedOcc ? (JSON.parse(savedOcc) as PuestoOcupacionMap) : {});
    } catch {
      setLocalOcc({});
    }

    (async () => {
      try {
        const subs = await listSubEstacionamientos(sedeId);
        if (cancelled) return;
        setSubEstacionamientos(Array.isArray(subs) ? subs : []);
        if (Array.isArray(subs) && subs.length > 0) {
          const first = subs[0];
          setActiveSubId(first.id);
          const full = await getSubEstacionamiento(sedeId, first.id);
          if (cancelled) return;
          if (full?.documento && Array.isArray(full.documento.puestos)) {
            skipNextSaveRef.current = true;
            const norm = normalizeCroquisDoc(full.documento, sedeId);
            setDoc(norm);
            localStorage.setItem(storageKeyCroquis(sedeId, first.id), JSON.stringify(norm));
            return;
          }
        } else {
          const remote = await getCroquisSede(sedeId);
          if (cancelled) return;
          if (remote?.id) setActiveSubId(remote.id);
          if (remote?.documento && Array.isArray(remote.documento.puestos)) {
            skipNextSaveRef.current = true;
            const norm = normalizeCroquisDoc(remote.documento, sedeId);
            setDoc(norm);
            localStorage.setItem(storageKeyCroquis(sedeId, remote?.id), JSON.stringify(norm));
            return;
          }
        }
      } catch {
        /* fallback a caché local */
      }
      if (cancelled) return;
      try {
        const saved = localStorage.getItem(storageKeyCroquis(sedeId));
        setDoc(saved ? { ...(JSON.parse(saved) as CroquisDocument), sedeId } : createDefaultCroquis(sedeId));
      } catch {
        setDoc(createDefaultCroquis(sedeId));
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [sedeId]);

  const handleSelectSub = async (subId: number) => {
    if (!sedeId || subId === activeSubId) return;
    setSelectedId(null);
    setActiveSubId(subId);
    try {
      const full = await getSubEstacionamiento(sedeId, subId);
      if (full?.documento && Array.isArray(full.documento.puestos)) {
        skipNextSaveRef.current = true;
        const norm = normalizeCroquisDoc(full.documento, sedeId);
        setDoc(norm);
        localStorage.setItem(storageKeyCroquis(sedeId, subId), JSON.stringify(norm));
        return;
      }
    } catch { /* fallback */ }
    const saved = localStorage.getItem(storageKeyCroquis(sedeId, subId));
    skipNextSaveRef.current = true;
    setDoc(saved ? normalizeCroquisDoc(JSON.parse(saved), sedeId) : normalizeCroquisDoc(null, sedeId));
  };

  // Persistir croquis JSON en caché local y sincronizar con backend (debounce 700ms)
  useEffect(() => {
    if (!sedeId) return;
    try {
      localStorage.setItem(storageKeyCroquis(sedeId, activeSubId), JSON.stringify(doc));
    } catch { /* quota */ }

    if (skipNextSaveRef.current) {
      skipNextSaveRef.current = false;
      return;
    }

    const timer = setTimeout(() => {
      const req = activeSubId
        ? saveSubEstacionamiento(sedeId, activeSubId, { documento: { ...doc, sedeId } }).then(() => {})
        : saveCroquisSede(sedeId, { ...doc, sedeId }).then((res) => {
            if (res?.id && !activeSubId) {
              setActiveSubId(res.id);
              listSubEstacionamientos(sedeId).then(setSubEstacionamientos).catch(() => {});
            }
          });
      req
        .then(() => setCroquisSyncMsg(null))
        .catch((err) => {
          const msg = err?.response?.data?.error?.message;
          if (msg) setCroquisSyncMsg(msg);
        });
    }, 700);
    return () => clearTimeout(timer);
  }, [doc, sedeId, activeSubId]);

  useEffect(() => {
    try {
      localStorage.setItem(storageKeyLocalOcc(sedeId), JSON.stringify(localOcc));
    } catch { /* quota */ }
  }, [localOcc, sedeId]);

  // Cargar ocupación real del backend + visitas activas
  const fetchBackendPuestos = useCallback(async () => {
    if (!sedeActiva?.id) return;
    try {
      const [data, activas] = await Promise.all([
        listPuestos(sedeActiva.id, { estado: 'OCUPADO' }),
        getVisitasActivas(sedeActiva.id).catch(() => []),
      ]);
      setBackendPuestos(Array.isArray(data) ? data : []);
      const vList = Array.isArray(activas) ? activas : (activas as any)?.data || [];
      setVisitasActivas(vList);
    } catch (err) {
      console.error('Error cargando estacionamiento:', err);
    }
  }, [sedeActiva?.id]);

  useEffect(() => {
    fetchBackendPuestos();
  }, [fetchBackendPuestos]);

  // Combinar ocupación backend + local offline-first
  const ocupacionMap: PuestoOcupacionMap = useMemo(() => {
    const map: PuestoOcupacionMap = { ...localOcc };
    for (const bp of backendPuestos) {
      if (bp.estado === 'OCUPADO' && bp.plaza_numero) {
        map[bp.plaza_numero.toUpperCase()] = {
          status: 'OCUPADO',
          estacionamientoId: bp.id,
          placa: bp.placa,
          modelo: [bp.marca_modelo, bp.color].filter(Boolean).join(' · ') || undefined,
          visitante: bp.visitante_nombre || 'Visitante en sitio',
          horaIngreso: bp.hora_ingreso,
        };
      }
    }
    return map;
  }, [localOcc, backendPuestos]);

  // Métricas en vivo
  const totalPuestos = doc.puestos.length;
  const ocupadosCount = doc.puestos.filter((p) => (ocupacionMap[p.code]?.status || 'LIBRE') === 'OCUPADO').length;
  const libresCount = doc.puestos.filter((p) => (ocupacionMap[p.code]?.status || 'LIBRE') === 'LIBRE').length;

  // Resaltado por buscador (placa o código de puesto)
  const highlightIds = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const set = new Set<string>();
    if (!q) return set;
    for (const p of doc.puestos) {
      const occ = ocupacionMap[p.code];
      if (p.code.toLowerCase().includes(q) || (occ?.placa && occ.placa.toLowerCase().includes(q))) {
        set.add(p.id);
      }
    }
    return set;
  }, [searchQuery, doc.puestos, ocupacionMap]);

  const selectedPuesto = useMemo(
    () => doc.puestos.find((p) => p.id === selectedId) || null,
    [doc.puestos, selectedId]
  );

  // Handlers de Edición Vectorial
  const updateDoc = (updater: (prev: CroquisDocument) => CroquisDocument) => {
    setDoc((prev) => ({ ...updater(prev), updatedAt: new Date().toISOString() }));
  };

  const handleAddPuesto = (p: CroquisPuesto) => {
    updateDoc((prev) => ({ ...prev, puestos: [...prev.puestos, p] }));
  };

  const handleAddPuestosBatch = (batch: CroquisPuesto[]) => {
    updateDoc((prev) => ({ ...prev, puestos: [...prev.puestos, ...batch] }));
  };

  const handleAddVial = (v: CroquisElementoVial) => {
    updateDoc((prev) => ({ ...prev, vialidad: [...prev.vialidad, v] }));
  };

  const handleMoveElement = (id: string, x: number, y: number) => {
    updateDoc((prev) => ({
      ...prev,
      puestos: prev.puestos.map((p) => (p.id === id ? { ...p, x, y } : p)),
      vialidad: prev.vialidad.map((v) => (v.id === id ? { ...v, x, y } : v)),
    }));
  };

  const handleUpdatePuesto = (id: string, patch: Partial<CroquisPuesto>) => {
    updateDoc((prev) => ({
      ...prev,
      puestos: prev.puestos.map((p) => (p.id === id ? { ...p, ...patch } : p)),
    }));
  };

  const handleDuplicateSelected = useCallback(() => {
    if (!selectedId) return;
    const orig = doc.puestos.find((p) => p.id === selectedId);
    if (!orig) return;
    const copy: CroquisPuesto = {
      ...orig,
      id: `p-${Date.now()}-${Math.random().toString(36).slice(2, 5)}`,
      code: `${orig.code}-C`,
      x: orig.x + 20,
      y: orig.y + 20,
    };
    handleAddPuesto(copy);
    setSelectedId(copy.id);
  }, [selectedId, doc.puestos]);

  const handleDeleteSelected = useCallback(() => {
    if (!selectedId) return;
    updateDoc((prev) => ({
      ...prev,
      puestos: prev.puestos.filter((p) => p.id !== selectedId),
      vialidad: prev.vialidad.filter((v) => v.id !== selectedId),
    }));
    setSelectedId(null);
  }, [selectedId]);

  // Subida de imagen de calco (cámara o galería)
  const handleUploadBackground = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      updateDoc((prev) => ({
        ...prev,
        backgroundLayer: {
          ...prev.backgroundLayer,
          imageDataUrl: typeof reader.result === 'string' ? reader.result : null,
          fileName: file.name,
          visible: true,
        },
      }));
    };
    reader.readAsDataURL(file);
  };

  const handleExportJson = () => {
    const blob = new Blob([JSON.stringify(doc, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `croquis_${sedeActiva?.codigo || 'sede'}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  // Operación: Asignar ingreso o Liberar salida
  const handleAssignSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assignTarget || !assignForm.placa.trim()) return;
    setAssignError(null);

    if (assignForm.visita_id && sedeActiva?.id) {
      try {
        await ocuparPuesto(sedeActiva.id, {
          visita_id: assignForm.visita_id,
          placa: assignForm.placa.trim().toUpperCase(),
          zona: assignTarget.code.startsWith('B') ? 'ZONA B' : 'ZONA A',
          plaza_numero: assignTarget.code,
          marca_modelo: assignForm.modelo.trim().toUpperCase() || undefined,
        });
        await fetchBackendPuestos();
        setAssignTarget(null);
        setAssignForm({ visita_id: '', placa: '', modelo: '', visitante: '' });
        return;
      } catch (err: any) {
        setAssignError(err?.response?.data?.error?.message || 'Error asignando puesto en backend.');
        return;
      }
    }

    setLocalOcc((prev) => ({
      ...prev,
      [assignTarget.code]: {
        status: 'OCUPADO',
        placa: assignForm.placa.trim().toUpperCase(),
        modelo: assignForm.modelo.trim() || undefined,
        visitante: assignForm.visitante.trim() || 'Visitante en sitio',
        horaIngreso: new Date().toISOString(),
      },
    }));
    setAssignTarget(null);
    setAssignForm({ visita_id: '', placa: '', modelo: '', visitante: '' });
  };

  const handleReleasePuesto = async (puesto: CroquisPuesto, estado: PuestoOcupacionState) => {
    if (estado.estacionamientoId && sedeActiva?.id) {
      try {
        await liberarPuesto(sedeActiva.id, estado.estacionamientoId, 'DEVUELTO', '');
        await fetchBackendPuestos();
      } catch (err) {
        console.error('Error liberando en backend:', err);
        alert('No se pudo liberar el puesto en el servidor.');
        return;
      }
    }
    setLocalOcc((prev) => {
      const next = { ...prev };
      delete next[puesto.code];
      return next;
    });
  };

  if (!sedeActiva?.id) {
    return (
      <Card className="p-8 text-center space-y-2 border-amber-300 bg-amber-50">
        <h3 className="text-base font-bold text-amber-900">Sede / Sucursal requerida</h3>
        <p className="text-xs text-amber-800">
          No puede existir un estacionamiento ni croquis sin una sede o sucursal seleccionada. Seleccione una sede activa en la barra superior.
        </p>
      </Card>
    );
  }

  return (
    <div className="space-y-4">
      {croquisSyncMsg && (
        <div className="p-3 rounded-xl bg-amber-50 border border-amber-300 text-xs text-amber-900 font-medium">
          {croquisSyncMsg}
        </div>
      )}
      {/* Cabecera */}
      <div
        className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-5 rounded-2xl border shadow-sm"
        style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
      >
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-bold flex items-center gap-2" style={{ color: 'var(--color-text-primary)' }}>
              <Car className="w-6 h-6" style={{ color: 'var(--color-primary)' }} /> Croquis Interactivo de Estacionamiento
            </h2>
            <Badge variant="info">{sedeActiva?.codigo || 'SCGV'}</Badge>
          </div>
          <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            Editor vectorial SVG (Calco sobre foto o Dibujo Libre) y monitoreo operativo en tiempo real.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex bg-slate-100 p-1 rounded-xl text-xs font-bold">
            <button
              type="button"
              onClick={() => { setMode('operation'); setTool('select'); }}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg transition-colors ${
                mode === 'operation' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600'
              }`}
            >
              <Eye className="w-3.5 h-3.5" /> Modo Operación
            </button>
            <button
              type="button"
              onClick={() => setMode('edit')}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg transition-colors ${
                mode === 'edit' ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-600'
              }`}
            >
              <Edit3 className="w-3.5 h-3.5" /> Modo Editor / Calco
            </button>
          </div>
          <Button variant="secondary" size="sm" leftIcon={<Download className="w-4 h-4" />} onClick={handleExportJson}>
            JSON
          </Button>
          <Button variant="secondary" size="sm" leftIcon={<RefreshCw className="w-4 h-4" />} onClick={fetchBackendPuestos}>
            Sync
          </Button>
        </div>
      </div>

      {/* Selector de Sub-estacionamientos por Sede / Sucursal */}
      <div
        className="flex flex-wrap items-center justify-between gap-3 p-3.5 rounded-2xl border shadow-sm"
        style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
      >
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-bold uppercase tracking-wider mr-1" style={{ color: 'var(--color-text-tertiary)' }}>
            Sub-estacionamientos ({subEstacionamientos.length}):
          </span>
          {subEstacionamientos.map((sub) => {
            const isSel = sub.id === activeSubId;
            return (
              <div key={sub.id} className="inline-flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => handleSelectSub(sub.id)}
                  className={`px-3 py-1.5 rounded-xl text-xs font-semibold border transition-colors flex items-center gap-1.5 ${
                    isSel ? 'bg-blue-600 text-white border-blue-600 shadow-sm' : 'hover:bg-slate-100'
                  }`}
                  style={!isSel ? { borderColor: 'var(--color-border)', color: 'var(--color-text-primary)' } : undefined}
                >
                  <span>{sub.nombre}</span>
                  <span className={`text-[10px] px-1.5 py-0.5 rounded ${isSel ? 'bg-blue-500 text-white' : 'bg-slate-100 text-slate-600'}`}>
                    {sub.tipo}
                  </span>
                </button>
                {subEstacionamientos.length > 1 && (
                  <button
                    type="button"
                    title="Eliminar sub-estacionamiento"
                    onClick={async () => {
                      const ok = await swalConfirm(
                        '¿Eliminar sub-estacionamiento?',
                        `Se desactivará "${sub.nombre}" de esta sede.`,
                        'Sí, eliminar',
                        'warning'
                      );
                      if (!ok) return;
                      await deleteSubEstacionamiento(sedeId, sub.id);
                      const remaining = subEstacionamientos.filter((x) => x.id !== sub.id);
                      setSubEstacionamientos(remaining);
                      if (activeSubId === sub.id && remaining.length > 0) {
                        handleSelectSub(remaining[0].id);
                      }
                      swalToast('Sub-estacionamiento eliminado', 'success');
                    }}
                    className="p-1 text-slate-400 hover:text-red-500"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
            );
          })}
        </div>
        <Button
          variant="primary"
          size="sm"
          leftIcon={<Plus className="w-4 h-4" />}
          onClick={() => setShowNewSubModal(true)}
        >
          Nuevo Sub-estacionamiento
        </Button>
      </div>

      {/* Barra de métricas en vivo + buscador */}
      <LiveMetricsBar
        total={totalPuestos}
        libres={libresCount}
        ocupados={ocupadosCount}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
      />

      {/* Barra de Herramientas del Editor (Modo Calco + Trazado Vectorial) */}
      {mode === 'edit' && (
        <Card className="p-3 space-y-3 bg-slate-50 border-slate-200">
          <div className="flex flex-wrap items-center gap-1.5">
            {[
              { id: 'select', label: 'Seleccionar', icon: <MousePointer className="w-3.5 h-3.5" /> },
              { id: 'pan', label: 'Mover', icon: <Hand className="w-3.5 h-3.5" /> },
              { id: 'puesto', label: 'Puesto', icon: <Square className="w-3.5 h-3.5" /> },
              { id: 'fila', label: 'Fila en Lote', icon: <Columns className="w-3.5 h-3.5" /> },
              { id: 'muro', label: 'Muro', icon: <Minus className="w-3.5 h-3.5" /> },
              { id: 'isla', label: 'Isla', icon: <Square className="w-3.5 h-3.5" /> },
              { id: 'entrada', label: 'Entrada', icon: <LogIn className="w-3.5 h-3.5" /> },
              { id: 'salida', label: 'Salida', icon: <LogOut className="w-3.5 h-3.5" /> },
              { id: 'flecha', label: 'Sentido', icon: <ArrowRight className="w-3.5 h-3.5" /> },
            ].map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setTool(item.id as EditorTool)}
                className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-semibold border transition-colors ${
                  tool === item.id
                    ? 'bg-blue-600 text-white border-blue-600 shadow-sm'
                    : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-100'
                }`}
              >
                {item.icon}
                {item.label}
              </button>
            ))}

            <div className="h-5 w-px bg-slate-300 mx-1" />

            {/* Snap to Grid */}
            <button
              type="button"
              onClick={() =>
                updateDoc((prev) => ({
                  ...prev,
                  canvas: { ...prev.canvas, snapToGrid: !prev.canvas.snapToGrid, showGrid: !prev.canvas.snapToGrid },
                }))
              }
              className={`flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold border ${
                doc.canvas.snapToGrid ? 'bg-emerald-600 text-white border-emerald-600' : 'bg-white text-slate-600 border-slate-200'
              }`}
            >
              <Grid className="w-3.5 h-3.5" /> Cuadrícula
            </button>

            {/* Calco sobre Imagen */}
            <input
              ref={fileInputRef}
              type="file"
              accept="image/*"
              capture="environment"
              onChange={handleUploadBackground}
              className="hidden"
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-white border border-slate-200 hover:bg-slate-100 text-slate-700"
            >
              <Upload className="w-3.5 h-3.5" /> Subir Plano / Foto
            </button>

            {doc.backgroundLayer.imageDataUrl && (
              <>
                <div className="flex items-center gap-1.5 bg-white px-2.5 py-1 rounded-lg border border-slate-200 text-xs">
                  <span className="text-slate-500">Opacidad:</span>
                  <input
                    type="range"
                    min={0.1}
                    max={1}
                    step={0.05}
                    value={doc.backgroundLayer.opacity}
                    onChange={(e) =>
                      updateDoc((prev) => ({
                        ...prev,
                        backgroundLayer: { ...prev.backgroundLayer, opacity: Number(e.target.value) },
                      }))
                    }
                    className="w-20"
                  />
                  <span className="font-mono w-8">{Math.round(doc.backgroundLayer.opacity * 100)}%</span>
                </div>
                <button
                  type="button"
                  onClick={() =>
                    updateDoc((prev) => ({
                      ...prev,
                      backgroundLayer: { ...prev.backgroundLayer, visible: !prev.backgroundLayer.visible },
                    }))
                  }
                  className="p-1.5 rounded-lg bg-white border border-slate-200 text-slate-600 hover:bg-slate-100"
                  title="Ocultar / Mostrar foto base"
                >
                  {doc.backgroundLayer.visible ? <Eye className="w-3.5 h-3.5" /> : <EyeOff className="w-3.5 h-3.5" />}
                </button>
                <button
                  type="button"
                  onClick={() =>
                    updateDoc((prev) => ({
                      ...prev,
                      backgroundLayer: { ...prev.backgroundLayer, locked: !prev.backgroundLayer.locked },
                    }))
                  }
                  className="p-1.5 rounded-lg bg-white border border-slate-200 text-slate-600 hover:bg-slate-100"
                  title="Bloquear capa"
                >
                  {doc.backgroundLayer.locked ? <Lock className="w-3.5 h-3.5 text-amber-600" /> : <Unlock className="w-3.5 h-3.5" />}
                </button>
                <button
                  type="button"
                  onClick={() =>
                    updateDoc((prev) => ({
                      ...prev,
                      backgroundLayer: { ...prev.backgroundLayer, imageDataUrl: null, fileName: undefined },
                    }))
                  }
                  className="p-1.5 rounded-lg bg-red-50 border border-red-200 text-red-600 hover:bg-red-100"
                  title="Eliminar foto base (dejar solo vectores)"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </>
            )}
          </div>

          {/* Configuración rápida para herramientas Puesto / Fila */}
          {(tool === 'puesto' || tool === 'fila') && (
            <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-slate-200 text-xs">
              <span className="font-semibold text-slate-600">Nuevo puesto:</span>
              <label className="flex items-center gap-1">
                Prefijo:
                <input
                  type="text"
                  value={defaultPuestoConfig.prefix}
                  onChange={(e) => setDefaultPuestoConfig((c) => ({ ...c, prefix: e.target.value.toUpperCase() }))}
                  className="w-16 px-2 py-1 border border-slate-300 rounded font-mono bg-white"
                />
              </label>
              <label className="flex items-center gap-1">
                Ángulo:
                <select
                  value={defaultPuestoConfig.angle}
                  onChange={(e) => setDefaultPuestoConfig((c) => ({ ...c, angle: Number(e.target.value) }))}
                  className="px-2 py-1 border border-slate-300 rounded bg-white"
                >
                  <option value={0}>0° (Vertical)</option>
                  <option value={45}>45° (Espiga)</option>
                  <option value={-45}>-45° (Espiga Inv.)</option>
                  <option value={90}>90° (Paralelo)</option>
                </select>
              </label>
              <label className="flex items-center gap-1">
                Categoría:
                <select
                  value={defaultPuestoConfig.category}
                  onChange={(e) => setDefaultPuestoConfig((c) => ({ ...c, category: e.target.value as PuestoCategoria }))}
                  className="px-2 py-1 border border-slate-300 rounded bg-white"
                >
                  <option value="regular">Regular</option>
                  <option value="vip">VIP</option>
                  <option value="discapacitados">Discapacitados</option>
                  <option value="moto">Moto</option>
                  <option value="carga">Carga</option>
                </select>
              </label>
            </div>
          )}
        </Card>
      )}

      {/* Área Principal: Lienzo SVG + Panel Contextual (Edición u Operación) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
        <div className={selectedPuesto ? 'lg:col-span-8' : 'lg:col-span-12'}>
          <CroquisCanvas
            doc={doc}
            mode={mode}
            tool={tool}
            ocupacion={ocupacionMap}
            selectedId={selectedId}
            highlightIds={highlightIds}
            defaultPuestoConfig={defaultPuestoConfig}
            onSelectElement={setSelectedId}
            onAddPuesto={handleAddPuesto}
            onAddPuestosBatch={handleAddPuestosBatch}
            onAddVial={handleAddVial}
            onMoveElement={handleMoveElement}
            onDuplicateSelected={handleDuplicateSelected}
            onDeleteSelected={handleDeleteSelected}
          />
        </div>

        {selectedPuesto && (
          <div className="lg:col-span-4">
            {mode === 'edit' ? (
              <PuestoFloatingPanel
                puesto={selectedPuesto}
                onChange={(patch) => handleUpdatePuesto(selectedPuesto.id, patch)}
                onDuplicate={handleDuplicateSelected}
                onDelete={handleDeleteSelected}
                onClose={() => setSelectedId(null)}
              />
            ) : (
              <OcupacionDetailCard
                puesto={selectedPuesto}
                estado={ocupacionMap[selectedPuesto.code]}
                onAssign={(p) => {
                  setAssignTarget(p);
                  setAssignError(null);
                  setAssignForm({ visita_id: '', placa: '', modelo: '', visitante: '' });
                }}
                onRelease={handleReleasePuesto}
              />
            )}
          </div>
        )}
      </div>

      {/* Modal de Asignación Rápida de Vehículo */}
      {assignTarget && (
        <Modal
          isOpen={true}
          onClose={() => setAssignTarget(null)}
          title={`Asignar Vehículo — Puesto ${assignTarget.code}`}
        >
          <form onSubmit={handleAssignSubmit} className="space-y-4">
            {assignError && (
              <div className="p-2.5 text-xs bg-red-50 text-red-700 border border-red-200 rounded-lg">
                {assignError}
              </div>
            )}
            <Select
              label="Vincular a Visita Activa (Opcional — persiste en servidor)"
              value={assignForm.visita_id}
              onChange={(val) => {
                const vis = visitasActivas.find((v) => v.id === val);
                setAssignForm((f) => ({
                  ...f,
                  visita_id: val,
                  visitante: vis ? vis.visitante_nombre : f.visitante,
                }));
              }}
              options={[
                { value: '', label: '-- Registro local rápido (sin vincular visita) --' },
                ...visitasActivas.map((v) => ({
                  value: v.id,
                  label: `${v.codigo_visita} · ${v.visitante_nombre} (${v.carnet_numero || 'Sin carnet'})`,
                })),
              ]}
            />
            <Input
              label="Placa del Vehículo"
              placeholder="Ej. ABC-1234"
              value={assignForm.placa}
              onChange={(e) => setAssignForm((f) => ({ ...f, placa: e.target.value.toUpperCase() }))}
              required
            />
            <div className="p-3 rounded-xl border border-slate-200 bg-slate-50/70 space-y-2">
              <VehiculoCatalogoSelector
                sedeId={sedeId}
                value={assignForm.modelo}
                onChange={(val) => setAssignForm((f) => ({ ...f, modelo: val }))}
              />
              {assignForm.modelo && (
                <p className="text-xs text-slate-500">
                  Seleccionado: <strong className="text-slate-700">{assignForm.modelo}</strong>
                </p>
              )}
            </div>
            <Input
              label="Conductor / Visitante"
              placeholder="Ej. Carlos Mendoza"
              value={assignForm.visitante}
              onChange={(e) => setAssignForm((f) => ({ ...f, visitante: e.target.value }))}
            />
            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="secondary" onClick={() => setAssignTarget(null)}>
                Cancelar
              </Button>
              <Button type="submit" variant="primary">
                Confirmar Ingreso
              </Button>
            </div>
          </form>
        </Modal>
      )}

      {/* Modal Crear Sub-estacionamiento */}
      <Modal
        isOpen={showNewSubModal}
        onClose={() => setShowNewSubModal(false)}
        title={`Nuevo Sub-estacionamiento (${sedeActiva?.nombre || 'Sede'})`}
        size="md"
      >
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            if (!sedeId || !newSubForm.nombre.trim()) return;
            setSubSaving(true);
            try {
              const created = await createSubEstacionamiento(sedeId, {
                nombre: newSubForm.nombre.trim(),
                tipo: newSubForm.tipo,
                descripcion: newSubForm.descripcion.trim(),
              });
              setSubEstacionamientos((prev) => [...prev, created]);
              setNewSubForm({ nombre: '', tipo: 'SOTANO', descripcion: '' });
              setShowNewSubModal(false);
              await handleSelectSub(created.id);
            } catch (err: any) {
              console.error('Error creando sub-estacionamiento:', err);
              const detail =
                err?.response?.data?.error?.message ||
                (typeof err?.response?.data?.error === 'string' ? err.response.data.error : '');
              alert(detail || 'No se pudo crear el sub-estacionamiento.');
            } finally {
              setSubSaving(false);
            }
          }}
          className="space-y-4"
        >
          <Input
            label="Nombre del Área / Sub-estacionamiento"
            placeholder="Ej. Sótano 2, Patio del Frente, Anexo Norte"
            value={newSubForm.nombre}
            onChange={(e) => setNewSubForm((f) => ({ ...f, nombre: e.target.value }))}
            required
          />
          <Select
            label="Tipo de Área"
            value={newSubForm.tipo}
            onChange={(val) => setNewSubForm((f) => ({ ...f, tipo: val as TipoSubEstacionamiento }))}
            options={[
              { value: 'SOTANO', label: 'Sótano' },
              { value: 'PATIO', label: 'Patio / Exterior' },
              { value: 'EDIFICIO', label: 'Edificio / Torre' },
              { value: 'ANEXO', label: 'Anexo' },
              { value: 'OTRO', label: 'Otro' },
            ]}
          />
          <Input
            label="Descripción (Opcional)"
            placeholder="Ej. Acceso por portón lateral"
            value={newSubForm.descripcion}
            onChange={(e) => setNewSubForm((f) => ({ ...f, descripcion: e.target.value }))}
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setShowNewSubModal(false)}>
              Cancelar
            </Button>
            <Button type="submit" variant="primary" isLoading={subSaving}>
              Crear Sub-estacionamiento
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};

export default ParkingPage;
