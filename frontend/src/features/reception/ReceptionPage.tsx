import React, { useState, useEffect, useCallback } from 'react';
import { useAuthStore } from '../../stores/authStore';
import { usePermissions } from '../../hooks/usePermissions';
import { Button, Card, Input, Select, Badge, Modal, DataTable } from '../../design-system';
import WebcamCapture from '../../components/camera/WebcamCapture';
import { VehiculoCatalogoSelector } from '../../components/visitors/VehiculoCatalogoSelector';
import { VisitanteFotoAvatar } from '../../components/visitors/VisitanteFotoAvatar';
import { isCedulaConsultable, lookupCedulaNombre } from '../../utils/cedulaLookup';
import { friendlyBackendErrors } from '../../utils/formErrors';
import {
  UserCheck,
  Search,
  Plus,
  Car,
  User,
  Clock,
  ShieldCheck,
  CheckCircle,
  AlertTriangle,
  LogOut,
  Camera,
  CameraOff,
  Upload,
  Calendar,
  Sparkles,
  ArrowRight,
  RotateCcw,
  Check,
  Eye,
  MapPin,
  Building2,
  Star,
  Trash2,
  CreditCard,
  QrCode,
} from 'lucide-react';
import { salidaGrupal } from '../../api/garita';
import {
  listDepartamentos,
} from '../../api/config';
import { getCarnetsDisponibles } from '../../api/badges';
import { getPuestosActivos, listPuestosSede } from '../../api/parking';
import {
  listVisitas,
  preRegistrarVisita,
  checkIn,
  checkOut,
  buscarVisitantes,
  listEmpresas,
  createEmpresa,
  listVIPs,
  createVIP,
  deleteVIP,
  ingresoDirectoVIP,
  salidaDirectaVIP,
  type EmpresaItem,
  type AutoridadVIP,
} from '../../api/visitors';
import type { Departamento, Carnet } from '../../types';

interface VisitaRow {
  id: string;
  visitante_id?: string;
  codigo_visita: string;
  visitante_nombre: string;
  visitante_dni: string;
  tipo_documento: string;
  sede_codigo: string;
  sede_nombre: string;
  departamento: string;
  anfitrion: string;
  carnet_numero: string;
  tipo_ingreso: 'PEATONAL' | 'VEHICULAR';
  puesto_codigo?: string;
  placa?: string;
  hora_entrada: string;
  hora_salida?: string;
  motivo_categoria?: string;
  empresa_procedencia?: string;
  familiar_de_empleado?: string;
  parentesco?: string;
  observaciones_recepcion?: string;
  estado: 'EN_INSTALACIONES' | 'FINALIZADA';
}

function formatHoraVisitaSegura(raw?: string | null): string {
  if (!raw) return '—';
  const trimmed = raw.trim();
  const veMatch = trimmed.match(/\d{2}\/\d{2}\/\d{4}\s+(\d{1,2}:\d{2}\s*(?:AM|PM)?)/i);
  if (veMatch) return veMatch[1].trim();
  const parsed = new Date(trimmed);
  if (Number.isNaN(parsed.getTime())) return trimmed;
  return new Intl.DateTimeFormat('es-VE', { hour: 'numeric', minute: 'numeric', hour12: true }).format(parsed);
}

interface CitaPrevia {
  id: string;
  codigo_visita?: string;
  dni: string;
  tipo_documento: 'V' | 'E' | 'J' | 'G' | 'P';
  visitante_nombre: string;
  telefono: string;
  departamento: string;
  anfitrion: string;
  hora_estimada: string;
  motivo: string;
  tipo_ingreso: 'PEATONAL' | 'VEHICULAR';
  placa?: string;
  puesto_sugerido?: string;
  foto_url?: string;
  estado: 'PENDIENTE' | 'REGISTRADA';
}

interface VisitanteHistorico {
  dni: string;
  tipo_documento: 'V' | 'E' | 'J' | 'G' | 'P';
  visitante_nombre: string;
  telefono: string;
  foto_url?: string;
}

const CITAS_INICIALES: CitaPrevia[] = [];

const VISITANTES_HISTORICOS: VisitanteHistorico[] = [];

const TIPO_INGRESO_OPTS = [
  { value: 'PEATONAL', label: 'Peatonal' },
  { value: 'VEHICULAR', label: 'Vehicular' },
];

const TIPO_DOC_OPTS = [
  { value: 'V', label: 'V - Venezolano' },
  { value: 'E', label: 'E - Extranjero' },
  { value: 'J', label: 'J - Jurídico' },
  { value: 'G', label: 'G - Gubernamental' },
  { value: 'P', label: 'P - Pasaporte' },
];

