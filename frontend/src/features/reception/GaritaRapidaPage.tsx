import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useAuthStore } from '../../stores/authStore';
import { Button, Card, Badge, Input, Modal } from '../../design-system';
import WebcamCapture from '../../components/camera/WebcamCapture';
import { VehiculoCatalogoSelector } from '../../components/visitors/VehiculoCatalogoSelector';
import { EmpresaAutocomplete } from '../../components/visitors/EmpresaAutocomplete';
import { HelpTooltip } from '../../components/help/HelpTooltip';
import { PaginationBar, useClientPagination } from '../../components/ui/PaginationBar';
import type { VehiculoCatalogoResponse } from '../../api/visitors';
import {
  Zap,
  Wifi,
  WifiOff,
  RefreshCw,
  CheckCircle,
  AlertTriangle,
  ShieldAlert,
  Car,
  UserPlus,
  LogOut,
  CreditCard,
  Laptop,
  Search,
  Camera,
  Upload,
  X,
} from 'lucide-react';
import {
  getGaritaBundle,
  lookupSeedNacional,
  type GaritaCarnet,
  type GaritaPreRegistro,
  type GaritaSedeUnidad,
  type GaritaVisitaActiva,
  type SeedNacionalRecord,
} from '../../api/garita';
import {
  deleteStoreItem,
  enqueueOutboxEvent,
  flushOutbox,
  loadLocalBundle,
  putStoreItem,
  saveGaritaBundle,
  type OutboxQueueItem,
} from '../../services/garitaDb';

function normalizeCedula(raw: string): string {
  const clean = raw.trim().toUpperCase().replace(/\s+/g, '');
  if (!clean) return '';
  if (/^[VEJGP]-\d+/.test(clean)) return clean;
  const digits = clean.replace(/\D/g, '');
  return digits ? `V-${digits}` : clean;
}