export const ReceptionPage: React.FC = () => {
  const { sedeActiva } = useAuthStore();
  const { tienePermiso } = usePermissions();
  const canCheckIn = tienePermiso(['visitantes.crear', 'visitantes.checkin']);
  const canCheckOut = tienePermiso('visitantes.checkout');
  const [searchTerm, setSearchTerm] = useState('');
  const [filtroEstado, setFiltroEstado] = useState<'EN_INSTALACIONES' | 'CITAS_HOY' | 'FINALIZADA' | 'TODOS' | 'VIP'>('EN_INSTALACIONES');
  const [selectedVisitaDetalle, setSelectedVisitaDetalle] = useState<VisitaRow | null>(null);

  // Autoridades / Pase Directo VIP
  const [vips, setVips] = useState<AutoridadVIP[]>([]);
  const [isVIPModalOpen, setIsVIPModalOpen] = useState(false);
  const [vipTipoDoc, setVipTipoDoc] = useState<'V' | 'E' | 'P' | 'J'>('V');
  const [vipDni, setVipDni] = useState('');
  const [vipNombre, setVipNombre] = useState('');
  const [vipCargo, setVipCargo] = useState('');
  const [vipTelefono, setVipTelefono] = useState('');
  const [vipCarnetId, setVipCarnetId] = useState('');
  const [vipSubmitting, setVipSubmitting] = useState(false);
  const [vipActionLoadingId, setVipActionLoadingId] = useState<string | null>(null);

  const [citas, setCitas] = useState<CitaPrevia[]>(CITAS_INICIALES);

  const [isCheckInOpen, setIsCheckInOpen] = useState(false);
  const [step, setStep] = useState<1 | 2>(1);

  const [dni, setDni] = useState('');
  const [tipoDoc, setTipoDoc] = useState<'V' | 'E' | 'J' | 'G' | 'P'>('V');
  const [nombre, setNombre] = useState('');
  const [telefono, setTelefono] = useState('');
  const [departamento, setDepartamento] = useState('');
  const [anfitrion, setAnfitrion] = useState('');
  const [carnet, setCarnet] = useState('');
  const [tipoIngreso, setTipoIngreso] = useState<'PEATONAL' | 'VEHICULAR'>('PEATONAL');
  const [placaVehiculo, setPlacaVehiculo] = useState('');
  const [marcaModelo, setMarcaModelo] = useState('');
  const [colorVehiculo, setColorVehiculo] = useState('');
  const [puesto, setPuesto] = useState('');
  const [equiposDeclarados, setEquiposDeclarados] = useState('');
  const [observacionesCheckIn, setObservacionesCheckIn] = useState('');
  const [sinCarnetConductor, setSinCarnetConductor] = useState(false);
  const [qrScanInput, setQrScanInput] = useState('');
  const [isCierreJornadaOpen, setIsCierreJornadaOpen] = useState(false);
  const [cierreIds, setCierreIds] = useState<string[]>([]);
  const [cierreSubmitting, setCierreSubmitting] = useState(false);
  const [motivoCategoria, setMotivoCategoria] = useState<'EMPRESA' | 'PERSONAL' | 'MEDICA' | 'EX_TRABAJADOR' | 'JUBILADO'>('PERSONAL');
  const [empresas, setEmpresas] = useState<EmpresaItem[]>([]);
  const [empresaId, setEmpresaId] = useState('');
  const [empresaNombre, setEmpresaNombre] = useState('');
  const [showNewEmpresa, setShowNewEmpresa] = useState(false);
  const [newEmpresaNombre, setNewEmpresaNombre] = useState('');
  const [newEmpresaRif, setNewEmpresaRif] = useState('');
  const [familiarEmpleado, setFamiliarEmpleado] = useState('');
  const [parentesco, setParentesco] = useState('');
  const [checkOutTarget, setCheckOutTarget] = useState<VisitaRow | null>(null);
  const [estadoCarnetSalida, setEstadoCarnetSalida] = useState<'DEVUELTO' | 'EXTRAVIADO' | 'DAÑADO' | 'RETENIDO'>('DEVUELTO');
  const [incidenteDesc, setIncidenteDesc] = useState('');
  const [obsSeguridadSalida, setObsSeguridadSalida] = useState('');
  const [isCheckingOut, setIsCheckingOut] = useState(false);
  const [fotoBlob, setFotoBlob] = useState<Blob | null>(null);
  const [fotoPreview, setFotoPreview] = useState<string | null>(null);
  const [fotoEnArchivo, setFotoEnArchivo] = useState(false);
  const [fotoOmitida, setFotoOmitida] = useState(false);
  const [mostrarCamaraManual, setMostrarCamaraManual] = useState(false);
  const fileInputRef = React.useRef<HTMLInputElement>(null);
  const [citaDetectada, setCitaDetectada] = useState<CitaPrevia | null>(null);
  const [visitanteHistoricoDetectado, setVisitanteHistoricoDetectado] = useState<boolean>(false);
  const [consentimiento, setConsentimiento] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [successToast, setSuccessToast] = useState<string | null>(null);
  const [errorToast, setErrorToast] = useState<string | null>(null);
  const dniLookupTimerRef = React.useRef<ReturnType<typeof setTimeout> | null>(null);

  const [visitas, setVisitas] = useState<VisitaRow[]>([]);

  // Dynamic options from API
  const [departamentos, setDepartamentos] = useState<Departamento[]>([]);
  const [carnetsDisponibles, setCarnetsDisponibles] = useState<Carnet[]>([]);
  const [puestosDisponibles, setPuestosDisponibles] = useState<{ value: string; label: string }[]>([]);

  const loadReceptionData = useCallback(async () => {
    if (!sedeActiva?.id) return;
    try {
      const [deps, carnets, preRegResp, visitasResp, empresasResp, vipsResp] = await Promise.all([
        listDepartamentos(sedeActiva.id, { page_size: 100 } as any),
        getCarnetsDisponibles(sedeActiva.id),
        listVisitas(sedeActiva.id, { estado: 'PRE_REGISTRADO', page_size: 200 }),
        listVisitas(sedeActiva.id, { page_size: 100 }),
        listEmpresas(sedeActiva.id).catch(() => []),
        listVIPs(sedeActiva.id).catch(() => []),
      ]);
      setVips(Array.isArray(vipsResp) ? vipsResp : []);
      setEmpresas(Array.isArray(empresasResp) ? empresasResp : []);
      const depList: Departamento[] = Array.isArray(deps) ? deps : (deps as any)?.data || [];
      const activeDeps = depList.filter((d) => d.activo !== false);
      setDepartamentos(activeDeps);
      if (activeDeps.length > 0 && !departamento) {
        setDepartamento(activeDeps[0].nombre);
      }
      setCarnetsDisponibles(Array.isArray(carnets) ? carnets : []);

      const rawPreReg: any[] = Array.isArray(preRegResp)
        ? preRegResp
        : (preRegResp as any)?.data || (preRegResp as any)?.results || [];

      const rawVisitas: any[] = Array.isArray(visitasResp)
        ? visitasResp
        : (visitasResp as any)?.data || (visitasResp as any)?.results || [];

      const citasMapeadas: CitaPrevia[] = rawPreReg
        .filter((v) => v.estado === 'PRE_REGISTRADO')
        .map((v) => ({
          id: v.id,
          codigo_visita: v.codigo_visita || '',
          dni: (v.visitante_dni || '').replace(/^[VEJGP]-/i, ''),
          tipo_documento: (v.visitante_tipo_documento || 'V') as any,
          visitante_nombre: v.visitante_nombre || '',
          telefono: '',
          departamento: v.sede_unidad_nombre
            ? `${v.sede_unidad_nombre}${v.area_naturaleza ? ` [${v.area_naturaleza}]` : ''}`
            : v.departamento_nombre || '',
          anfitrion: v.anfitrion_nombre || '',
          hora_estimada: v.hora_cita_estimada ? String(v.hora_cita_estimada).slice(0, 5) : '09:00',
          motivo: v.empresa_procedencia
            ? `${v.motivo_categoria || 'EMPRESA'}: ${v.empresa_procedencia}`
            : v.familiar_de_empleado
            ? `VISITA MÉDICA (${v.familiar_de_empleado})`
            : v.observaciones_recepcion || v.motivo_categoria || 'Visita programada',
          tipo_ingreso: v.tipo_ingreso === 'VEHICULAR' ? 'VEHICULAR' : 'PEATONAL',
          estado: 'PENDIENTE',
        }));
      setCitas(citasMapeadas);

      const visitasMapeadas: VisitaRow[] = rawVisitas
        .filter((v) => v.estado === 'EN_INSTALACIONES' || v.estado === 'FINALIZADA')
        .map((v) => ({
          id: v.id,
          visitante_id: (v as any).visitante_id || (typeof v.visitante === 'string' ? v.visitante : v.visitante?.id),
          codigo_visita: v.codigo_visita || '',
          visitante_nombre: v.visitante_nombre || '',
          visitante_dni: (v.visitante_dni || '').replace(/^[VEJGP]-/i, ''),
          tipo_documento: v.visitante_tipo_documento || 'V',
          sede_codigo: v.sede_codigo || sedeActiva?.codigo || '',
          sede_nombre: v.sede_nombre || sedeActiva?.nombre || '',
          departamento: v.sede_unidad_nombre
            ? `${v.sede_unidad_nombre}${v.area_naturaleza ? ` [${v.area_naturaleza}]` : ''}`
            : v.departamento_nombre || '',
          anfitrion: v.anfitrion_nombre || '',
          carnet_numero: v.carnet_numero || '—',
          tipo_ingreso: v.tipo_ingreso === 'VEHICULAR' ? 'VEHICULAR' : 'PEATONAL',
          puesto_codigo: v.puesto_codigo || undefined,
          placa: v.placa ? [v.placa, (v as any).vehiculo_marca_modelo, (v as any).vehiculo_color].filter(Boolean).join(' · ') : undefined,
          hora_entrada: formatHoraVisitaSegura(v.hora_entrada),
          hora_salida: v.hora_salida ? formatHoraVisitaSegura(v.hora_salida) : undefined,
          motivo_categoria: v.motivo_categoria || undefined,
          empresa_procedencia: v.empresa_procedencia || undefined,
          familiar_de_empleado: v.familiar_de_empleado || undefined,
          parentesco: v.parentesco || undefined,
          observaciones_recepcion: v.observaciones_recepcion || undefined,
          estado: v.estado,
        }));
      setVisitas(visitasMapeadas);
    } catch (err) {
      console.error('Error loading reception options:', err);
    }
  }, [sedeActiva?.id]);

  // Load dynamic options on mount
  useEffect(() => {
    loadReceptionData();
  }, [loadReceptionData]);

  // Load puestos disponibles from official Sede catalog + Croquis + backend occupancy when tipoIngreso changes to VEHICULAR
  useEffect(() => {
    if (tipoIngreso === 'VEHICULAR' && sedeActiva?.id) {
      const loadPuestos = async () => {
        try {
          const [activos, puestosSede] = await Promise.all([
            getPuestosActivos(sedeActiva.id),
            listPuestosSede(sedeActiva.id).catch(() => []),
          ]);
          const ocupadosSet = new Set((Array.isArray(activos) ? activos : []).map((a) => a.plaza_numero));

          let croquisPuestos: Array<{ code: string; category?: string }> = [];
          if (Array.isArray(puestosSede) && puestosSede.length > 0) {
            croquisPuestos = puestosSede.map((p) => ({
              code: p.numero,
              category: p.zona,
            }));
          } else {
            try {
              const rawCroquis = localStorage.getItem(`scgv:croquis:${sedeActiva.id}`);
              if (rawCroquis) {
                const parsed = JSON.parse(rawCroquis);
                if (Array.isArray(parsed?.puestos) && parsed.puestos.length > 0) {
                  croquisPuestos = parsed.puestos;
                }
              }
            } catch {
              /* ignore localStorage parse errors */
            }
          }

          try {
            const rawOcc = localStorage.getItem(`scgv:croquis_occ:${sedeActiva.id}`);
            if (rawOcc) {
              const occ = JSON.parse(rawOcc) as Record<string, { status?: string }>;
              for (const [code, info] of Object.entries(occ)) {
                if (info?.status && info.status !== 'LIBRE') {
                  ocupadosSet.add(code);
                }
              }
            }
          } catch {
            /* ignore */
          }

          const baseList =
            croquisPuestos.length > 0
              ? croquisPuestos.map((p) => ({
                  code: p.code,
                  label: `Puesto ${p.code}${p.category ? ` (${p.category.toUpperCase()})` : ''}`,
                }))
              : ['A-01', 'A-02', 'A-03', 'A-04', 'A-05', 'B-01', 'B-02', 'B-03', 'B-04', 'B-05'].map((c) => ({
                  code: c,
                  label: `Puesto ${c} (ZONA ${c.startsWith('B') ? 'B' : 'A'})`,
                }));

          const seenCodes = new Set<string>();
          const libres = baseList
            .filter((p) => {
              if (!p.code || ocupadosSet.has(p.code) || seenCodes.has(p.code)) return false;
              seenCodes.add(p.code);
              return true;
            })
            .map((p) => ({ value: p.code, label: p.label }));
          setPuestosDisponibles(libres);
        } catch (err) {
          console.error('Error loading puestos disponibles:', err);
        }
      };
      loadPuestos();
    }
  }, [tipoIngreso, sedeActiva?.id]);

  const resetForm = () => {
    setDni('');
    setNombre('');
    setTelefono('');
    setDepartamento(departamentos[0]?.nombre || '');
    setAnfitrion('');
    setCarnet('');
    setTipoIngreso('PEATONAL');
    setPlacaVehiculo('');
    setMarcaModelo('');
    setColorVehiculo('');
    setPuesto('');
    setEquiposDeclarados('');
    setObservacionesCheckIn('');
    setSinCarnetConductor(false);
    setMotivoCategoria('PERSONAL');
    setEmpresaId('');
    setEmpresaNombre('');
    setShowNewEmpresa(false);
    setNewEmpresaNombre('');
    setNewEmpresaRif('');
    setFamiliarEmpleado('');
    setParentesco('');
    setFotoBlob(null);
    setFotoPreview(null);
    setFotoEnArchivo(false);
    setFotoOmitida(false);
    setMostrarCamaraManual(false);
    setCitaDetectada(null);
    setVisitanteHistoricoDetectado(false);
    setConsentimiento(true);
    setStep(1);
  };

  const handleDniSearch = async (inputVal: string) => {
    setDni(inputVal);
    const cleanDni = inputVal.replace(/[^0-9]/g, '');

    if (!cleanDni || cleanDni.length < 5) {
      setCitaDetectada(null);
      setVisitanteHistoricoDetectado(false);
      return;
    }

    const matchCita = citas.find(
      (c) => c.dni.replace(/[^0-9]/g, '') === cleanDni && c.estado === 'PENDIENTE'
    );

    if (matchCita) {
      setCitaDetectada(matchCita);
      setVisitanteHistoricoDetectado(false);
      setTipoDoc(matchCita.tipo_documento);
      setNombre(matchCita.visitante_nombre);
      setTelefono(matchCita.telefono);
      setDepartamento(matchCita.departamento);
      setAnfitrion(matchCita.anfitrion);
      setTipoIngreso(matchCita.tipo_ingreso);
      if (matchCita.placa) setPlacaVehiculo(matchCita.placa);
      if (matchCita.puesto_sugerido) setPuesto(matchCita.puesto_sugerido);
      if (matchCita.foto_url) {
        setFotoPreview(matchCita.foto_url);
        setFotoEnArchivo(true);
      }
      return;
    }

    setCitaDetectada(null);
    if (cleanDni.length >= 6 && sedeActiva?.id) {
      try {
        const res: any = await buscarVisitantes(sedeActiva.id, { q: cleanDni, page_size: 5 });
        const list: any[] = Array.isArray(res) ? res : res?.data || res?.results || [];
        const match = list.find((v) => String(v.dni || '').replace(/[^0-9]/g, '') === cleanDni);
        if (match) {
          setVisitanteHistoricoDetectado(true);
          if (match.tipo_documento) setTipoDoc(match.tipo_documento);
          if (match.nombre_completo) setNombre(match.nombre_completo);
          if (match.telefono_e164) setTelefono(match.telefono_e164);
          return;
        }
      } catch {
        /* ignore lookup failure */
      }
      // Sin historial local: SQLite local / API Cedula.com.ve con debounce para evitar 404 al teclear
      if (dniLookupTimerRef.current) clearTimeout(dniLookupTimerRef.current);
      if (cleanDni.length >= 7 && isCedulaConsultable(tipoDoc, cleanDni)) {
        const sedeLookupId = sedeActiva.id;
        const tipoLookup = tipoDoc;
        const dniLookup = cleanDni;
        dniLookupTimerRef.current = setTimeout(async () => {
          const res = await lookupCedulaNombre(sedeLookupId, tipoLookup, dniLookup);
          if (res.status === 'ok' && res.nombre) {
            setNombre((prev) => (prev.trim() ? prev : res.nombre!));
          }
        }, 550);
      }
    }
    setVisitanteHistoricoDetectado(false);
  };

  const handleSelectCitaDirecta = (cita: CitaPrevia) => {
    resetForm();
    setDni(cita.dni);
    setTipoDoc(cita.tipo_documento);
    setNombre(cita.visitante_nombre);
    setTelefono(cita.telefono);
    setDepartamento(cita.departamento);
    setAnfitrion(cita.anfitrion);
    setTipoIngreso(cita.tipo_ingreso);
    if (cita.placa) setPlacaVehiculo(cita.placa);
    if (cita.puesto_sugerido) setPuesto(cita.puesto_sugerido);
    if (cita.foto_url) {
      setFotoPreview(cita.foto_url);
      setFotoEnArchivo(true);
    }
    setCitaDetectada(cita);
    if (carnetsDisponibles.length > 0) {
      setCarnet(carnetsDisponibles[0].numero);
    }
    setStep(2);
    setIsCheckInOpen(true);
  };

  const handleCapturePhoto = (blob: Blob) => {
    setFotoBlob(blob);
    setFotoPreview(URL.createObjectURL(blob));
    setFotoEnArchivo(false);
    setFotoOmitida(false);
    setMostrarCamaraManual(false);
  };

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      setFotoBlob(file);
      setFotoPreview(URL.createObjectURL(file));
      setFotoEnArchivo(false);
      setFotoOmitida(false);
      setMostrarCamaraManual(false);
    }
  };

  const handleOmitirFoto = () => {
    setFotoBlob(null);
    setFotoPreview(null);
    setFotoEnArchivo(false);
    setFotoOmitida(true);
    setMostrarCamaraManual(false);
  };

  const resolveCarnetInput = useCallback(
    (rawInput: string): Carnet | undefined => {
      const q = rawInput.trim().toUpperCase();
      if (!q) return undefined;
      const exact = carnetsDisponibles.find(
        (c) => c.id === rawInput || c.numero.toUpperCase() === q
      );
      if (exact) return exact;
      if (/^\d+$/.test(q)) {
        const target = parseInt(q, 10);
        const matches = carnetsDisponibles.filter((c) => {
          const m = c.numero.match(/(\d+)$/);
          return m ? parseInt(m[1], 10) === target : false;
        });
        if (matches.length === 1) return matches[0];
      }
      return undefined;
    },
    [carnetsDisponibles]
  );

  const matchedCarnet = resolveCarnetInput(carnet);

  const handleSaveCheckIn = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!dni || !nombre || !sedeActiva?.id) return;

    const carnetInput = carnet.trim().toUpperCase();
    if (!sinCarnetConductor && !carnetInput) {
      setErrorToast('Escriba el número de carnet físico a asignar (o marque "Conductor sin carnet").');
      setTimeout(() => setErrorToast(null), 4500);
      return;
    }
    const selectedCarnetObj = sinCarnetConductor ? undefined : resolveCarnetInput(carnetInput);

    setIsSubmitting(true);
    setErrorToast(null);
    try {
      let targetVisitaId = citaDetectada?.id;

      if (!targetVisitaId) {
        const cleanDni = dni.trim().replace(/^[VEJGP]-/i, '');
        const deptoObj =
          departamentos.find((d) => d.nombre === departamento || d.id === departamento) || departamentos[0];
        if (!deptoObj) {
          throw new Error('No hay departamento destino seleccionado.');
        }
        const preRes: any = await preRegistrarVisita(sedeActiva.id, {
          tipo_documento: tipoDoc,
          dni: `${tipoDoc}-${cleanDni}`,
          nombre_completo: nombre.trim(),
          telefono_e164: telefono.replace(/[\s-]/g, '').trim() || '+584120000000',
          departamento: deptoObj.id,
          anfitrion_nombre: anfitrion.trim() || 'RECEPCIÓN',
          motivo_categoria: motivoCategoria,
          empresa: motivoCategoria === 'EMPRESA' && empresaId ? empresaId : undefined,
          empresa_procedencia: motivoCategoria === 'EMPRESA' ? empresaNombre : undefined,
          familiar_de_empleado: motivoCategoria === 'MEDICA' ? familiarEmpleado.trim() : undefined,
          parentesco: motivoCategoria === 'MEDICA' ? parentesco.trim() : undefined,
          fecha_cita: new Date().toISOString().slice(0, 10),
          tipo_ingreso: tipoIngreso,
          numero_acompanantes: 0,
          observaciones_recepcion: [
            observacionesCheckIn.trim(),
            equiposDeclarados.trim() ? `Equipos declarados: ${equiposDeclarados.trim()}` : '',
          ]
            .filter(Boolean)
            .join(' · ') || undefined,
          consentimiento_datos: consentimiento,
        } as any);
        targetVisitaId = preRes?.data?.visita?.id || preRes?.data?.id || preRes?.visita?.id || preRes?.id;
      }

      if (!targetVisitaId) {
        throw new Error('No se pudo obtener el ID de la visita para check-in.');
      }

      const formData = new FormData();
      if (sinCarnetConductor) {
        formData.append('sin_carnet', 'true');
        formData.append('rol_vehiculo', 'CONDUCTOR');
      } else if (selectedCarnetObj) {
        formData.append('carnet_id', selectedCarnetObj.id);
      } else {
        formData.append('carnet_numero', carnetInput);
      }
      formData.append('tipo_ingreso', tipoIngreso);
      const obsCombined = [
        observacionesCheckIn.trim(),
        equiposDeclarados.trim() ? `Equipos declarados: ${equiposDeclarados.trim()}` : '',
      ]
        .filter(Boolean)
        .join(' · ');
      if (obsCombined) {
        formData.append('observaciones_recepcion', obsCombined);
      }
      if (fotoBlob) {
        formData.append('foto', fotoBlob, 'foto.jpg');
      }
      if (tipoIngreso === 'VEHICULAR') {
        const plaza = puesto || puestosDisponibles[0]?.value || 'A-01';
        formData.append('placa', placaVehiculo.trim().toUpperCase());
        formData.append('zona', plaza.startsWith('B') ? 'ZONA B' : 'ZONA A');
        formData.append('plaza_numero', plaza);
        if (marcaModelo.trim()) formData.append('marca_modelo', marcaModelo.trim().toUpperCase());
        if (colorVehiculo.trim()) formData.append('color', colorVehiculo.trim().toUpperCase());
      }

      await checkIn(sedeActiva.id, targetVisitaId, formData);
      await loadReceptionData();

      setSuccessToast(
        sinCarnetConductor
          ? `¡Conductor registrado en área externa / estacionamiento (sin carnet)!`
          : `¡Ingreso registrado exitosamente! Carnet ${selectedCarnetObj?.numero || carnetInput} asignado.`
      );
      setTimeout(() => setSuccessToast(null), 4500);

      setIsCheckInOpen(false);
      resetForm();
    } catch (err: any) {
      console.error('Error registrando check-in:', err);
      const details = err?.response?.data?.error?.details;
      const fallback =
        err?.response?.data?.error?.message ||
        err?.message ||
        'No se pudo registrar el ingreso. Revise los datos e intente nuevamente.';
      setErrorToast(friendlyBackendErrors(details, fallback).join(' · '));
      setTimeout(() => setErrorToast(null), 6000);
    } finally {
      setIsSubmitting(false);
    }
  };

  const openCheckOutModal = (row: VisitaRow) => {
    setCheckOutTarget(row);
    setEstadoCarnetSalida('DEVUELTO');
    setIncidenteDesc('');
    setObsSeguridadSalida('');
  };

  const handleConfirmCheckOut = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!sedeActiva?.id || !checkOutTarget) return;
    setIsCheckingOut(true);
    try {
      await checkOut(sedeActiva.id, checkOutTarget.id, {
        estado_carnet: estadoCarnetSalida,
        incidente_descripcion: estadoCarnetSalida !== 'DEVUELTO' ? incidenteDesc.trim() : undefined,
        observaciones_seguridad: obsSeguridadSalida.trim() || undefined,
      });
      await loadReceptionData();
      setSuccessToast(
        estadoCarnetSalida === 'DEVUELTO'
          ? `Salida registrada. Carnet ${checkOutTarget.carnet_numero} devuelto al casillero.`
          : `Salida registrada con novedad (${estadoCarnetSalida}) en carnet ${checkOutTarget.carnet_numero}.`
      );
      setTimeout(() => setSuccessToast(null), 4000);
      setCheckOutTarget(null);
    } catch (err: any) {
      console.error('Error registrando check-out:', err);
      const details = err?.response?.data?.error?.details;
      const detailText = Array.isArray(details)
        ? details.map((d: any) => `${d.field}: ${Array.isArray(d.issue) ? d.issue.join(', ') : d.issue}`).join(' | ')
        : '';
      setErrorToast(detailText || err?.response?.data?.error?.message || 'Error al registrar la salida.');
      setTimeout(() => setErrorToast(null), 4500);
    } finally {
      setIsCheckingOut(false);
    }
  };

  const visitasFiltradas = visitas.filter((v) => {
    const matchSearch =
      v.visitante_nombre.toLowerCase().includes(searchTerm.toLowerCase()) ||
      v.visitante_dni.includes(searchTerm) ||
      v.carnet_numero.toLowerCase().includes(searchTerm.toLowerCase()) ||
      v.codigo_visita.toLowerCase().includes(searchTerm.toLowerCase());

    if (!matchSearch) return false;
    if (filtroEstado === 'TODOS') return true;
    return v.estado === filtroEstado;
  });

  const citasPendientes = citas.filter(
    (c) =>
      c.estado === 'PENDIENTE' &&
      (c.visitante_nombre.toLowerCase().includes(searchTerm.toLowerCase()) ||
        c.dni.includes(searchTerm) ||
        c.anfitrion.toLowerCase().includes(searchTerm.toLowerCase()) ||
        c.departamento.toLowerCase().includes(searchTerm.toLowerCase()))
  );

  const visitaColumns = [
    { key: 'visitante', header: 'Visitante', accessor: (row: VisitaRow) => (
      <div>
        <div className="font-semibold text-slate-900">{row.visitante_nombre}</div>
        <div className="text-xs text-slate-500 font-mono">
          {row.tipo_documento}-{row.visitante_dni} · <span className="text-blue-600 font-bold">{row.codigo_visita}</span>
        </div>
      </div>
    )},
    { key: 'destino', header: 'Sede / Departamento / Anfitrión', accessor: (row: VisitaRow) => (
      <div className="space-y-0.5">
        <div className="text-[11px] font-semibold text-blue-700 flex items-center gap-1">
          <MapPin className="w-3 h-3" /> {row.sede_codigo ? `${row.sede_codigo} - ${row.sede_nombre}` : row.sede_nombre || '—'}
        </div>
        <div className="text-xs font-semibold text-slate-800 flex items-center gap-1">
          <Building2 className="w-3 h-3 text-slate-500" /> {row.departamento || '—'}
        </div>
        <div className="text-xs text-slate-500">{row.anfitrion}</div>
      </div>
    )},
    { key: 'carnet', header: 'Carnet', accessor: (row: VisitaRow) => (
      <span className="inline-flex items-center gap-1 font-mono font-bold text-xs bg-slate-100 text-slate-800 px-2.5 py-1 rounded-md border border-slate-200">
        {row.carnet_numero}
      </span>
    )},
    { key: 'ingreso', header: 'Ingreso', accessor: (row: VisitaRow) => (
      row.tipo_ingreso === 'VEHICULAR' ? (
        <div className="flex items-center gap-1 text-xs font-medium text-amber-700 bg-amber-50 px-2 py-0.5 rounded-md border border-amber-200 w-fit">
          <Car className="w-3.5 h-3.5" /> Puesto {row.puesto_codigo || 'N/A'}{row.placa ? ` · ${row.placa}` : ''}
        </div>
      ) : (
        <div className="flex items-center gap-1 text-xs text-slate-500">
          <User className="w-3.5 h-3.5" /> Peatonal
        </div>
      )
    )},
    { key: 'hora', header: 'Hora', accessor: (row: VisitaRow) => (
      <div className="flex items-center gap-1 text-xs font-mono text-slate-500">
        <Clock className="w-3.5 h-3.5 text-slate-400" />
        {row.hora_entrada}
      </div>
    )},
    { key: 'estado', header: 'Estado', accessor: (row: VisitaRow) => (
      row.estado === 'EN_INSTALACIONES' ? (
        <Badge variant="success">En Sitio</Badge>
      ) : (
        <Badge variant="neutral">Finalizada</Badge>
      )
    )},
  ];

  const citaColumns = [
    { key: 'hora', header: 'Hora Estimada', accessor: (row: CitaPrevia) => (
      <span className="inline-flex items-center gap-1 font-mono font-bold text-xs bg-amber-100 text-amber-800 px-2.5 py-1 rounded-md border border-amber-200">
        <Clock className="w-3.5 h-3.5 text-amber-600" />
        {row.hora_estimada}
      </span>
    )},
    { key: 'visitante', header: 'Visitante Citado', accessor: (row: CitaPrevia) => (
      <div className="flex items-center gap-3">
        {row.foto_url && (
          <img src={row.foto_url} alt={row.visitante_nombre} className="w-9 h-9 rounded-full object-cover border border-slate-300" />
        )}
        <div>
          <div className="font-semibold text-slate-900">{row.visitante_nombre}</div>
          <div className="text-xs text-slate-500 font-mono">
            {row.tipo_documento}-{row.dni} · {row.telefono}
          </div>
        </div>
      </div>
    )},
    { key: 'destino', header: 'Destino y Funcionario', accessor: (row: CitaPrevia) => (
      <div>
        <div className="text-xs font-bold text-slate-800">{row.departamento}</div>
        <div className="text-xs text-slate-500 flex items-center gap-1">
          <User className="w-3 h-3 text-slate-400" /> {row.anfitrion}
        </div>
      </div>
    )},
    { key: 'motivo', header: 'Motivo / Asunto', accessor: (row: CitaPrevia) => (
      <span className="text-xs text-slate-600 max-w-xs truncate" title={row.motivo}>{row.motivo}</span>
    )},
    { key: 'modalidad', header: 'Modalidad', accessor: (row: CitaPrevia) => (
      row.tipo_ingreso === 'VEHICULAR' ? (
        <span className="inline-flex items-center gap-1 text-xs font-medium text-amber-800 bg-amber-100/70 px-2 py-0.5 rounded border border-amber-200">
          <Car className="w-3.5 h-3.5 text-amber-700" /> {row.placa || 'Vehicular'}
        </span>
      ) : (
        <span className="inline-flex items-center gap-1 text-xs text-slate-600">
          <User className="w-3.5 h-3.5 text-slate-400" /> Peatonal
        </span>
      )
    )},
  ];

  const handleCreateVIP = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!sedeActiva?.id) return;
    if (!vipDni.trim() || !vipNombre.trim() || !vipCargo.trim()) {
      setErrorToast('Complete cédula, nombre y cargo institucional.');
      setTimeout(() => setErrorToast(null), 4000);
      return;
    }
    setVipSubmitting(true);
    try {
      await createVIP(sedeActiva.id, {
        tipo_documento: vipTipoDoc,
        dni: vipDni.trim(),
        nombre_completo: vipNombre.trim(),
        cargo_institucional: vipCargo.trim(),
        telefono_e164: vipTelefono.trim() || undefined,
        carnet_id: vipCarnetId || undefined,
      });
      setIsVIPModalOpen(false);
      setVipDni('');
      setVipNombre('');
      setVipCargo('');
      setVipTelefono('');
      setVipCarnetId('');
      setSuccessToast('Autoridad VIP registrada con carnet permanente.');
      setTimeout(() => setSuccessToast(null), 4000);
      await loadReceptionData();
    } catch (err: any) {
      const msg = err?.response?.data?.error?.message || err?.response?.data?.detail || 'No se pudo registrar la autoridad VIP.';
      setErrorToast(msg);
      setTimeout(() => setErrorToast(null), 5000);
    } finally {
      setVipSubmitting(false);
    }
  };

  const handleIngresoDirectoVIP = async (vip: AutoridadVIP) => {
    if (!sedeActiva?.id) return;
    setVipActionLoadingId(vip.id);
    try {
      await ingresoDirectoVIP(sedeActiva.id, vip.id, {
        tipo_ingreso: 'PEATONAL',
      });
      setSuccessToast(`Pase directo registrado para ${vip.cargo_institucional} ${vip.nombre_completo}.`);
      setTimeout(() => setSuccessToast(null), 4000);
      await loadReceptionData();
    } catch (err: any) {
      const msg = err?.response?.data?.error?.message || err?.response?.data?.detail || 'No se pudo registrar el pase directo.';
      setErrorToast(msg);
      setTimeout(() => setErrorToast(null), 5000);
    } finally {
      setVipActionLoadingId(null);
    }
  };

  const handleSalidaDirectaVIP = async (vip: AutoridadVIP) => {
    if (!sedeActiva?.id) return;
    setVipActionLoadingId(vip.id);
    try {
      await salidaDirectaVIP(sedeActiva.id, vip.id);
      setSuccessToast(`Salida directa registrada para ${vip.cargo_institucional} ${vip.nombre_completo}.`);
      setTimeout(() => setSuccessToast(null), 4000);
      await loadReceptionData();
    } catch (err: any) {
      const msg = err?.response?.data?.error?.message || err?.response?.data?.detail || 'No se pudo registrar la salida directa.';
      setErrorToast(msg);
      setTimeout(() => setErrorToast(null), 5000);
    } finally {
      setVipActionLoadingId(null);
    }
  };

  const handleDeleteVIP = async (vip: AutoridadVIP) => {
    if (!sedeActiva?.id) return;
    setVipActionLoadingId(vip.id);
    try {
      await deleteVIP(sedeActiva.id, vip.id);
      setSuccessToast(`Perfil VIP de ${vip.nombre_completo} retirado.`);
      setTimeout(() => setSuccessToast(null), 4000);
      await loadReceptionData();
    } catch (err: any) {
      const msg = err?.response?.data?.error?.message || err?.response?.data?.detail || 'No se pudo retirar el perfil VIP.';
      setErrorToast(msg);
      setTimeout(() => setErrorToast(null), 5000);
    } finally {
      setVipActionLoadingId(null);
    }
  };

  const vipsFiltrados = vips.filter((v) => {
    const q = searchTerm.trim().toLowerCase();
    if (!q) return true;
    return (
      v.nombre_completo.toLowerCase().includes(q) ||
      v.cargo_institucional.toLowerCase().includes(q) ||
      v.dni.toLowerCase().includes(q) ||
      (v.carnet_permanente_numero || '').toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-6">
      {successToast && (
        <div className="fixed top-20 right-6 z-50 flex items-center gap-2 px-4 py-3 bg-emerald-600 text-white rounded-xl shadow-lg border border-emerald-500 animate-in fade-in slide-in-from-top-4 duration-200 text-sm font-medium">
          <CheckCircle className="w-5 h-5 flex-shrink-0" />
          <span>{successToast}</span>
        </div>
      )}
      {errorToast && (
        <div className="fixed top-20 right-6 z-50 flex items-center gap-2 px-4 py-3 bg-red-600 text-white rounded-xl shadow-lg border border-red-500 animate-in fade-in slide-in-from-top-4 duration-200 text-sm font-medium">
          <AlertTriangle className="w-5 h-5 flex-shrink-0" />
          <span>{errorToast}</span>
        </div>
      )}

      <div
        className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-6 rounded-2xl border shadow-sm"
        style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
      >
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-bold flex items-center gap-2" style={{ color: 'var(--color-text-primary)' }}>
              <UserCheck className="w-6 h-6" style={{ color: 'var(--color-primary)' }} /> Recepción y Control de Acceso
            </h2>
            <Badge variant="info">{sedeActiva?.codigo || 'HV-CEN'}</Badge>
          </div>
          <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            Registro inteligente con autocompletado por Cédula, detección de Citas Previas y asignación de carnets.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {canCheckOut && visitas.filter((v) => v.estado === 'EN_INSTALACIONES').length > 0 && (
            <Button
              variant="secondary"
              size="lg"
              leftIcon={<LogOut className="w-4 h-4" />}
              onClick={() => {
                const activas = visitas.filter((v) => v.estado === 'EN_INSTALACIONES');
                setCierreIds(activas.map((v) => v.id));
                setIsCierreJornadaOpen(true);
              }}
            >
              Cierre Jornada ({visitas.filter((v) => v.estado === 'EN_INSTALACIONES').length})
            </Button>
          )}
          {canCheckIn && (
            <Button
              variant="primary"
              size="lg"
              leftIcon={<Plus className="w-5 h-5" />}
              onClick={() => {
                resetForm();
                loadReceptionData();
                setIsCheckInOpen(true);
              }}
              className="shadow-md"
            >
              Nuevo Check-in (F2)
            </Button>
          )}
        </div>
      </div>

      {/* Escáner Rápido QR (Cita Pre-Registrada o Carnet de Salida) */}
      <Card className="p-3.5 border-dashed border-2" style={{ borderColor: 'var(--color-border)' }}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const raw = qrScanInput.trim().toUpperCase();
            if (!raw) return;
            // 1. Buscar cita pre-registrada por código VIS-...
            const citaByCode = citas.find(
              (c) => c.estado === 'PENDIENTE' && (raw === c.id.toUpperCase() || raw.includes(c.dni.toUpperCase()))
            );
            // También buscar por codigo_visita en citas cargadas o recargar
            if (raw.startsWith('VIS-') || citaByCode) {
              const target = citaByCode || citas.find((c) => c.estado === 'PENDIENTE' && (c as any).codigo_visita === raw);
              if (target) {
                setQrScanInput('');
                handleSelectCitaDirecta(target);
                setSuccessToast(`Cita detectada. Carnet autoasignado: ${carnetsDisponibles[0]?.numero || 'Manual'}.`);
                setTimeout(() => setSuccessToast(null), 3500);
                return;
              }
            }
            // 2. Buscar visita activa por QR de carnet (CARNET:ADM-001 o ADM-001) para salida sin cédula
            const carnetCode = raw.replace(/^CARNET:/, '').trim();
            const activeByCarnet = visitas.find(
              (v) => v.estado === 'EN_INSTALACIONES' && v.carnet_numero.toUpperCase() === carnetCode
            );
            if (activeByCarnet) {
              setQrScanInput('');
              openCheckOutModal(activeByCarnet);
              return;
            }
            setErrorToast(`No se encontró cita pendiente ni visita activa con el código "${raw}".`);
            setTimeout(() => setErrorToast(null), 4000);
          }}
          className="flex flex-col sm:flex-row items-center gap-2"
        >
          <div className="flex items-center gap-2 text-xs font-bold shrink-0" style={{ color: 'var(--color-primary)' }}>
            <QrCode className="w-4 h-4" /> Escáner QR Rápido:
          </div>
          <div className="flex-1 w-full">
            <Input
              placeholder="Escanee QR de Cita (VIS-...) para autoasignar carnet o QR de Carnet (CARNET:...) para salida..."
              value={qrScanInput}
              onChange={(e) => setQrScanInput(e.target.value)}
            />
          </div>
          <Button type="submit" variant="secondary" size="sm" className="whitespace-nowrap shrink-0">
            Procesar QR
          </Button>
        </form>
      </Card>

      <Card className="p-4">
        <div className="flex flex-col sm:flex-row items-center justify-between gap-3">
          <div className="w-full sm:w-96">
            <Input
              placeholder="Buscar por DNI, Nombre, Carnet o Código..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              leftIcon={<Search className="w-4 h-4 text-slate-400" />}
            />
          </div>

          <div className="flex flex-wrap gap-1.5 w-full sm:w-auto">
            <button
              onClick={() => setFiltroEstado('EN_INSTALACIONES')}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors flex items-center gap-1.5 ${
                filtroEstado === 'EN_INSTALACIONES'
                  ? 'bg-blue-600 text-white shadow-sm'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              <span>🏢 En Instalaciones</span>
              <span className="bg-white/20 px-1.5 py-0.2 rounded-full text-[11px]">
                {visitas.filter((v) => v.estado === 'EN_INSTALACIONES').length}
              </span>
            </button>

            <button
              onClick={() => {
                setFiltroEstado('CITAS_HOY');
                loadReceptionData();
              }}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors flex items-center gap-1.5 ${
                filtroEstado === 'CITAS_HOY'
                  ? 'bg-amber-600 text-white shadow-sm'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              <Calendar className="w-3.5 h-3.5" />
              <span>Citas Programadas Hoy</span>
              <span className="bg-amber-200 text-amber-900 px-1.5 py-0.2 rounded-full text-[11px] font-bold">
                {citas.filter((c) => c.estado === 'PENDIENTE').length}
              </span>
            </button>

            <button
              onClick={() => {
                setFiltroEstado('VIP');
                loadReceptionData();
              }}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors flex items-center gap-1.5 ${
                filtroEstado === 'VIP'
                  ? 'bg-amber-600 text-white shadow-sm'
                  : 'bg-amber-50 text-amber-800 hover:bg-amber-100 border border-amber-200'
              }`}
            >
              <Star className="w-3.5 h-3.5" />
              <span>Autoridades / Pase Directo</span>
              <span className="bg-amber-200 text-amber-900 px-1.5 py-0.2 rounded-full text-[11px] font-bold">
                {vips.length}
              </span>
            </button>

            <button
              onClick={() => setFiltroEstado('FINALIZADA')}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                filtroEstado === 'FINALIZADA'
                  ? 'bg-blue-600 text-white shadow-sm'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              Finalizadas
            </button>

            <button
              onClick={() => setFiltroEstado('TODOS')}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                filtroEstado === 'TODOS'
                  ? 'bg-blue-600 text-white shadow-sm'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              Todas
            </button>
          </div>
        </div>
      </Card>

      {filtroEstado === 'VIP' ? (
        <div className="space-y-4">
          <div className="bg-amber-50 border border-amber-200 p-4 rounded-xl flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-amber-950">
            <div className="flex items-center gap-2.5">
              <Star className="w-5 h-5 text-amber-600 flex-shrink-0" />
              <span>
                <strong>Autoridades / Acceso Directo VIP:</strong> Ministros, Presidentes y altas autoridades pre-registradas con carnet permanente. Ingresan o salen con <strong>1 clic</strong> sin llenar planilla en recepción.
              </span>
            </div>
            {canCheckIn && (
              <Button
                variant="primary"
                size="sm"
                leftIcon={<Plus className="w-4 h-4" />}
                onClick={() => setIsVIPModalOpen(true)}
              >
                Registrar Autoridad / VIP
              </Button>
            )}
          </div>

          {vipsFiltrados.length === 0 ? (
            <Card className="p-8 text-center text-sm text-slate-500">
              No hay autoridades VIP registradas en esta sede. Use "Registrar Autoridad / VIP" para agregar una y asignarle su carnet permanente.
            </Card>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {vipsFiltrados.map((vip) => (
                <Card key={vip.id} className="p-4 border border-slate-200 flex flex-col justify-between gap-3 shadow-sm">
                  <div className="space-y-1.5">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span className="inline-flex items-center gap-1 text-[11px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-amber-100 text-amber-900">
                          <Star className="w-3 h-3" /> {vip.cargo_institucional}
                        </span>
                        <h3 className="text-sm font-bold text-slate-900 mt-1">{vip.nombre_completo}</h3>
                      </div>
                      <Badge variant={vip.en_instalaciones ? 'success' : 'neutral'} size="sm">
                        {vip.en_instalaciones ? 'En Sede' : 'Fuera'}
                      </Badge>
                    </div>

                    <div className="text-xs text-slate-500 font-mono">
                      {vip.tipo_documento}-{vip.dni}
                      {vip.telefono_e164 ? ` · ${vip.telefono_e164}` : ''}
                    </div>

                    <div className="flex items-center gap-1.5 text-xs pt-1">
                      <CreditCard className="w-3.5 h-3.5 text-amber-600" />
                      <span className="text-slate-600">Carnet Permanente:</span>
                      <span className="font-mono font-bold text-slate-900">
                        {vip.carnet_permanente_numero || 'Sin asignar'}
                      </span>
                    </div>
                  </div>

                  <div className="flex items-center justify-between gap-2 pt-2 border-t border-slate-100">
                    {vip.en_instalaciones ? (
                      canCheckOut && (
                        <Button
                          variant="secondary"
                          size="sm"
                          leftIcon={<LogOut className="w-3.5 h-3.5" />}
                          isLoading={vipActionLoadingId === vip.id}
                          onClick={() => handleSalidaDirectaVIP(vip)}
                        >
                          Salida Directa
                        </Button>
                      )
                    ) : (
                      canCheckIn && (
                        <Button
                          variant="primary"
                          size="sm"
                          leftIcon={<ArrowRight className="w-3.5 h-3.5" />}
                          isLoading={vipActionLoadingId === vip.id}
                          onClick={() => handleIngresoDirectoVIP(vip)}
                        >
                          Pase Directo
                        </Button>
                      )
                    )}
                    {canCheckIn && !vip.en_instalaciones && (
                      <button
                        type="button"
                        onClick={() => handleDeleteVIP(vip)}
                        disabled={vipActionLoadingId === vip.id}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 transition-colors"
                        title="Retirar perfil VIP y liberar carnet"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    )}
                  </div>
                </Card>
              ))}
            </div>
          )}
        </div>
      ) : filtroEstado === 'CITAS_HOY' ? (
        <div className="space-y-4">
          <div className="bg-amber-50 border border-amber-200 p-4 rounded-xl flex items-center justify-between text-xs text-amber-900">
            <div className="flex items-center gap-2">
              <Calendar className="w-5 h-5 text-amber-600 flex-shrink-0" />
              <span>
                <strong>Bandeja de Citas Previas Confirmadas:</strong> Al llegar el visitante, haz clic en <strong>"⚡ Registrar Llegada"</strong> para cargar automáticamente todos sus datos sin tener que escribirlos de nuevo.
              </span>
            </div>
          </div>

          <Card className="overflow-hidden p-0 border-slate-200 shadow-sm">
            <DataTable
              columns={citaColumns}
              data={citasPendientes}
              keyAccessor="id"
              searchable={false}
              actions={{
                render: (row: CitaPrevia) => (
                  canCheckIn && (
                    <Button
                      variant="primary"
                      size="sm"
                      leftIcon={<Sparkles className="w-3.5 h-3.5 text-amber-200" />}
                      onClick={() => handleSelectCitaDirecta(row)}
                      className="bg-amber-600 hover:bg-amber-700 text-white shadow-sm"
                    >
                      Registrar Llegada
                    </Button>
                  )
                ),
              }}
              emptyMessage="No hay citas pendientes con ese criterio."
            />
          </Card>
        </div>
      ) : (
        <Card className="overflow-hidden p-0 border-slate-200 shadow-sm">
          <DataTable
            columns={visitaColumns}
            data={visitasFiltradas}
            keyAccessor="id"
            searchable={false}
            actions={{
              render: (row: VisitaRow) => (
                <div className="flex items-center gap-1.5 justify-end">
                  <Button
                    variant="ghost"
                    size="sm"
                    leftIcon={<Eye className="w-3.5 h-3.5 text-slate-600" />}
                    onClick={() => setSelectedVisitaDetalle(row)}
                    title="Ver detalle de visita y destino"
                  >
                    Detalle
                  </Button>
                  {canCheckOut && row.estado === 'EN_INSTALACIONES' && (
                    <Button
                      variant="outline"
                      size="sm"
                      leftIcon={<LogOut className="w-3.5 h-3.5 text-red-600" />}
                      onClick={() => openCheckOutModal(row)}
                      title="Devolver carnet y registrar salida"
                    >
                      Salida
                    </Button>
                  )}
                </div>
              ),
            }}
            emptyMessage="No se encontraron visitas registradas con el criterio de búsqueda."
          />
        </Card>
      )}

      <Modal
        isOpen={isCheckInOpen}
        onClose={() => setIsCheckInOpen(false)}
        title={step === 1 ? 'Paso 1: Identificación y Validación' : 'Paso 2: Destino y Asignación de Carnet'}
        size="lg"
      >
        <form onSubmit={handleSaveCheckIn} className="space-y-4">
          {errorToast && (
            <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>{errorToast}</span>
            </div>
          )}
          {step === 1 ? (
            <div className="space-y-4">
              {citas.filter((c) => c.estado === 'PENDIENTE').length > 0 && (
                <div className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                  <p className="text-xs font-bold text-slate-600 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                    <Calendar className="w-4 h-4 text-amber-600" /> Citas de Hoy (Clic para Autocompletar):
                  </p>
                  <div className="flex flex-wrap gap-2">
                    {citas
                      .filter((c) => c.estado === 'PENDIENTE')
                      .map((c) => (
                        <button
                          key={c.id}
                          type="button"
                          onClick={() => handleDniSearch(c.dni)}
                          className="px-2.5 py-1 text-xs bg-white rounded-lg border border-slate-300 hover:border-amber-500 hover:bg-amber-50 text-left transition-colors flex items-center gap-1.5 shadow-2xs"
                        >
                          <span className="font-mono text-amber-700 font-bold">{c.hora_estimada}</span>
                          <span className="font-semibold text-slate-800">{c.visitante_nombre.split(' ')[0]} {c.visitante_nombre.split(' ')[1] || ''}</span>
                          <span className="text-slate-400 font-mono text-[11px]">({c.dni})</span>
                        </button>
                      ))}
                  </div>
                </div>
              )}

              <div className="grid grid-cols-3 gap-2">
                <Select
                  label="Tipo"
                  value={tipoDoc}
                  onChange={(value) => setTipoDoc(value as any)}
                  options={TIPO_DOC_OPTS}
                />
                <div className="col-span-2">
                  <Input
                    label="Número de Cédula / DNI"
                    placeholder="Escriba la cédula (Ej. 18452981)"
                    value={dni}
                    onChange={(e) => handleDniSearch(e.target.value)}
                    required
                    autoFocus
                  />
                </div>
              </div>

              {citaDetectada && (
                <div className="p-3.5 bg-amber-50 border border-amber-300 rounded-xl space-y-2 animate-in fade-in duration-200">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-amber-900 flex items-center gap-1.5">
                      <Sparkles className="w-4 h-4 text-amber-600" />
                      🎯 Cita Previa Confirmada ({citaDetectada.hora_estimada})
                    </span>
                    <Badge variant="warning">Pre-Registrado</Badge>
                  </div>
                  <div className="text-xs text-amber-800 space-y-0.5">
                    <div>
                      <strong>Destino:</strong> {citaDetectada.departamento} · Anfitrión: <strong>{citaDetectada.anfitrion}</strong>
                    </div>
                    <div>
                      <strong>Motivo:</strong> {citaDetectada.motivo}
                    </div>
                    {citaDetectada.tipo_ingreso === 'VEHICULAR' && (
                      <div className="text-amber-900 font-medium flex items-center gap-1">
                        <Car className="w-3.5 h-3.5" /> Vehículo Placa: {citaDetectada.placa} (Puesto sugerido: {citaDetectada.puesto_sugerido})
                      </div>
                    )}
                  </div>
                  <div className="pt-1 flex justify-end">
                    <Button
                      type="button"
                      variant="primary"
                      size="sm"
                      onClick={() => setStep(2)}
                      className="bg-amber-600 hover:bg-amber-700 text-white text-xs font-semibold"
                    >
                      Aceptar Cita y Asignar Carnet ➔
                    </Button>
                  </div>
                </div>
              )}

              {visitanteHistoricoDetectado && !citaDetectada && (
                <div className="p-3 bg-blue-50 border border-blue-200 rounded-xl flex items-center gap-2.5 text-xs text-blue-900 animate-in fade-in duration-200">
                  <ShieldCheck className="w-5 h-5 text-blue-600 flex-shrink-0" />
                  <div>
                    <strong>Visitante Frecuente Identificado:</strong> Los datos personales y fotografía se han autocompletado desde el expediente central.
                  </div>
                </div>
              )}

              {!citaDetectada && !visitanteHistoricoDetectado && dni.length >= 6 && (
                <div className="p-2.5 bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-500 flex items-center gap-1.5">
                  <User className="w-4 h-4 text-slate-400" />
                  <span>Nuevo Visitante: Complete el nombre y foto para su primer registro.</span>
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <Input
                  label="Nombre y Apellido"
                  placeholder="Ej. Carlos Mendoza"
                  value={nombre}
                  onChange={(e) => setNombre(e.target.value)}
                  required
                />
                <Input
                  label="Teléfono Móvil (WhatsApp)"
                  placeholder="+58 412 1234567"
                  value={telefono}
                  onChange={(e) => setTelefono(e.target.value)}
                />
              </div>

              <div className="p-3.5 bg-slate-50 rounded-xl border border-slate-200 space-y-3">
                <div className="flex items-center justify-between">
                  <label className="text-xs font-bold text-slate-700 uppercase tracking-wider flex items-center gap-1.5">
                    <Camera className="w-4 h-4 text-primary" /> Fotografía Facial (Opcional)
                  </label>
                  <div className="flex items-center gap-1.5">
                    {fotoEnArchivo && (
                      <span className="text-[11px] font-semibold text-emerald-700 bg-emerald-100 px-2 py-0.5 rounded-full flex items-center gap-1">
                        <Check className="w-3 h-3" /> Foto en Archivo
                      </span>
                    )}
                    {fotoOmitida && (
                      <span className="text-[11px] font-semibold text-slate-600 bg-slate-200 px-2 py-0.5 rounded-full flex items-center gap-1">
                        <CameraOff className="w-3 h-3 text-slate-500" /> Sin Foto
                      </span>
                    )}
                  </div>
                </div>

                <input
                  type="file"
                  ref={fileInputRef}
                  onChange={handleFileUpload}
                  accept="image/*"
                  className="hidden"
                />

                {fotoPreview && !mostrarCamaraManual ? (
                  <div className="flex items-center gap-4 bg-white p-3 rounded-lg border border-slate-200">
                    <img
                      src={fotoPreview}
                      alt="Captura"
                      className="w-20 h-20 rounded-xl object-cover border border-slate-300 shadow-xs"
                    />
                    <div className="space-y-1">
                      <span className="text-xs font-semibold text-emerald-600 flex items-center gap-1">
                        <CheckCircle className="w-3.5 h-3.5" />
                        {fotoEnArchivo ? 'Fotografía Biométrica Existente' : 'Fotografía Cargada'}
                      </span>
                      <p className="text-[11px] text-slate-500">
                        {fotoEnArchivo
                          ? 'Foto activa del visitante en el expediente. No es necesario volver a tomarla.'
                          : 'Foto lista para el registro del visitante.'}
                      </p>
                      <div className="flex flex-wrap items-center gap-2 pt-1">
                        <button
                          type="button"
                          onClick={() => {
                            setMostrarCamaraManual(true);
                            setFotoBlob(null);
                            setFotoOmitida(false);
                          }}
                          className="text-xs text-blue-600 hover:underline flex items-center gap-1 font-medium"
                        >
                          <RotateCcw className="w-3 h-3" /> Tomar nueva con cámara
                        </button>
                        <span className="text-slate-300 text-xs">|</span>
                        <button
                          type="button"
                          onClick={() => fileInputRef.current?.click()}
                          className="text-xs text-slate-600 hover:underline flex items-center gap-1 font-medium"
                        >
                          <Upload className="w-3 h-3" /> Subir archivo
                        </button>
                        <span className="text-slate-300 text-xs">|</span>
                        <button
                          type="button"
                          onClick={handleOmitirFoto}
                          className="text-xs text-red-500 hover:underline flex items-center gap-1"
                        >
                          <CameraOff className="w-3 h-3" /> Omitir foto
                        </button>
                      </div>
                    </div>
                  </div>
                ) : fotoOmitida ? (
                  <div className="p-3 bg-white rounded-lg border border-slate-200 flex items-center justify-between">
                    <div className="flex items-center gap-3 text-xs text-slate-600">
                      <div className="w-12 h-12 rounded-xl bg-slate-100 flex items-center justify-center text-slate-400">
                        <CameraOff className="w-6 h-6" />
                      </div>
                      <div>
                        <span className="font-semibold text-slate-800 block">Fotografía Omitida</span>
                        <span className="text-slate-500 text-[11px]">
                          Registro sin cámara física. Puede completarse el check-in inmediatamente.
                        </span>
                      </div>
                    </div>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => {
                          setFotoOmitida(false);
                          setMostrarCamaraManual(true);
                        }}
                        className="px-2.5 py-1 text-xs font-medium text-blue-600 bg-blue-50 hover:bg-blue-100 rounded-lg transition-colors flex items-center gap-1"
                      >
                        <Camera className="w-3.5 h-3.5" /> Usar Cámara
                      </button>
                      <button
                        type="button"
                        onClick={() => fileInputRef.current?.click()}
                        className="px-2.5 py-1 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg transition-colors flex items-center gap-1"
                      >
                        <Upload className="w-3.5 h-3.5" /> Subir
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="space-y-3">
                    <div className="max-w-md mx-auto">
                      <WebcamCapture onCapture={handleCapturePhoto} facingMode="user" />
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-200 text-xs">
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => fileInputRef.current?.click()}
                          className="px-2.5 py-1 text-xs text-slate-600 bg-white border border-slate-300 hover:bg-slate-50 rounded-lg transition-colors flex items-center gap-1 font-medium"
                        >
                          <Upload className="w-3.5 h-3.5 text-slate-500" /> Subir foto desde archivo
                        </button>
                        {fotoEnArchivo && (
                          <button
                            type="button"
                            onClick={() => setMostrarCamaraManual(false)}
                            className="px-2.5 py-1 text-xs text-blue-600 hover:underline"
                          >
                            Mantener foto de archivo
                          </button>
                        )}
                      </div>

                      <button
                        type="button"
                        onClick={handleOmitirFoto}
                        className="px-3 py-1 text-xs text-slate-700 bg-slate-200 hover:bg-slate-300 font-semibold rounded-lg transition-colors flex items-center gap-1"
                        title="Omitir toma de fotografía si no hay cámara disponible"
                      >
                        <CameraOff className="w-3.5 h-3.5 text-slate-600" /> Omitir Foto (Sin Cámara)
                      </button>
                    </div>
                  </div>
                )}
              </div>

              <div className="flex justify-end pt-2">
                <Button
                  type="button"
                  variant="primary"
                  onClick={() => {
                    if (dni && nombre) {
                      if (!departamento && departamentos.length > 0) {
                        setDepartamento(departamentos[0].nombre);
                      }
                      setStep(2);
                    }
                  }}
                  disabled={!dni || !nombre}
                  rightIcon={<ArrowRight className="w-4 h-4" />}
                >
                  Continuar al Paso 2
                </Button>
              </div>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="p-3 bg-blue-50/70 rounded-xl border border-blue-200 flex items-center justify-between text-xs">
                <div className="flex items-center gap-3">
                  {fotoPreview ? (
                    <img
                      src={fotoPreview}
                      alt={nombre}
                      className="w-10 h-10 rounded-full object-cover border border-blue-300"
                    />
                  ) : (
                    <div className="w-10 h-10 rounded-full bg-blue-100 border border-blue-200 flex items-center justify-center text-blue-700 font-bold text-xs">
                      {nombre ? nombre.slice(0, 2).toUpperCase() : <User className="w-5 h-5" />}
                    </div>
                  )}
                  <div>
                    <span className="font-bold text-blue-950 text-sm block">{nombre}</span>
                    <span className="text-blue-700 font-mono">
                      {tipoDoc}-{dni} {telefono && `· ${telefono}`}
                    </span>
                    {sedeActiva && (
                      <span className="text-blue-800 font-semibold flex items-center gap-1 mt-0.5">
                        <MapPin className="w-3 h-3" /> Sede: {sedeActiva.codigo} - {sedeActiva.nombre}
                      </span>
                    )}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setStep(1)}
                  className="text-blue-600 font-semibold hover:underline text-xs"
                >
                  Modificar
                </button>
              </div>

              {citaDetectada && (
                <div className="p-2.5 bg-amber-50 rounded-lg border border-amber-200 text-xs text-amber-900 flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-amber-600 flex-shrink-0" />
                  <span>
                    Destino autocompletado según cita previa con <strong>{citaDetectada.anfitrion}</strong>.
                  </span>
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <Select
                  label="Departamento Destino"
                  value={departamento}
                  onChange={(value) => setDepartamento(value)}
                  options={departamentos.map(d => ({ value: d.nombre, label: d.nombre }))}
                />
                <Input
                  label="Funcionario Anfitrión"
                  placeholder="Nombre de quien recibe"
                  value={anfitrion}
                  onChange={(e) => setAnfitrion(e.target.value)}
                  required
                />
              </div>

              {!citaDetectada && (
                <div className="space-y-3">
                  <Select
                    label="Motivo / Tipo de Visita"
                    value={motivoCategoria}
                    onChange={(val) => {
                      const cat = val as 'EMPRESA' | 'PERSONAL' | 'MEDICA' | 'EX_TRABAJADOR' | 'JUBILADO';
                      setMotivoCategoria(cat);
                      if (cat === 'EMPRESA' && empresas.length === 0 && sedeActiva?.id) {
                        listEmpresas(sedeActiva.id).then((l) => setEmpresas(Array.isArray(l) ? l : [])).catch(() => {});
                      }
                    }}
                    options={[
                      { value: 'PERSONAL', label: 'Motivos Personales' },
                      { value: 'EMPRESA', label: 'Representando a una Empresa' },
                      { value: 'MEDICA', label: 'Visita Médica (Familiar de Empleado)' },
                      { value: 'EX_TRABAJADOR', label: 'Ex-Trabajador (Talento Humano)' },
                      { value: 'JUBILADO', label: 'Jubilado / Pensionado' },
                    ]}
                  />

                  {motivoCategoria === 'EMPRESA' && (
                    <div className="p-3 bg-slate-50 rounded-xl border border-slate-200 space-y-2">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-semibold text-slate-700">Empresa que Representa *</span>
                        <button
                          type="button"
                          onClick={() => setShowNewEmpresa((s) => !s)}
                          className="text-[11px] font-semibold text-blue-600 hover:underline"
                        >
                          {showNewEmpresa ? 'Cancelar' : '+ Registrar nueva empresa'}
                        </button>
                      </div>

                      {!showNewEmpresa ? (
                        <Select
                          label="Seleccionar Empresa"
                          value={empresaId}
                          onChange={(val) => {
                            const emp = empresas.find((x) => x.id === val);
                            setEmpresaId(val);
                            setEmpresaNombre(emp ? emp.nombre : '');
                          }}
                          options={
                            empresas.length > 0
                              ? [
                                  { value: '', label: '-- Seleccione una empresa --' },
                                  ...empresas.map((em) => ({
                                    value: em.id,
                                    label: em.rif ? `${em.nombre} (${em.rif})` : em.nombre,
                                  })),
                                ]
                              : [{ value: '', label: 'Sin empresas registradas — cree una nueva' }]
                          }
                        />
                      ) : (
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 bg-white p-2.5 rounded-lg border border-slate-200">
                          <Input
                            label="Razón Social"
                            placeholder="Ej. Corporación C.A."
                            value={newEmpresaNombre}
                            onChange={(e) => setNewEmpresaNombre(e.target.value)}
                          />
                          <Input
                            label="RIF / NIT (Opcional)"
                            placeholder="Ej. J-12345678-9"
                            value={newEmpresaRif}
                            onChange={(e) => setNewEmpresaRif(e.target.value)}
                          />
                          <div className="sm:col-span-2">
                            <Button
                              type="button"
                              variant="secondary"
                              size="sm"
                              className="w-full"
                              onClick={async () => {
                                if (!sedeActiva?.id || !newEmpresaNombre.trim()) return;
                                try {
                                  const created = await createEmpresa(sedeActiva.id, {
                                    nombre: newEmpresaNombre,
                                    rif: newEmpresaRif,
                                  });
                                  setEmpresas((prev) => [created, ...prev]);
                                  setEmpresaId(created.id);
                                  setEmpresaNombre(created.nombre);
                                  setNewEmpresaNombre('');
                                  setNewEmpresaRif('');
                                  setShowNewEmpresa(false);
                                } catch (err: any) {
                                  const dup = err?.response?.data?.data;
                                  if (err?.response?.status === 409 && dup) {
                                    setEmpresaId(dup.id);
                                    setEmpresaNombre(dup.nombre);
                                    setShowNewEmpresa(false);
                                  }
                                }
                              }}
                            >
                              Guardar y Seleccionar Empresa
                            </Button>
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  {motivoCategoria === 'MEDICA' && (
                    <div className="grid grid-cols-2 gap-2">
                      <Input
                        label="Familiar del Empleado"
                        placeholder="Nombre del trabajador"
                        value={familiarEmpleado}
                        onChange={(e) => setFamiliarEmpleado(e.target.value)}
                        required
                      />
                      <Input
                        label="Parentesco"
                        placeholder="Ej. Cónyuge, Hijo/a"
                        value={parentesco}
                        onChange={(e) => setParentesco(e.target.value)}
                      />
                    </div>
                  )}
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <Input
                    label="Carnet Físico a Asignar"
                    placeholder={sinCarnetConductor ? 'Omitido (Conductor sin carnet)' : 'Escriba # carnet (Ej. 88 o CEN-001)'}
                    value={sinCarnetConductor ? '' : carnet}
                    onChange={(e) => setCarnet(e.target.value)}
                    list="carnets-disponibles-list"
                    disabled={sinCarnetConductor}
                    required={!sinCarnetConductor}
                  />
                  <label className="mt-1.5 flex items-center gap-2 text-xs font-semibold text-amber-800 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={sinCarnetConductor}
                      onChange={(e) => {
                        const checked = e.target.checked;
                        setSinCarnetConductor(checked);
                        if (checked) {
                          setCarnet('');
                          setTipoIngreso('VEHICULAR');
                        }
                      }}
                    />
                    <span>Conductor en área externa / estacionamiento (Sin carnet)</span>
                  </label>
                  <datalist id="carnets-disponibles-list">
                    {carnetsDisponibles.slice(0, 50).map((c) => (
                      <option key={c.id} value={c.numero} />
                    ))}
                  </datalist>
                  <p className="mt-1 text-[11px]">
                    {matchedCarnet ? (
                      <span className="text-emerald-700 font-semibold">
                        ✓ Carnet {matchedCarnet.numero} disponible
                      </span>
                    ) : carnet.trim() ? (
                      <span className="text-amber-700">
                        Se validará &quot;{carnet.trim().toUpperCase()}&quot; al confirmar
                      </span>
                    ) : (
                      <span className="text-slate-500">
                        Escriba el número directo ({carnetsDisponibles.length} disponibles)
                      </span>
                    )}
                  </p>
                </div>

                <Select
                  label="Modalidad de Ingreso"
                  value={tipoIngreso}
                  onChange={(value) => setTipoIngreso(value as any)}
                  options={TIPO_INGRESO_OPTS}
                />
              </div>

              {tipoIngreso === 'VEHICULAR' && (
                <div className="p-3 bg-amber-50/70 rounded-xl border border-amber-200 space-y-3 animate-in fade-in duration-150">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <Input
                      label="Placa del Vehículo"
                      placeholder="Ej. AB123CD"
                      value={placaVehiculo}
                      onChange={(e) => setPlacaVehiculo(e.target.value)}
                      required
                    />
                    <Select
                      label="Puesto de Estacionamiento"
                      value={puesto}
                      onChange={(value) => setPuesto(value)}
                      options={puestosDisponibles}
                    />
                  </div>
                  <VehiculoCatalogoSelector
                    sedeId={sedeActiva?.id}
                    value={marcaModelo}
                    onChange={setMarcaModelo}
                  />
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <Input
                      label="Color (Opcional)"
                      placeholder="Ej. BLANCO"
                      value={colorVehiculo}
                      onChange={(e) => setColorVehiculo(e.target.value)}
                    />
                    <div className="flex items-end pb-1">
                      <span className="text-xs text-slate-600">
                        Vehículo: <strong>{marcaModelo || 'Sin especificar'}</strong>
                      </span>
                    </div>
                  </div>
                </div>
              )}

              {/* Equipos / Pertenencias y Observaciones (Opcional) */}
              <div className="p-3 rounded-xl border border-slate-200 bg-slate-50/70 space-y-2.5">
                <Input
                  label="Equipos / Pertenencias Declaradas (Opcional)"
                  placeholder="Ej: Laptop Dell, Maletín de herramientas (separados por coma)"
                  value={equiposDeclarados}
                  onChange={(e) => setEquiposDeclarados(e.target.value)}
                />
                <div className="flex flex-wrap gap-1.5">
                  {['Laptop', 'Maletín / Herramientas', 'Cámara / Equipo Técnico', 'Tablet'].map((eq) => (
                    <button
                      key={eq}
                      type="button"
                      onClick={() =>
                        setEquiposDeclarados((prev) =>
                          prev.trim()
                            ? prev.toLowerCase().includes(eq.toLowerCase())
                              ? prev
                              : `${prev.trim()}, ${eq}`
                            : eq
                        )
                      }
                      className="text-[11px] px-2 py-0.5 rounded-md border border-slate-300 bg-white text-slate-700 hover:bg-slate-100"
                    >
                      + {eq}
                    </button>
                  ))}
                </div>
                <Input
                  label="Observaciones Adicionales de Recepción (Opcional)"
                  placeholder="Notas de acceso, autorización especial o acompañantes"
                  value={observacionesCheckIn}
                  onChange={(e) => setObservacionesCheckIn(e.target.value)}
                />
              </div>

              <div className="flex items-start gap-2 pt-1">
                <input
                  type="checkbox"
                  id="consent"
                  checked={consentimiento}
                  onChange={(e) => setConsentimiento(e.target.checked)}
                  className="mt-1 rounded text-primary focus:ring-primary"
                />
                <label htmlFor="consent" className="text-xs text-slate-500">
                  El visitante otorga consentimiento expreso para el tratamiento de datos y notificación de permanencia según Art. 60 CRBV.
                </label>
              </div>

              <div className="flex justify-between pt-3 border-t border-slate-100">
                <Button type="button" variant="secondary" onClick={() => setStep(1)}>
                  ◀ Volver al Paso 1
                </Button>
                <Button type="submit" variant="primary" isLoading={isSubmitting} leftIcon={<Check className="w-4 h-4" />}>
                  Confirmar e Ingresar Visita
                </Button>
              </div>
            </div>
          )}
        </form>
      </Modal>

      <Modal
        isOpen={!!checkOutTarget}
        onClose={() => setCheckOutTarget(null)}
        title="Registrar Salida (Check-Out)"
        size="md"
      >
        {checkOutTarget && (
          <form onSubmit={handleConfirmCheckOut} className="space-y-4">
            <div className="p-3 bg-slate-50 rounded-xl border border-slate-200 text-xs space-y-1">
              <div className="font-bold text-slate-900 text-sm">{checkOutTarget.visitante_nombre}</div>
              <div className="text-slate-600 font-mono">
                {checkOutTarget.tipo_documento}-{checkOutTarget.visitante_dni} · {checkOutTarget.codigo_visita} · Carnet{' '}
                <strong>{checkOutTarget.carnet_numero}</strong>
              </div>
              {checkOutTarget.tipo_ingreso === 'VEHICULAR' && (
                <div className="text-amber-800 font-medium">
                  Vehículo: Puesto {checkOutTarget.puesto_codigo || 'N/A'} {checkOutTarget.placa ? `(${checkOutTarget.placa})` : ''} — se liberará automáticamente.
                </div>
              )}
            </div>

            <Select
              label="Estado del Carnet al Devolver"
              value={estadoCarnetSalida}
              onChange={(val) => setEstadoCarnetSalida(val as any)}
              options={[
                { value: 'DEVUELTO', label: 'DEVUELTO (Buen estado — regresa a disponible)' },
                { value: 'EXTRAVIADO', label: 'EXTRAVIADO (Genera incidente ALTA)' },
                { value: 'DAÑADO', label: 'DAÑADO (Genera incidente MEDIA)' },
                { value: 'RETENIDO', label: 'RETENIDO (Genera incidente ALTA)' },
              ]}
            />

            {estadoCarnetSalida !== 'DEVUELTO' && (
              <Input
                label="Descripción del Incidente"
                placeholder="Detalle lo ocurrido con el carnet..."
                value={incidenteDesc}
                onChange={(e) => setIncidenteDesc(e.target.value)}
                required
              />
            )}

            <Input
              label="Observaciones de Seguridad (Opcional)"
              placeholder="Notas adicionales de salida..."
              value={obsSeguridadSalida}
              onChange={(e) => setObsSeguridadSalida(e.target.value)}
            />

            <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
              <Button type="button" variant="secondary" onClick={() => setCheckOutTarget(null)}>
                Cancelar
              </Button>
              <Button type="submit" variant="primary" isLoading={isCheckingOut} leftIcon={<LogOut className="w-4 h-4" />}>
                Confirmar Salida
              </Button>
            </div>
          </form>
        )}
      </Modal>

      <Modal
        isOpen={Boolean(selectedVisitaDetalle)}
        onClose={() => setSelectedVisitaDetalle(null)}
        title={selectedVisitaDetalle ? `Detalle de Visita — ${selectedVisitaDetalle.codigo_visita}` : 'Detalle de Visita'}
        size="md"
      >
        {selectedVisitaDetalle && (
          <div className="space-y-4 text-xs">
            <div className="p-3 bg-slate-50 rounded-xl border border-slate-200 flex items-center justify-between gap-3">
              <div className="flex items-center gap-3 min-w-0">
                <VisitanteFotoAvatar
                  sedeId={sedeActiva?.id}
                  visitanteId={selectedVisitaDetalle.visitante_id}
                  nombre={selectedVisitaDetalle.visitante_nombre}
                  size="lg"
                />
                <div className="min-w-0">
                  <div className="font-bold text-sm text-slate-900 truncate">{selectedVisitaDetalle.visitante_nombre}</div>
                  <div className="font-mono text-slate-600">
                    {selectedVisitaDetalle.tipo_documento}-{selectedVisitaDetalle.visitante_dni} · {selectedVisitaDetalle.codigo_visita}
                  </div>
                </div>
              </div>
              <Badge variant={selectedVisitaDetalle.estado === 'EN_INSTALACIONES' ? 'success' : 'neutral'}>
                {selectedVisitaDetalle.estado === 'EN_INSTALACIONES' ? 'En Sitio' : 'Finalizada'}
              </Badge>
            </div>

            <div className="p-3 bg-blue-50/70 rounded-xl border border-blue-200 grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <div className="text-[11px] uppercase font-bold text-blue-700 flex items-center gap-1">
                  <MapPin className="w-3.5 h-3.5" /> Sede
                </div>
                <div className="font-bold text-blue-950 mt-0.5">
                  {selectedVisitaDetalle.sede_codigo
                    ? `${selectedVisitaDetalle.sede_codigo} — ${selectedVisitaDetalle.sede_nombre}`
                    : selectedVisitaDetalle.sede_nombre || '—'}
                </div>
              </div>
              <div>
                <div className="text-[11px] uppercase font-bold text-blue-700 flex items-center gap-1">
                  <Building2 className="w-3.5 h-3.5" /> Departamento Destino
                </div>
                <div className="font-bold text-blue-950 mt-0.5">
                  {selectedVisitaDetalle.departamento || '—'}
                </div>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <span className="text-slate-400 block">Funcionario Anfitrión</span>
                <span className="font-semibold text-slate-800">{selectedVisitaDetalle.anfitrion || '—'}</span>
              </div>
              <div>
                <span className="text-slate-400 block">Carnet Asignado</span>
                <span className="font-mono font-bold text-slate-800">{selectedVisitaDetalle.carnet_numero}</span>
              </div>
              <div>
                <span className="text-slate-400 block">Modalidad de Ingreso</span>
                <span className="font-semibold text-slate-800">
                  {selectedVisitaDetalle.tipo_ingreso === 'VEHICULAR'
                    ? `Vehicular${selectedVisitaDetalle.placa ? ` (${selectedVisitaDetalle.placa})` : ''}${selectedVisitaDetalle.puesto_codigo ? ` · Puesto ${selectedVisitaDetalle.puesto_codigo}` : ''}`
                    : 'Peatonal'}
                </span>
              </div>
              <div>
                <span className="text-slate-400 block">Hora Entrada / Salida</span>
                <span className="font-mono text-slate-800">
                  {selectedVisitaDetalle.hora_entrada}
                  {selectedVisitaDetalle.hora_salida ? ` → ${selectedVisitaDetalle.hora_salida}` : ''}
                </span>
              </div>
            </div>

            {(selectedVisitaDetalle.motivo_categoria || selectedVisitaDetalle.empresa_procedencia || selectedVisitaDetalle.familiar_de_empleado) && (
              <div className="p-3 bg-slate-50 rounded-lg border border-slate-200 space-y-1">
                <div className="font-semibold text-slate-700">
                  Motivo: {selectedVisitaDetalle.motivo_categoria || 'PERSONAL'}
                </div>
                {selectedVisitaDetalle.empresa_procedencia && (
                  <div className="text-slate-600">Empresa: {selectedVisitaDetalle.empresa_procedencia}</div>
                )}
                {selectedVisitaDetalle.familiar_de_empleado && (
                  <div className="text-slate-600">
                    Familiar de: {selectedVisitaDetalle.familiar_de_empleado}
                    {selectedVisitaDetalle.parentesco ? ` (${selectedVisitaDetalle.parentesco})` : ''}
                  </div>
                )}
              </div>
            )}

            {selectedVisitaDetalle.observaciones_recepcion && (
              <div className="p-3 bg-slate-50 rounded-lg border border-slate-200">
                <span className="text-slate-400 block mb-0.5">Observaciones</span>
                <span className="text-slate-700">{selectedVisitaDetalle.observaciones_recepcion}</span>
              </div>
            )}

            <div className="flex justify-end pt-2 border-t border-slate-100">
              <Button type="button" variant="secondary" onClick={() => setSelectedVisitaDetalle(null)}>
                Cerrar
              </Button>
            </div>
          </div>
        )}
      </Modal>

      <Modal
        isOpen={isVIPModalOpen}
        onClose={() => setIsVIPModalOpen(false)}
        title="Registrar Autoridad / Pase Directo VIP"
        size="md"
      >
        <form onSubmit={handleCreateVIP} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <Select
              label="Tipo Doc."
              value={vipTipoDoc}
              onChange={(val) => setVipTipoDoc(val as 'V' | 'E' | 'P' | 'J')}
              options={[
                { value: 'V', label: 'V - Venezolano' },
                { value: 'E', label: 'E - Extranjero' },
                { value: 'P', label: 'P - Pasaporte' },
                { value: 'J', label: 'J - Jurídico' },
              ]}
            />
            <div className="sm:col-span-2">
              <Input
                label="Cédula / Documento"
                placeholder="Ej: 10234567"
                value={vipDni}
                onChange={(e) => setVipDni(e.target.value)}
                required
              />
            </div>
          </div>

          <Input
            label="Nombre Completo"
            placeholder="Ej: Dr. Rafael Torres"
            value={vipNombre}
            onChange={(e) => setVipNombre(e.target.value)}
            required
          />

          <Input
            label="Cargo Institucional"
            placeholder="Ej: Ministro / Presidente / Viceministro"
            value={vipCargo}
            onChange={(e) => setVipCargo(e.target.value)}
            required
          />

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Input
              label="Teléfono (Opcional)"
              placeholder="Ej: +584141234567"
              value={vipTelefono}
              onChange={(e) => setVipTelefono(e.target.value)}
            />
            <Select
              label="Carnet Permanente"
              value={vipCarnetId}
              onChange={(val) => setVipCarnetId(val)}
              options={[
                { value: '', label: '-- Asignar luego --' },
                ...carnetsDisponibles.map((c) => ({
                  value: c.id,
                  label: `Carnet ${c.numero}`,
                })),
              ]}
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setIsVIPModalOpen(false)}>
              Cancelar
            </Button>
            <Button type="submit" variant="primary" isLoading={vipSubmitting}>
              Guardar Autoridad VIP
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Cierre Masivo de Fin de Jornada */}
      <Modal
        isOpen={isCierreJornadaOpen}
        onClose={() => setIsCierreJornadaOpen(false)}
        title="Cierre Masivo de Fin de Jornada"
        size="lg"
      >
        <div className="space-y-4 text-xs">
          <p className="text-slate-600">
            Confirme la salida simultánea de las visitas activas al finalizar la jornada. Todos los carnets físicos seleccionados volverán automáticamente a estado <strong>Disponible</strong>.
          </p>
          <div className="flex items-center justify-between">
            <span className="font-bold text-slate-800">
              Seleccionadas: {cierreIds.length} de {visitas.filter((v) => v.estado === 'EN_INSTALACIONES').length}
            </span>
            <div className="flex gap-3">
              <button
                type="button"
                className="text-blue-600 font-semibold hover:underline"
                onClick={() => setCierreIds(visitas.filter((v) => v.estado === 'EN_INSTALACIONES').map((v) => v.id))}
              >
                Seleccionar todas
              </button>
              <button
                type="button"
                className="text-slate-500 hover:underline"
                onClick={() => setCierreIds([])}
              >
                Limpiar
              </button>
            </div>
          </div>

          <div className="max-h-72 overflow-y-auto divide-y border rounded-xl">
            {visitas
              .filter((v) => v.estado === 'EN_INSTALACIONES')
              .map((v) => {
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
                        <div className="font-bold text-slate-900 truncate">{v.visitante_nombre}</div>
                        <div className="text-[11px] font-mono text-slate-500">
                          {v.tipo_documento}-{v.visitante_dni} · {v.codigo_visita}
                          {v.placa ? ` · 🚗 ${v.placa}` : ''}
                        </div>
                      </div>
                    </div>
                    <Badge variant={v.carnet_numero && v.carnet_numero !== '—' ? 'info' : 'warning'} size="sm">
                      {v.carnet_numero && v.carnet_numero !== '—' ? `Carnet ${v.carnet_numero}` : 'Sin carnet'}
                    </Badge>
                  </label>
                );
              })}
          </div>

          <div className="flex justify-end gap-2 pt-2 border-t">
            <Button type="button" variant="secondary" onClick={() => setIsCierreJornadaOpen(false)}>
              Cancelar
            </Button>
            <Button
              type="button"
              variant="primary"
              disabled={cierreIds.length === 0}
              isLoading={cierreSubmitting}
              leftIcon={<LogOut className="w-4 h-4" />}
              onClick={async () => {
                if (!sedeActiva?.id || cierreIds.length === 0) return;
                setCierreSubmitting(true);
                try {
                  await salidaGrupal(sedeActiva.id, { visita_ids: cierreIds });
                  setIsCierreJornadaOpen(false);
                  await loadReceptionData();
                  setSuccessToast(`Cierre de jornada completado (${cierreIds.length} visitas finalizadas).`);
                  setTimeout(() => setSuccessToast(null), 4500);
                } catch (err: any) {
                  setErrorToast(err?.response?.data?.error?.message || 'Error al ejecutar cierre masivo.');
                  setTimeout(() => setErrorToast(null), 4500);
                } finally {
                  setCierreSubmitting(false);
                }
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

export default ReceptionPage;