export const GaritaRapidaPage: React.FC = () => {
  const { sedeActiva } = useAuthStore();
  const sedeId = sedeActiva?.id || '';

  const scanInputRef = useRef<HTMLInputElement>(null);
  const [scanValue, setScanValue] = useState('');
  const [online, setOnline] = useState<boolean>(navigator.onLine);
  const [syncing, setSyncing] = useState(false);

  // Estado local (IndexedDB)
  const [preRegistros, setPreRegistros] = useState<GaritaPreRegistro[]>([]);
  const [visitasActivas, setVisitasActivas] = useState<GaritaVisitaActiva[]>([]);
  const [carnets, setCarnets] = useState<GaritaCarnet[]>([]);
  const [unidades, setUnidades] = useState<GaritaSedeUnidad[]>([]);
  const [departamentos, setDepartamentos] = useState<Array<{ id: string; sede_id: string; nombre: string }>>([]);
  const [seedLocal, setSeedLocal] = useState<SeedNacionalRecord[]>([]);
  const [outbox, setOutbox] = useState<OutboxQueueItem[]>([]);
  const [vehiculosCatalogo, setVehiculosCatalogo] = useState<VehiculoCatalogoResponse | null>(() => {
    try {
      const cached = localStorage.getItem('scgv_vehiculos_catalogo');
      return cached ? JSON.parse(cached) : null;
    } catch {
      return null;
    }
  });

  // Estado de operación 10s / 3-5s
  const [mode, setMode] = useState<'IDLE' | 'ENTRADA' | 'SALIDA'>('IDLE');
  const [semaforo, setSemaforo] = useState<'VERDE' | 'AMARILLO' | 'ROJO' | null>(null);
  const [mensajeEstado, setMensajeEstado] = useState('');

  // Campos de Entrada
  const [cedula, setCedula] = useState('');
  const [nombreCompleto, setNombreCompleto] = useState('');
  const [selectedUnidadId, setSelectedUnidadId] = useState('');
  const [selectedDeptoId, setSelectedDeptoId] = useState('');
  const [anfitrionNombre, setAnfitrionNombre] = useState('');
  const [motivo, setMotivo] = useState<'EMPRESA' | 'PERSONAL' | 'MEDICA' | 'EX_TRABAJADOR' | 'JUBILADO'>('PERSONAL');
  const [matchedPreRegistroId, setMatchedPreRegistroId] = useState<string | null>(null);
  const [empresas, setEmpresas] = useState<Array<{ id: string; nombre: string; rif?: string }>>(() => {
    try {
      const cached = localStorage.getItem('scgv_empresas_garita');
      return cached ? JSON.parse(cached) : [];
    } catch {
      return [];
    }
  });
  const [empresaId, setEmpresaId] = useState('');
  const [empresaNombre, setEmpresaNombre] = useState('');
  const [familiarEmpleado, setFamiliarEmpleado] = useState('');
  const [parentesco, setParentesco] = useState('');
  const [selectedCarnetId, setSelectedCarnetId] = useState('');
  const [placaVehiculo, setPlacaVehiculo] = useState('');
  const [marcaModeloVehiculo, setMarcaModeloVehiculo] = useState('');
  const [colorVehiculo, setColorVehiculo] = useState('');
  const [rolVehiculo, setRolVehiculo] = useState<'N/A' | 'CONDUCTOR' | 'ACOMPANANTE'>('N/A');
  const [grupoVehiculoId, setGrupoVehiculoId] = useState<string | null>(null);
  const [equiposActivos, setEquiposActivos] = useState(false);
  const [equiposTexto, setEquiposTexto] = useState('');
  const [showFotoCapture, setShowFotoCapture] = useState(false);
  const [fotoPreview, setFotoPreview] = useState<string | null>(null);
  const [fotoBase64, setFotoBase64] = useState<string | null>(null);
  const [isCierreJornadaOpen, setIsCierreJornadaOpen] = useState(false);
  const [cierreIds, setCierreIds] = useState<string[]>([]);
  const [origenEntrada, setOrigenEntrada] = useState<'PREREGISTRO' | 'CONTINGENCIA'>('CONTINGENCIA');

  // Campos de Salida (3-5s)
  const [salidaTargets, setSalidaTargets] = useState<GaritaVisitaActiva[]>([]);
  const [selectedSalidaIds, setSelectedSalidaIds] = useState<string[]>([]);
  const [toast, setToast] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const preRegPagination = useClientPagination(preRegistros, 8);
  const activasPagination = useClientPagination(visitasActivas, 8);

  const notify = (type: 'ok' | 'err', text: string) => {
    setToast({ type, text });
    setTimeout(() => setToast(null), 3500);
  };

  const refreshLocalState = useCallback(async () => {
    try {
      const local = await loadLocalBundle();
      setPreRegistros(local.pre_registros);
      setVisitasActivas(local.visitas_activas);
      setCarnets(local.carnets);
      setUnidades(local.sede_unidades);
      setDepartamentos(local.departamentos);
      setSeedLocal(local.seed_local);
      setOutbox(local.outbox.filter((o) => o.sede_id === sedeId));
      if (local.departamentos.length > 0 && !selectedDeptoId) {
        setSelectedDeptoId(local.departamentos[0].id);
      }
      if (local.sede_unidades.length > 0 && !selectedUnidadId) {
        setSelectedUnidadId(local.sede_unidades[0].id);
      }
    } catch {
      // Fallback silencioso si IndexedDB no está disponible en tests
    }
  }, [sedeId, selectedDeptoId, selectedUnidadId]);

  const syncNow = useCallback(async () => {
    if (!sedeId || !navigator.onLine) return;
    setSyncing(true);
    try {
      const { synced, conflicts } = await flushOutbox(sedeId);
      const bundle = await getGaritaBundle(sedeId);
      if (bundle.empresas) {
        setEmpresas(bundle.empresas);
        try {
          localStorage.setItem('scgv_empresas_garita', JSON.stringify(bundle.empresas));
        } catch {
          // ignore
        }
      }
      if (bundle.vehiculos_catalogo) {
        setVehiculosCatalogo(bundle.vehiculos_catalogo);
        try {
          localStorage.setItem('scgv_vehiculos_catalogo', JSON.stringify(bundle.vehiculos_catalogo));
        } catch {
          // ignore storage quota
        }
      }
      await saveGaritaBundle(bundle);
      await refreshLocalState();
      if (synced > 0 || conflicts > 0) {
        notify('ok', `Sincronizados: ${synced}${conflicts ? ` · Conflictos: ${conflicts}` : ''}`);
      }
    } catch {
      await refreshLocalState();
    } finally {
      setSyncing(false);
    }
  }, [sedeId, refreshLocalState]);

  useEffect(() => {
    refreshLocalState();
    if (navigator.onLine && sedeId) {
      syncNow();
    }
    const onOnline = () => {
      setOnline(true);
      syncNow();
    };
    const onOffline = () => setOnline(false);
    window.addEventListener('online', onOnline);
    window.addEventListener('offline', onOffline);
    return () => {
      window.removeEventListener('online', onOnline);
      window.removeEventListener('offline', onOffline);
    };
  }, [sedeId, syncNow, refreshLocalState]);

  useEffect(() => {
    scanInputRef.current?.focus();
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'F2') {
        e.preventDefault();
        setMode('IDLE');
        setScanValue('');
        scanInputRef.current?.focus();
      } else if (e.key === 'F4') {
        e.preventDefault();
        setMode('SALIDA');
        scanInputRef.current?.focus();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  const resetFormToIdle = () => {
    setMode('IDLE');
    setSemaforo(null);
    setMensajeEstado('');
    setScanValue('');
    setCedula('');
    setNombreCompleto('');
    setSelectedCarnetId('');
    setPlacaVehiculo('');
    setMarcaModeloVehiculo('');
    setColorVehiculo('');
    setRolVehiculo('N/A');
    setGrupoVehiculoId(null);
    setEquiposActivos(false);
    setEquiposTexto('');
    setShowFotoCapture(false);
    setFotoPreview(null);
    setFotoBase64(null);
    setMatchedPreRegistroId(null);
    setEmpresaId('');
    setEmpresaNombre('');
    setFamiliarEmpleado('');
    setParentesco('');
    setSalidaTargets([]);
    setSelectedSalidaIds([]);
    setTimeout(() => scanInputRef.current?.focus(), 50);
  };

  const handleOmnicanalLookup = async (e?: React.FormEvent, overrideQuery?: string) => {
    if (e) e.preventDefault();
    const q = (overrideQuery ?? scanValue).trim();
    if (!q) return;
    const upper = q.toUpperCase().replace(/^CARNET:/, '').trim();
    const normCed = normalizeCedula(q);

    // 1. Verificar si corresponde a una SALIDA (por carnet, placa, código o visita activa)
    const matchByCarnetOrPlaca = visitasActivas.filter(
      (v) =>
        (v.carnet_numero && v.carnet_numero.toUpperCase() === upper) ||
        (v.placa_vehiculo && v.placa_vehiculo.toUpperCase() === upper) ||
        v.codigo_visita.toUpperCase() === upper ||
        v.cedula.toUpperCase() === normCed
    );

    if (matchByCarnetOrPlaca.length > 0) {
      const first = matchByCarnetOrPlaca[0];
      let grupo = matchByCarnetOrPlaca;
      if (first.grupo_vehiculo_id) {
        grupo = visitasActivas.filter((v) => v.grupo_vehiculo_id === first.grupo_vehiculo_id);
      }
      setSalidaTargets(grupo);
      setSelectedSalidaIds(grupo.map((g) => g.id));
      setMode('SALIDA');
      setSemaforo('ROJO');
      setMensajeEstado(
        grupo.length > 1
          ? `Vehículo con ${grupo.length} ocupantes activos (${first.placa_vehiculo}). Confirme salida grupal.`
          : `Visita activa detectada (${first.nombre_completo}). Listo para salida rápida.`
      );
      return;
    }

    // 2. Cascada de ENTRADA: Buscar Pre-registro en IndexedDB (Verde)
    const pre = preRegistros.find(
      (p) => p.cedula.toUpperCase() === normCed || p.codigo_visita.toUpperCase() === upper
    );
    if (pre) {
      setMode('ENTRADA');
      setSemaforo('VERDE');
      setOrigenEntrada('PREREGISTRO');
      setMatchedPreRegistroId(pre.id);
      setCedula(pre.cedula);
      setNombreCompleto(pre.nombre_completo);
      setSelectedDeptoId(pre.departamento_id);
      if (pre.sede_unidad_id) setSelectedUnidadId(pre.sede_unidad_id);
      setAnfitrionNombre(pre.anfitrion_nombre);
      setPlacaVehiculo(pre.placa_vehiculo || '');
      setRolVehiculo(pre.placa_vehiculo ? 'CONDUCTOR' : 'N/A');
      setMensajeEstado('Visitante con cita pre-registrada. Listo para ingresar.');
      return;
    }

    // 3. Contingencia (Amarillo): Seed Nacional LAN -> Fallback IndexedDB local
    setMode('ENTRADA');
    setSemaforo('AMARILLO');
    setOrigenEntrada('CONTINGENCIA');
    setCedula(normCed);

    const localSeed = seedLocal.find((s) => s.cedula.toUpperCase() === normCed);
    if (localSeed) {
      setNombreCompleto(localSeed.nombre_completo);
      setMensajeEstado('Visitante sin cita previa — Datos completados automáticamente.');
      return;
    }

    if (navigator.onLine && sedeId) {
      setNombreCompleto('');
      setMensajeEstado('Visitante sin cita previa — Buscando datos...');
      lookupSeedNacional(sedeId, normCed)
        .then((res) => {
          setNombreCompleto((prev) => (prev.trim() ? prev : res.data.nombre_completo));
          setMensajeEstado('Visitante sin cita previa — Datos completados automáticamente.');
        })
        .catch(() => {
          setMensajeEstado('Visitante sin cita previa — Ingrese el nombre completo manualmente.');
        });
      return;
    }

    setNombreCompleto('');
    setMensajeEstado('Visitante sin cita previa — Ingrese el nombre completo manualmente.');
  };

  const blobToDataUrl = (blob: Blob): Promise<string> =>
    new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onloadend = () => resolve(String(reader.result || ''));
      reader.onerror = reject;
      reader.readAsDataURL(blob);
    });

  const handleConfirmEntrada = async (keepVehicleForCompanion = false) => {
    if (!sedeId || !cedula || !nombreCompleto.trim()) {
      notify('err', 'Cédula y nombre completo son obligatorios.');
      return;
    }
    const carnetObj = carnets.find((c) => c.id === selectedCarnetId);
    const visitaId = crypto.randomUUID();
    const gId = placaVehiculo.trim() ? grupoVehiculoId || crypto.randomUUID() : null;
    const equipos = equiposActivos && equiposTexto.trim()
      ? equiposTexto.split(',').map((s) => s.trim()).filter(Boolean)
      : [];

    const rolVehiculoFinal: 'N/A' | 'CONDUCTOR' | 'ACOMPANANTE' = placaVehiculo.trim()
      ? (rolVehiculo === 'N/A' ? 'CONDUCTOR' : rolVehiculo)
      : 'N/A';

    const payload = {
      visita_id: visitaId,
      pre_registro_id: matchedPreRegistroId || null,
      cedula,
      nombre_completo: nombreCompleto.trim().toUpperCase(),
      departamento_id: selectedDeptoId,
      sede_unidad_id: selectedUnidadId || null,
      anfitrion_nombre: anfitrionNombre || 'Oficina Receptora',
      motivo_categoria: motivo,
      empresa_id: motivo === 'EMPRESA' && empresaId && empresaId !== '__CUSTOM__' ? empresaId : null,
      empresa_procedencia: motivo === 'EMPRESA' ? empresaNombre.trim() : '',
      familiar_de_empleado: motivo === 'MEDICA' ? familiarEmpleado.trim() : '',
      parentesco: motivo === 'MEDICA' ? parentesco.trim() : '',
      origen: origenEntrada,
      carnet_id: carnetObj?.id || null,
      carnet_numero: carnetObj?.numero || null,
      placa_vehiculo: placaVehiculo.trim().toUpperCase(),
      vehiculo_marca_modelo: marcaModeloVehiculo.trim().toUpperCase(),
      vehiculo_color: colorVehiculo.trim().toUpperCase(),
      rol_vehiculo: rolVehiculoFinal,
      grupo_vehiculo_id: gId,
      equipos_declarados: equipos,
      ...(fotoBase64 ? { foto_base64: fotoBase64 } : {}),
    };

    const nuevaActiva: GaritaVisitaActiva = {
      id: visitaId,
      codigo_visita: `OFF-${visitaId.slice(0, 6).toUpperCase()}`,
      visitante_id: visitaId,
      cedula,
      nombre_completo: payload.nombre_completo,
      sede_id: sedeId,
      departamento_nombre: departamentos.find((d) => d.id === selectedDeptoId)?.nombre || '',
      sede_unidad_id: selectedUnidadId || null,
      carnet_id: carnetObj?.id || null,
      carnet_numero: carnetObj?.numero || null,
      placa_vehiculo: payload.placa_vehiculo,
      vehiculo_marca_modelo: payload.vehiculo_marca_modelo,
      vehiculo_color: payload.vehiculo_color,
      rol_vehiculo: rolVehiculoFinal,
      grupo_vehiculo_id: gId,
      equipos_declarados: equipos,
      hora_entrada: new Date().toISOString(),
    };

    // Actualización optimista inmediata en UI (<5ms) para máxima fluidez
    setVisitasActivas((prev) => [nuevaActiva, ...prev]);
    const preIdToDelete = matchedPreRegistroId;
    if (preIdToDelete) {
      setPreRegistros((prev) => prev.filter((p) => p.id !== preIdToDelete));
    }
    if (carnetObj) {
      setCarnets((prev) => prev.map((c) => (c.id === carnetObj.id ? { ...c, estado: 'ASIGNADO' } : c)));
    }
    notify('ok', `Entrada registrada (${payload.nombre_completo}).`);

    if (keepVehicleForCompanion && gId) {
      setGrupoVehiculoId(gId);
      setRolVehiculo('ACOMPANANTE');
      setCedula('');
      setNombreCompleto('');
      setSelectedCarnetId('');
      setScanValue('');
      setShowFotoCapture(false);
      setFotoPreview(null);
      setFotoBase64(null);
      setSemaforo('AMARILLO');
      setMensajeEstado(`Agregando acompañante al vehículo ${payload.placa_vehiculo}`);
      scanInputRef.current?.focus();
    } else {
      resetFormToIdle();
    }

    // Persistencia IndexedDB y sincronización Outbox en segundo plano sin bloquear al operador
    (async () => {
      try {
        await enqueueOutboxEvent(sedeId, 'CHECK_IN', payload);
        await putStoreItem('visitas_activas', nuevaActiva);
        if (preIdToDelete) {
          await deleteStoreItem('pre_registros', preIdToDelete);
        }
        if (carnetObj) {
          await putStoreItem('carnets_sede', { ...carnetObj, estado: 'ASIGNADO' });
        }
        if (navigator.onLine) {
          await flushOutbox(sedeId);
        }
        await refreshLocalState();
      } catch {
        // Silencioso en segundo plano
      }
    })();
  };

  const handleConfirmSalida = async (conIncidenciaCarnet = false) => {
    if (!sedeId || selectedSalidaIds.length === 0) return;
    const tipo = conIncidenciaCarnet
      ? 'INCIDENCIA_CARNET'
      : selectedSalidaIds.length > 1
      ? 'CIERRE_GRUPAL'
      : 'CHECK_OUT';

    await enqueueOutboxEvent(sedeId, tipo, {
      visita_ids: selectedSalidaIds,
      visita_id: selectedSalidaIds[0],
      carnet_extraviado: conIncidenciaCarnet,
    });

    for (const vid of selectedSalidaIds) {
      const target = visitasActivas.find((v) => v.id === vid);
      await deleteStoreItem('visitas_activas', vid);
      if (target?.carnet_id) {
        const c = carnets.find((x) => x.id === target.carnet_id);
        if (c) {
          await putStoreItem('carnets_sede', {
            ...c,
            estado: conIncidenciaCarnet ? 'EXTRAVIADO' : 'DISPONIBLE',
          });
        }
      }
    }

    if (navigator.onLine) {
      flushOutbox(sedeId).then(refreshLocalState).catch(() => {});
    }
    await refreshLocalState();
    notify(
      'ok',
      conIncidenciaCarnet
        ? 'Salida registrada con incidencia de carnet extraviado.'
        : `${selectedSalidaIds.length} salida(s) registrada(s) en <5s.`
    );
    resetFormToIdle();
  };

  const carnetsDisponibles = carnets.filter((c) => c.estado === 'DISPONIBLE');

  return (
    <div className="space-y-4">
      {toast && (
        <div
          className={`fixed top-20 right-6 z-50 px-4 py-3 rounded-xl shadow-lg text-sm font-semibold text-white flex items-center gap-2 ${
            toast.type === 'ok' ? 'bg-emerald-600' : 'bg-red-600'
          }`}
        >
          {toast.type === 'ok' ? <CheckCircle className="w-4 h-4" /> : <AlertTriangle className="w-4 h-4" />}
          <span>{toast.text}</span>
        </div>
      )}

      {/* Cabecera de Contexto Fijo de Dispositivo + Estado Offline Outbox */}
      <div
        className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-4 rounded-2xl border shadow-sm"
        style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
      >
        <div>
          <div className="flex items-center gap-2">
            <Zap className="w-5 h-5" style={{ color: 'var(--color-warning)' }} />
            <h2 className="text-lg font-bold" style={{ color: 'var(--color-text-primary)' }}>Garita Rápida Offline-First (10s / 3-5s)</h2>
            <Badge variant="info">{sedeActiva?.codigo || 'SEDE'}</Badge>
          </div>
          <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            Pre-registros hoy: <strong>{preRegistros.length}</strong> · En sede: <strong>{visitasActivas.length}</strong> · Carnets disp.: <strong>{carnetsDisponibles.length}</strong>
          </p>
        </div>

        <div className="flex items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold ${
              online ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-amber-50 text-amber-800 border border-amber-300'
            }`}
          >
            {online ? <Wifi className="w-3.5 h-3.5" /> : <WifiOff className="w-3.5 h-3.5" />}
            {online ? 'ONLINE' : 'MODO OFFLINE'}
            {outbox.length > 0 && ` · ${outbox.length} en Outbox`}
          </span>
          <Button variant="secondary" size="sm" leftIcon={<RefreshCw className="w-3.5 h-3.5" />} onClick={syncNow} isLoading={syncing}>
            Sync Now
          </Button>
          {visitasActivas.length > 0 && (
            <Button
              variant="secondary"
              size="sm"
              leftIcon={<LogOut className="w-3.5 h-3.5" />}
              onClick={() => {
                setCierreIds(visitasActivas.map((v) => v.id));
                setIsCierreJornadaOpen(true);
              }}
            >
              Cierre Jornada ({visitasActivas.length})
            </Button>
          )}
        </div>
      </div>

      {/* Campo único Omnicanal con Auto-Focus */}
      <Card className="p-4">
        <form onSubmit={handleOmnicanalLookup} className="flex flex-col sm:flex-row gap-2">
          <div className="flex-1">
            <Input
              ref={scanInputRef}
              placeholder="Escanear QR / Cédula / Carnet físico / Placa de vehículo... (Enter)"
              value={scanValue}
              onChange={(e) => setScanValue(e.target.value)}
              leftIcon={<Search className="w-4 h-4 text-slate-400" />}
            />
          </div>
          <Button type="submit" variant="primary">
            Validar (Enter)
          </Button>
          <div className="flex items-center">
            <HelpTooltip
              title="Escaneo Omnicanal"
              text="Escriba o escanee la cédula, QR de cita o número de carnet. Use F2 para volver al inicio y F4 para Salida Rápida."
              position="left"
            />
          </div>
          {mode !== 'IDLE' && (
            <Button type="button" variant="secondary" onClick={resetFormToIdle}>
              Limpiar (F2)
            </Button>
          )}
        </form>
        <div className="mt-2.5 flex flex-wrap items-center gap-3 text-[11px] text-slate-500">
          <span><kbd className="px-1.5 py-0.5 rounded border bg-slate-50 font-mono">Enter</kbd> Validar cédula / QR / carnet</span>
          <span><kbd className="px-1.5 py-0.5 rounded border bg-slate-50 font-mono">F2</kbd> Limpiar / Nuevo</span>
          <span><kbd className="px-1.5 py-0.5 rounded border bg-slate-50 font-mono">F4</kbd> Modo Salida</span>
        </div>
      </Card>

      {mode === 'IDLE' && (
        <div className="space-y-4">
          {/* KPIs rápidos de garita */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <Card className="p-3.5 flex items-center justify-between">
              <div>
                <div className="text-[11px] uppercase font-semibold text-slate-400">Citas Hoy</div>
                <div className="text-xl font-extrabold text-slate-900">{preRegistros.length}</div>
              </div>
              <div className="p-2 rounded-xl bg-blue-50 text-blue-600">
                <UserPlus className="w-5 h-5" />
              </div>
            </Card>
            <Card className="p-3.5 flex items-center justify-between">
              <div>
                <div className="text-[11px] uppercase font-semibold text-slate-400">En Sede Ahora</div>
                <div className="text-xl font-extrabold text-emerald-700">{visitasActivas.length}</div>
              </div>
              <div className="p-2 rounded-xl bg-emerald-50 text-emerald-600">
                <CheckCircle className="w-5 h-5" />
              </div>
            </Card>
            <Card className="p-3.5 flex items-center justify-between">
              <div>
                <div className="text-[11px] uppercase font-semibold text-slate-400">Carnets Libres</div>
                <div className="text-xl font-extrabold text-slate-900">
                  {carnets.filter((c) => c.estado === 'DISPONIBLE').length}
                </div>
              </div>
              <div className="p-2 rounded-xl bg-amber-50 text-amber-600">
                <CreditCard className="w-5 h-5" />
              </div>
            </Card>
            <Card className="p-3.5 flex items-center justify-between">
              <div>
                <div className="text-[11px] uppercase font-semibold text-slate-400">Pend. Sincronizar</div>
                <div className="text-xl font-extrabold text-slate-900">{outbox.length}</div>
              </div>
              <div className={`p-2 rounded-xl ${online ? 'bg-slate-100 text-slate-600' : 'bg-amber-100 text-amber-700'}`}>
                {online ? <Wifi className="w-5 h-5" /> : <WifiOff className="w-5 h-5" />}
              </div>
            </Card>
          </div>

          {/* Listas operativas de 1 clic */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Card className="p-4 space-y-3">
              <div className="flex items-center justify-between border-b pb-2" style={{ borderColor: 'var(--color-border)' }}>
                <h3 className="text-sm font-bold text-slate-900">
                  Citas Pre-Registradas Hoy ({preRegistros.length})
                </h3>
                <Badge variant="info" size="sm">1 clic para ingresar</Badge>
              </div>
              {preRegistros.length === 0 ? (
                <p className="text-xs text-slate-400 py-6 text-center">
                  No hay citas pendientes para hoy en esta sede.
                </p>
              ) : (
                <div className="space-y-2">
                  {preRegPagination.paginatedItems.map((pre) => (
                    <div
                      key={pre.id}
                      className="p-2.5 rounded-xl border border-slate-200 bg-slate-50/70 flex items-center justify-between gap-2 text-xs"
                    >
                      <div className="min-w-0">
                        <div className="font-bold text-slate-900 truncate">{pre.nombre_completo}</div>
                        <div className="text-[11px] text-slate-500 font-mono">
                          {pre.cedula} · {pre.departamento_nombre}
                        </div>
                      </div>
                      <Button
                        type="button"
                        size="sm"
                        variant="primary"
                        onClick={() => handleOmnicanalLookup(undefined, pre.cedula)}
                        className="shrink-0 whitespace-nowrap"
                      >
                        Ingresar
                      </Button>
                    </div>
                  ))}
                  <PaginationBar
                    page={preRegPagination.page}
                    totalPages={preRegPagination.totalPages}
                    totalItems={preRegPagination.totalItems}
                    pageSize={preRegPagination.pageSize}
                    pageSizeOptions={[5, 8, 15, 30]}
                    onPageChange={preRegPagination.setPage}
                    onPageSizeChange={preRegPagination.setPageSize}
                    itemLabel="citas"
                    className="mt-2"
                  />
                </div>
              )}
            </Card>

            <Card className="p-4 space-y-3">
              <div className="flex items-center justify-between border-b pb-2" style={{ borderColor: 'var(--color-border)' }}>
                <h3 className="text-sm font-bold text-slate-900">
                  Visitantes en Sede ({visitasActivas.length})
                </h3>
                <Badge variant="success" size="sm">Salida rápida</Badge>
              </div>
              {visitasActivas.length === 0 ? (
                <p className="text-xs text-slate-400 py-6 text-center">
                  No hay visitantes activos en instalaciones.
                </p>
              ) : (
                <div className="space-y-2">
                  {activasPagination.paginatedItems.map((v) => (
                    <div
                      key={v.id}
                      className="p-2.5 rounded-xl border border-slate-200 bg-slate-50/70 flex items-center justify-between gap-2 text-xs"
                    >
                      <div className="min-w-0">
                        <div className="font-bold text-slate-900 truncate">{v.nombre_completo}</div>
                        <div className="text-[11px] text-slate-500 font-mono truncate">
                          {v.cedula}
                          {v.carnet_numero ? ` · Carnet ${v.carnet_numero}` : ''}
                          {v.placa_vehiculo ? ` · 🚗 ${v.placa_vehiculo}` : ''}
                        </div>
                      </div>
                      <Button
                        type="button"
                        size="sm"
                        variant="secondary"
                        leftIcon={<LogOut className="w-3.5 h-3.5" />}
                        onClick={() => handleOmnicanalLookup(undefined, v.cedula)}
                        className="shrink-0 whitespace-nowrap"
                      >
                        Salida
                      </Button>
                    </div>
                  ))}
                  <PaginationBar
                    page={activasPagination.page}
                    totalPages={activasPagination.totalPages}
                    totalItems={activasPagination.totalItems}
                    pageSize={activasPagination.pageSize}
                    pageSizeOptions={[5, 8, 15, 30]}
                    onPageChange={activasPagination.setPage}
                    onPageSizeChange={activasPagination.setPageSize}
                    itemLabel="visitantes"
                    className="mt-2"
                  />
                </div>
              )}
            </Card>
          </div>
        </div>
      )}

      {semaforo && (
        <div
          className={`p-3 rounded-xl border text-xs font-bold flex items-center gap-2 ${
            semaforo === 'VERDE'
              ? 'bg-emerald-50 border-emerald-300 text-emerald-900'
              : semaforo === 'AMARILLO'
              ? 'bg-amber-50 border-amber-300 text-amber-900'
              : 'bg-red-50 border-red-300 text-red-900'
          }`}
        >
          {semaforo === 'VERDE' ? <CheckCircle className="w-4 h-4" /> : semaforo === 'AMARILLO' ? <AlertTriangle className="w-4 h-4" /> : <ShieldAlert className="w-4 h-4" />}
          <span>{mensajeEstado}</span>
        </div>
      )}

      {mode === 'ENTRADA' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 items-start">
          {/* Tarjeta 1: Identidad y Destino */}
          <Card className="p-5 space-y-4">
            <div className="flex items-center gap-2.5 pb-2.5 border-b" style={{ borderColor: 'var(--color-border)' }}>
              <span
                className="w-6 h-6 rounded-full flex items-center justify-center text-xs font-extrabold shrink-0"
                style={{ backgroundColor: 'var(--color-primary)', color: 'var(--color-text-on-primary)' }}
              >
                1
              </span>
              <h3 className="text-sm font-extrabold" style={{ color: 'var(--color-text-primary)' }}>
                Identidad y Destino del Visitante
              </h3>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <Input label="Cédula / DNI" value={cedula} onChange={(e) => setCedula(e.target.value)} required />
              <Input label="Nombre Completo" value={nombreCompleto} onChange={(e) => setNombreCompleto(e.target.value)} required />
            </div>

            <div className="space-y-2">
              <label className="block text-xs font-semibold" style={{ color: 'var(--color-text-secondary)' }}>
                Oficina / Área Destino (1 toque)
              </label>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {unidades.length > 0
                  ? unidades.map((u) => {
                      const active = selectedUnidadId === u.id;
                      return (
                        <button
                          key={u.id}
                          type="button"
                          onClick={() => setSelectedUnidadId(u.id)}
                          className="px-3 py-2 rounded-xl text-xs font-semibold border text-left transition-all truncate"
                          style={
                            active
                              ? {
                                  backgroundColor: 'var(--color-primary)',
                                  color: 'var(--color-text-on-primary)',
                                  borderColor: 'var(--color-primary)',
                                }
                              : {
                                  backgroundColor: 'var(--color-surface)',
                                  color: 'var(--color-text-primary)',
                                  borderColor: 'var(--color-border)',
                                }
                          }
                          title={u.nombre_local}
                        >
                          {u.nombre_local}
                        </button>
                      );
                    })
                  : departamentos.map((d) => {
                      const active = selectedDeptoId === d.id;
                      return (
                        <button
                          key={d.id}
                          type="button"
                          onClick={() => setSelectedDeptoId(d.id)}
                          className="px-3 py-2 rounded-xl text-xs font-semibold border text-left transition-all truncate"
                          style={
                            active
                              ? {
                                  backgroundColor: 'var(--color-primary)',
                                  color: 'var(--color-text-on-primary)',
                                  borderColor: 'var(--color-primary)',
                                }
                              : {
                                  backgroundColor: 'var(--color-surface)',
                                  color: 'var(--color-text-primary)',
                                  borderColor: 'var(--color-border)',
                                }
                          }
                          title={d.nombre}
                        >
                          {d.nombre}
                        </button>
                      );
                    })}
              </div>
            </div>

            <div className="space-y-2 pt-2 border-t" style={{ borderColor: 'var(--color-border)' }}>
              <label className="block text-xs font-semibold" style={{ color: 'var(--color-text-secondary)' }}>
                Motivo de la Visita
              </label>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                {(
                  [
                    { id: 'PERSONAL', label: 'Personal' },
                    { id: 'EMPRESA', label: 'Empresa' },
                    { id: 'MEDICA', label: 'Médica' },
                    { id: 'EX_TRABAJADOR', label: 'Ex-Trabajador' },
                    { id: 'JUBILADO', label: 'Jubilado' },
                  ] as const
                ).map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => setMotivo(m.id)}
                    className={`py-2 px-3 rounded-xl text-xs font-bold border transition-all ${
                      motivo === m.id ? 'bg-slate-900 text-white border-slate-900 shadow-sm' : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                    }`}
                  >
                    {m.label}
                  </button>
                ))}
              </div>

              {motivo === 'EMPRESA' && (
                <div className="p-3 rounded-xl border bg-slate-50 border-slate-200 mt-2">
                  <EmpresaAutocomplete
                    sedeId={sedeId}
                    empresas={empresas}
                    empresaId={empresaId}
                    empresaNombre={empresaNombre}
                    onSelect={(id, nombre) => {
                      setEmpresaId(id);
                      setEmpresaNombre(nombre);
                    }}
                    onCreated={(created) => setEmpresas((prev) => [created, ...prev])}
                    allowOfflineFallback
                  />
                </div>
              )}

              {motivo === 'MEDICA' && (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 p-3 rounded-xl border bg-slate-50 border-slate-200 mt-2">
                  <Input
                    label="Familiar del Empleado (Opcional)"
                    placeholder="Nombre del trabajador"
                    value={familiarEmpleado}
                    onChange={(e) => setFamiliarEmpleado(e.target.value)}
                  />
                  <Input
                    label="Parentesco (Opcional)"
                    placeholder="Ej: Cónyuge, Hijo/a"
                    value={parentesco}
                    onChange={(e) => setParentesco(e.target.value)}
                  />
                </div>
              )}
            </div>
          </Card>

          {/* Tarjeta 2: Carnet, Vehículo y Confirmación */}
          <Card className="p-5 space-y-4">
            <div className="flex items-center gap-2.5 pb-2.5 border-b" style={{ borderColor: 'var(--color-border)' }}>
              <span
                className="w-6 h-6 rounded-full flex items-center justify-center text-xs font-extrabold shrink-0"
                style={{ backgroundColor: 'var(--color-primary)', color: 'var(--color-text-on-primary)' }}
              >
                2
              </span>
              <h3 className="text-sm font-extrabold" style={{ color: 'var(--color-text-primary)' }}>
                Carnet, Vehículo y Confirmación
              </h3>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold mb-1.5 flex items-center gap-1" style={{ color: 'var(--color-text-secondary)' }}>
                  <CreditCard className="w-3.5 h-3.5" /> Carnet Disponible ({carnetsDisponibles.length})
                </label>
                <select
                  value={selectedCarnetId}
                  onChange={(e) => setSelectedCarnetId(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option value="">-- Sin carnet / Pase directo --</option>
                  {carnetsDisponibles.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.numero}
                    </option>
                  ))}
                </select>
              </div>

              <Input
                label="Placa Vehículo (vacío = A pie)"
                placeholder="Ej: AB123CD"
                value={placaVehiculo}
                onChange={(e) => setPlacaVehiculo(e.target.value)}
                leftIcon={<Car className="w-4 h-4 text-slate-400" />}
              />
            </div>

            {/* Acciones opcionales limpias */}
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => {
                  const nextConductor = rolVehiculo !== 'CONDUCTOR';
                  setRolVehiculo(nextConductor ? 'CONDUCTOR' : 'N/A');
                  if (nextConductor) setSelectedCarnetId('');
                }}
                className={`flex items-center gap-1.5 text-xs font-semibold px-3 py-2 rounded-xl border transition-all ${
                  rolVehiculo === 'CONDUCTOR'
                    ? 'bg-amber-50 border-amber-400 text-amber-800'
                    : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
                }`}
              >
                <Car className="w-4 h-4" />
                {rolVehiculo === 'CONDUCTOR' ? 'Conductor en espera (Sin carnet)' : 'Solo Conductor / Sin carnet'}
              </button>
              <button
                type="button"
                onClick={() => setEquiposActivos((v) => !v)}
                className={`flex items-center gap-1.5 text-xs font-semibold px-3 py-2 rounded-xl border transition-all ${
                  equiposActivos
                    ? 'bg-blue-50 border-blue-400 text-blue-700'
                    : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
                }`}
              >
                <Laptop className="w-4 h-4" />
                {equiposActivos ? 'Equipos activados' : 'Declarar equipos'}
              </button>
              <button
                type="button"
                onClick={() => setShowFotoCapture((v) => !v)}
                className={`flex items-center gap-1.5 text-xs font-semibold px-3 py-2 rounded-xl border transition-all ${
                  fotoPreview || showFotoCapture
                    ? 'bg-emerald-50 border-emerald-400 text-emerald-700'
                    : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
                }`}
              >
                <Camera className="w-4 h-4" />
                {fotoPreview ? 'Cambiar foto' : 'Tomar foto (Opcional)'}
              </button>
            </div>

            {(showFotoCapture || fotoPreview) && (
              <div className="p-3 rounded-xl border bg-slate-50 border-slate-200 space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-700 flex items-center gap-1.5">
                    <Camera className="w-4 h-4 text-primary" /> Fotografía del Visitante (Opcional)
                  </span>
                  <div className="flex items-center gap-2">
                    <label className="inline-flex items-center gap-1 text-xs font-semibold text-blue-700 cursor-pointer hover:underline">
                      <Upload className="w-3.5 h-3.5" /> Subir archivo
                      <input
                        type="file"
                        accept="image/*"
                        className="hidden"
                        onChange={async (e) => {
                          const file = e.target.files?.[0];
                          if (!file) return;
                          const dataUrl = await blobToDataUrl(file);
                          setFotoPreview(dataUrl);
                          setFotoBase64(dataUrl);
                          setShowFotoCapture(false);
                        }}
                      />
                    </label>
                    {fotoPreview && (
                      <button
                        type="button"
                        onClick={() => { setFotoPreview(null); setFotoBase64(null); }}
                        className="inline-flex items-center gap-1 text-xs text-red-600 hover:underline"
                      >
                        <X className="w-3.5 h-3.5" /> Quitar
                      </button>
                    )}
                  </div>
                </div>
                {fotoPreview ? (
                  <div className="flex items-center gap-3">
                    <img src={fotoPreview} alt="Foto visitante" className="w-20 h-20 rounded-xl object-cover border border-slate-300" />
                    <span className="text-xs text-emerald-700 font-medium">Foto lista para adjuntar al ingreso.</span>
                  </div>
                ) : (
                  <WebcamCapture
                    onCapture={async (blob) => {
                      const dataUrl = await blobToDataUrl(blob);
                      setFotoPreview(dataUrl);
                      setFotoBase64(dataUrl);
                      setShowFotoCapture(false);
                    }}
                    onCancel={() => setShowFotoCapture(false)}
                  />
                )}
              </div>
            )}

            {placaVehiculo.trim() && (
              <div className="space-y-3 p-3 rounded-xl border bg-slate-50 border-slate-200">
                <VehiculoCatalogoSelector
                  sedeId={sedeId}
                  value={marcaModeloVehiculo}
                  onChange={setMarcaModeloVehiculo}
                  catalog={vehiculosCatalogo}
                />
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <Input
                    label="Color del Vehículo"
                    placeholder="Ej: Blanco, Gris, Azul"
                    value={colorVehiculo}
                    onChange={(e) => setColorVehiculo(e.target.value)}
                  />
                  <div className="flex items-end pb-1">
                    <span className="text-xs text-slate-500">
                      Seleccionado: <strong className="text-slate-700">{marcaModeloVehiculo || 'Sin especificar'}</strong>
                    </span>
                  </div>
                </div>
              </div>
            )}

            {equiposActivos && (
              <Input
                label="Equipos / Pertenencias (separados por coma)"
                placeholder="Ej: Laptop Dell, Taladro"
                value={equiposTexto}
                onChange={(e) => setEquiposTexto(e.target.value)}
              />
            )}

            <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t" style={{ borderColor: 'var(--color-border)' }}>
              <Button variant="primary" size="lg" className="flex-1 min-w-[180px]" onClick={() => handleConfirmEntrada(false)}>
                Confirmar Entrada (10s)
              </Button>
              {placaVehiculo.trim() && (
                <Button
                  variant="secondary"
                  leftIcon={<UserPlus className="w-4 h-4" />}
                  onClick={() => handleConfirmEntrada(true)}
                >
                  + Agregar acompañante
                </Button>
              )}
            </div>
          </Card>
        </div>
      )}

      {mode === 'SALIDA' && (
        <Card className="p-4 space-y-3 border-amber-300">
          <h3 className="text-sm font-bold text-slate-900">Salida Rápida (3–5s)</h3>
          <div className="space-y-2">
            {salidaTargets.map((v) => (
              <label
                key={v.id}
                className="flex items-center justify-between p-3 rounded-xl border border-slate-200 bg-slate-50 cursor-pointer"
              >
                <div className="flex items-center gap-3">
                  <input
                    type="checkbox"
                    checked={selectedSalidaIds.includes(v.id)}
                    onChange={(e) =>
                      setSelectedSalidaIds((prev) =>
                        e.target.checked ? [...prev, v.id] : prev.filter((id) => id !== v.id)
                      )
                    }
                  />
                  <div>
                    <div className="text-sm font-bold text-slate-900">
                      {v.nombre_completo} <span className="font-mono text-xs text-slate-500">({v.cedula})</span>
                    </div>
                    <div className="text-xs text-slate-500">
                      Carnet: <strong>{v.carnet_numero || '—'}</strong> · Destino: {v.departamento_nombre}
                      {v.placa_vehiculo ? ` · Vehículo: ${v.placa_vehiculo}${v.vehiculo_marca_modelo ? ` (${v.vehiculo_marca_modelo}${v.vehiculo_color ? ` · ${v.vehiculo_color}` : ''})` : ''} (${v.rol_vehiculo})` : ''}
                    </div>
                  </div>
                </div>
                <Badge variant="info">{v.codigo_visita}</Badge>
              </label>
            ))}
          </div>

          <div className="flex flex-wrap gap-2 pt-2">
            <Button variant="primary" leftIcon={<LogOut className="w-4 h-4" />} onClick={() => handleConfirmSalida(false)}>
              Confirmar Salida {selectedSalidaIds.length > 1 ? `Grupal (${selectedSalidaIds.length})` : ''}
            </Button>
            <Button variant="danger" leftIcon={<ShieldAlert className="w-4 h-4" />} onClick={() => handleConfirmSalida(true)}>
              Cerrar sin carnet (Reportar incidencia)
            </Button>
          </div>
        </Card>
      )}

      {/* Modal: Cierre Masivo de Fin de Jornada */}
      <Modal
        isOpen={isCierreJornadaOpen}
        onClose={() => setIsCierreJornadaOpen(false)}
        title="Cierre Masivo de Fin de Jornada"
        size="lg"
      >
        <div className="space-y-4 text-xs">
          <p className="text-slate-600">
            Seleccione las visitas cuya salida desea registrar simultáneamente (carnets devueltos en mano o conductores retirándose al cierre del día).
          </p>
          <div className="flex items-center justify-between">
            <span className="font-semibold text-slate-700">
              Seleccionadas: {cierreIds.length} de {visitasActivas.length}
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                className="text-blue-600 font-semibold hover:underline"
                onClick={() => setCierreIds(visitasActivas.map((v) => v.id))}
              >
                Seleccionar todas
              </button>
              <button
                type="button"
                className="text-slate-500 hover:underline"
                onClick={() => setCierreIds([])}
              >
                Ninguna
              </button>
            </div>
          </div>

          <div className="max-h-72 overflow-y-auto divide-y border rounded-xl">
            {visitasActivas.map((v) => {
              const checked = cierreIds.includes(v.id);
              return (
                <label key={v.id} className="flex items-center justify-between gap-2 p-2.5 cursor-pointer hover:bg-slate-50">
                  <div className="flex items-center gap-2.5 min-w-0">
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={(e) => {
                        setCierreIds((prev) =>
                          e.target.checked ? [...prev, v.id] : prev.filter((id) => id !== v.id)
                        );
                      }}
                    />
                    <div className="min-w-0">
                      <div className="font-bold text-slate-900 truncate">{v.nombre_completo}</div>
                      <div className="text-[11px] font-mono text-slate-500">
                        {v.cedula}
                        {v.placa_vehiculo ? ` · 🚗 ${v.placa_vehiculo}` : ''}
                      </div>
                    </div>
                  </div>
                  <Badge variant={v.carnet_numero ? 'info' : 'warning'} size="sm">
                    {v.carnet_numero ? `Carnet ${v.carnet_numero}` : 'Sin carnet'}
                  </Badge>
                </label>
              );
            })}
          </div>

          <div className="flex justify-end gap-2 pt-2 border-t">
            <Button variant="secondary" type="button" onClick={() => setIsCierreJornadaOpen(false)}>
              Cancelar
            </Button>
            <Button
              variant="primary"
              type="button"
              disabled={cierreIds.length === 0}
              leftIcon={<LogOut className="w-4 h-4" />}
              onClick={async () => {
                if (!sedeId || cierreIds.length === 0) return;
                const ids = [...cierreIds];
                setIsCierreJornadaOpen(false);
                setVisitasActivas((prev) => prev.filter((v) => !ids.includes(v.id)));
                notify('ok', `Cierre de jornada aplicado a ${ids.length} visitas.`);
                await enqueueOutboxEvent(sedeId, 'CIERRE_GRUPAL', {
                  visita_ids: ids,
                  visita_id: ids[0],
                  carnet_extraviado: false,
                });
                for (const vid of ids) {
                  const target = visitasActivas.find((v) => v.id === vid);
                  await deleteStoreItem('visitas_activas', vid);
                  if (target?.carnet_id) {
                    const c = carnets.find((x) => x.id === target.carnet_id);
                    if (c) await putStoreItem('carnets_sede', { ...c, estado: 'DISPONIBLE' });
                  }
                }
                if (navigator.onLine) {
                  await flushOutbox(sedeId);
                }
                await refreshLocalState();
              }}
            >
              Confirmar Cierre Masivo ({cierreIds.length})
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
};

export default GaritaRapidaPage;
