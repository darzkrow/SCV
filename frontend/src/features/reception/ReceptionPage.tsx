import React, { useState, useEffect } from 'react';
import { useAuthStore } from '../../stores/authStore';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Select } from '../../components/ui/Select';
import { Badge } from '../../components/ui/Badge';
import { Modal } from '../../components/ui/Modal';
import WebcamCapture from '../../components/camera/WebcamCapture';
import { crearVisitaLocal } from '../../lib/visitaRepository';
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
} from 'lucide-react';

interface VisitaRow {
  id: string;
  codigo_visita: string;
  visitante_nombre: string;
  visitante_dni: string;
  tipo_documento: string;
  departamento: string;
  anfitrion: string;
  carnet_numero: string;
  tipo_ingreso: 'PEATONAL' | 'VEHICULAR';
  puesto_codigo?: string;
  hora_entrada: string;
  estado: 'EN_INSTALACIONES' | 'FINALIZADA';
}

interface CitaPrevia {
  id: string;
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

// TODO: Load citas from backend API
const CITAS_INICIALES: CitaPrevia[] = [];

// Define type for historical visitors (without appointment data)
interface VisitanteHistorico {
  dni: string;
  tipo_documento: 'V' | 'E' | 'J' | 'G' | 'P';
  visitante_nombre: string;
  telefono: string;
  foto_url?: string;
}

// TODO: Load visitantes historicos from backend API
const VISITANTES_HISTORICOS: VisitanteHistorico[] = [
  // Example historic visitor – remove when API is ready
  {
    dni: '19876543',
    tipo_documento: 'V',
    visitante_nombre: 'Elena Beatriz Márquez',
    telefono: '+58 414 4445566',
    foto_url:
      'https://images.unsplash.com/photo-1573496359142-b8d87734a5a2?w=150&auto=format&fit=crop&q=80',
  },
];

export const ReceptionPage: React.FC = () => {
  const { sedeActiva } = useAuthStore();
  const [searchTerm, setSearchTerm] = useState('');
  const [filtroEstado, setFiltroEstado] = useState<'EN_INSTALACIONES' | 'CITAS_HOY' | 'FINALIZADA' | 'TODOS'>('EN_INSTALACIONES');

  // Catálogo de Citas del Día
  const [citas, setCitas] = useState<CitaPrevia[]>(CITAS_INICIALES);

  // Modal de Check-in
  const [isCheckInOpen, setIsCheckInOpen] = useState(false);
  const [step, setStep] = useState<1 | 2>(1);

  // Formulario de Check-in
  const [dni, setDni] = useState('');
  const [tipoDoc, setTipoDoc] = useState<'V' | 'E' | 'J' | 'G' | 'P'>('V');
  const [nombre, setNombre] = useState('');
  const [telefono, setTelefono] = useState('');
  const [departamento, setDepartamento] = useState('Presidencia');
  const [anfitrion, setAnfitrion] = useState('');
  const [carnet, setCarnet] = useState('CEN-014');
  const [tipoIngreso, setTipoIngreso] = useState<'PEATONAL' | 'VEHICULAR'>('PEATONAL');
  const [placaVehiculo, setPlacaVehiculo] = useState('');
  const [puesto, setPuesto] = useState('A-02');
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

  // Lista de visitas activas
  const [visitas, setVisitas] = useState<VisitaRow[]>([
    {
      id: '1',
      codigo_visita: 'VIS-4A9B2C',
      visitante_nombre: 'Carlos Eduardo Mendoza',
      visitante_dni: '18.452.981',
      tipo_documento: 'V',
      departamento: 'Ingeniería y Mantenimiento',
      anfitrion: 'Ing. Roberto Silva',
      carnet_numero: 'CEN-012',
      tipo_ingreso: 'PEATONAL',
      hora_entrada: '08:15 AM',
      estado: 'EN_INSTALACIONES',
    },
    {
      id: '2',
      codigo_visita: 'VIS-7E1D8F',
      visitante_nombre: 'Mariana Coromoto Valero',
      visitante_dni: '21.094.332',
      tipo_documento: 'V',
      departamento: 'Recursos Humanos',
      anfitrion: 'Lic. Ana Martínez',
      carnet_numero: 'CEN-015',
      tipo_ingreso: 'VEHICULAR',
      puesto_codigo: 'A-04',
      hora_entrada: '09:05 AM',
      estado: 'EN_INSTALACIONES',
    },
    {
      id: '3',
      codigo_visita: 'VIS-9C3A1E',
      visitante_nombre: 'José Gregorio Hernández',
      visitante_dni: '14.887.201',
      tipo_documento: 'V',
      departamento: 'Consultoría Jurídica',
      anfitrion: 'Dra. Carmen Morales',
      carnet_numero: 'CEN-008',
      tipo_ingreso: 'PEATONAL',
      hora_entrada: '07:30 AM',
      estado: 'FINALIZADA',
    },
  ]);

  // Función para resetear el formulario de check-in
  const resetForm = () => {
    setDni('');
    setNombre('');
    setTelefono('');
    setDepartamento('Presidencia');
    setAnfitrion('');
    setCarnet('CEN-014');
    setTipoIngreso('PEATONAL');
    setPlacaVehiculo('');
    setPuesto('A-02');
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

  // Función de búsqueda y autocompletado en tiempo real por Cédula
  const handleDniSearch = (inputVal: string) => {
    setDni(inputVal);
    const cleanDni = inputVal.replace(/[^0-9]/g, '');

    if (!cleanDni || cleanDni.length < 5) {
      setCitaDetectada(null);
      setVisitanteHistoricoDetectado(false);
      return;
    }

    // 1. Buscar en Citas Previas del Día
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

    // 2. Buscar en Historial de Visitantes Registrados
    const matchHistorico = VISITANTES_HISTORICOS.find(
      (v) => v.dni.replace(/[^0-9]/g, '') === cleanDni
    );

    if (matchHistorico) {
      setCitaDetectada(null);
      setVisitanteHistoricoDetectado(true);
      setTipoDoc(matchHistorico.tipo_documento);
      setNombre(matchHistorico.visitante_nombre);
      setTelefono(matchHistorico.telefono);
      if (matchHistorico.foto_url) {
        setFotoPreview(matchHistorico.foto_url);
        setFotoEnArchivo(true);
      }
      return;
    }

    // No se encontró: visitante nuevo
    setCitaDetectada(null);
    setVisitanteHistoricoDetectado(false);
  };

  // Cargar cita directamente con 1 clic desde la bandeja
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
    setStep(2); // Salta directo al Paso 2: Asignación de Carnet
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

  const handleSaveCheckIn = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!dni || !nombre) return;

    setIsSubmitting(true);
    try {
      const now = new Date();
      const horaStr = new Intl.DateTimeFormat('es-VE', {
        hour: 'numeric',
        minute: 'numeric',
        hour12: true,
      }).format(now);

      // Guardar en la arquitectura Local-First (IndexedDB + Outbox Sync)
      await crearVisitaLocal({
        visitante_dni: `${tipoDoc}-${dni.trim()}`,
        visitante_nombre: nombre.trim(),
        carnet_numero: carnet,
        puesto_codigo: tipoIngreso === 'VEHICULAR' ? puesto : undefined,
        hora_entrada: now.toISOString(),
        sede_id: sedeActiva?.id || 'hv-cen',
        tipo_ingreso: tipoIngreso,
        numero_acompanantes: 0,
        anfitrion_nombre: anfitrion,
        foto_blob: fotoBlob || undefined,
      });

      // Crear registro en la tabla de vista rápida
      const nuevaVisita: VisitaRow = {
        id: Math.random().toString(36).substring(2, 9),
        codigo_visita: `VIS-${Math.random().toString(36).substring(2, 8).toUpperCase()}`,
        visitante_nombre: nombre.trim(),
        visitante_dni: dni.trim(),
        tipo_documento: tipoDoc,
        departamento,
        anfitrion,
        carnet_numero: carnet,
        tipo_ingreso: tipoIngreso,
        puesto_codigo: tipoIngreso === 'VEHICULAR' ? puesto : undefined,
        hora_entrada: horaStr,
        estado: 'EN_INSTALACIONES',
      };

      setVisitas([nuevaVisita, ...visitas]);

      // Si correspondía a una cita previa, marcarla como REGISTRADA
      if (citaDetectada) {
        setCitas(citas.map((c) => (c.id === citaDetectada.id ? { ...c, estado: 'REGISTRADA' } : c)));
      }

      setSuccessToast(`¡Ingreso registrado exitosamente! Carnet ${carnet} asignado.`);
      setTimeout(() => setSuccessToast(null), 4500);

      setIsCheckInOpen(false);
      resetForm();
    } catch (err) {
      console.error('Error registrando check-in:', err);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleCheckOut = (id: string, carnetNum: string) => {
    setVisitas(visitas.map((v) => (v.id === id ? { ...v, estado: 'FINALIZADA' } : v)));
    setSuccessToast(`Salida registrada. Carnet ${carnetNum} devuelto al casillero.`);
    setTimeout(() => setSuccessToast(null), 4000);
  };

  // Filtros de tabla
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

  return (
    <div className="space-y-6">
      {/* Toast de Éxito */}
      {successToast && (
        <div className="fixed top-20 right-6 z-50 flex items-center gap-2 px-4 py-3 bg-emerald-600 text-white rounded-xl shadow-lg border border-emerald-500 animate-in fade-in slide-in-from-top-4 duration-200 text-sm font-medium">
          <CheckCircle className="w-5 h-5 flex-shrink-0" />
          <span>{successToast}</span>
        </div>
      )}

      {/* Cabecera de Recepción */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
              <UserCheck className="w-6 h-6 text-primary" /> Recepción y Control de Acceso
            </h2>
            <Badge variant="info">{sedeActiva?.codigo || 'HV-CEN'}</Badge>
          </div>
          <p className="text-xs text-slate-500">
            Registro inteligente con autocompletado por Cédula, detección de Citas Previas y asignación de carnets.
          </p>
        </div>

        <Button
          variant="primary"
          size="lg"
          leftIcon={<Plus className="w-5 h-5" />}
          onClick={() => {
            resetForm();
            setIsCheckInOpen(true);
          }}
          className="shadow-md"
        >
          Nuevo Check-in (F2)
        </Button>
      </div>

      {/* Barra de Filtros y Selector de Vista */}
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
              onClick={() => setFiltroEstado('CITAS_HOY')}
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

      {/* Contenido Principal: O bien Tabla de Citas Previas o bien Tabla de Visitas */}
      {filtroEstado === 'CITAS_HOY' ? (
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
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm border-collapse">
                <thead className="bg-slate-50 border-b border-slate-200 text-xs font-bold text-slate-500 uppercase tracking-wider">
                  <tr>
                    <th className="py-3.5 px-4">Hora Estimada</th>
                    <th className="py-3.5 px-4">Visitante Citado</th>
                    <th className="py-3.5 px-4">Destino y Funcionario</th>
                    <th className="py-3.5 px-4">Motivo / Asunto</th>
                    <th className="py-3.5 px-4">Modalidad</th>
                    <th className="py-3.5 px-4 text-right">Acción Rápida</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-700">
                  {citasPendientes.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="py-12 text-center text-slate-400">
                        No hay citas pendientes con ese criterio.
                      </td>
                    </tr>
                  ) : (
                    citasPendientes.map((cita) => (
                      <tr key={cita.id} className="hover:bg-amber-50/40 transition-colors">
                        <td className="py-3.5 px-4">
                          <span className="inline-flex items-center gap-1 font-mono font-bold text-xs bg-amber-100 text-amber-800 px-2.5 py-1 rounded-md border border-amber-200">
                            <Clock className="w-3.5 h-3.5 text-amber-600" />
                            {cita.hora_estimada}
                          </span>
                        </td>
                        <td className="py-3.5 px-4">
                          <div className="flex items-center gap-3">
                            {cita.foto_url && (
                              <img
                                src={cita.foto_url}
                                alt={cita.visitante_nombre}
                                className="w-9 h-9 rounded-full object-cover border border-slate-300"
                              />
                            )}
                            <div>
                              <div className="font-semibold text-slate-900">{cita.visitante_nombre}</div>
                              <div className="text-xs text-slate-500 font-mono">
                                {cita.tipo_documento}-{cita.dni} · {cita.telefono}
                              </div>
                            </div>
                          </div>
                        </td>
                        <td className="py-3.5 px-4">
                          <div className="text-xs font-bold text-slate-800">{cita.departamento}</div>
                          <div className="text-xs text-slate-500 flex items-center gap-1">
                            <User className="w-3 h-3 text-slate-400" /> {cita.anfitrion}
                          </div>
                        </td>
                        <td className="py-3.5 px-4 text-xs text-slate-600 max-w-xs truncate" title={cita.motivo}>
                          {cita.motivo}
                        </td>
                        <td className="py-3.5 px-4">
                          {cita.tipo_ingreso === 'VEHICULAR' ? (
                            <span className="inline-flex items-center gap-1 text-xs font-medium text-amber-800 bg-amber-100/70 px-2 py-0.5 rounded border border-amber-200">
                              <Car className="w-3.5 h-3.5 text-amber-700" /> {cita.placa || 'Vehicular'}
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 text-xs text-slate-600">
                              <User className="w-3.5 h-3.5 text-slate-400" /> Peatonal
                            </span>
                          )}
                        </td>
                        <td className="py-3.5 px-4 text-right">
                          <Button
                            variant="primary"
                            size="sm"
                            leftIcon={<Sparkles className="w-3.5 h-3.5 text-amber-200" />}
                            onClick={() => handleSelectCitaDirecta(cita)}
                            className="bg-amber-600 hover:bg-amber-700 text-white shadow-sm"
                          >
                            Registrar Llegada
                          </Button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      ) : (
        /* Tabla de Visitas En Instalaciones / Finalizadas */
        <Card className="overflow-hidden p-0 border-slate-200 shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm border-collapse">
              <thead className="bg-slate-50 border-b border-slate-200 text-xs font-bold text-slate-500 uppercase tracking-wider">
                <tr>
                  <th className="py-3.5 px-4">Visitante</th>
                  <th className="py-3.5 px-4">Destino / Anfitrión</th>
                  <th className="py-3.5 px-4">Carnet</th>
                  <th className="py-3.5 px-4">Ingreso</th>
                  <th className="py-3.5 px-4">Hora</th>
                  <th className="py-3.5 px-4">Estado</th>
                  <th className="py-3.5 px-4 text-right">Acción</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-slate-700">
                {visitasFiltradas.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="py-12 text-center text-slate-400">
                      No se encontraron visitas registradas con el criterio de búsqueda.
                    </td>
                  </tr>
                ) : (
                  visitasFiltradas.map((visita) => (
                    <tr key={visita.id} className="hover:bg-slate-50/80 transition-colors">
                      <td className="py-3.5 px-4">
                        <div className="font-semibold text-slate-900">{visita.visitante_nombre}</div>
                        <div className="text-xs text-slate-500 font-mono">
                          {visita.tipo_documento}-{visita.visitante_dni} · <span className="text-blue-600 font-bold">{visita.codigo_visita}</span>
                        </div>
                      </td>
                      <td className="py-3.5 px-4">
                        <div className="text-xs font-medium text-slate-800">{visita.departamento}</div>
                        <div className="text-xs text-slate-400">{visita.anfitrion}</div>
                      </td>
                      <td className="py-3.5 px-4">
                        <span className="inline-flex items-center gap-1 font-mono font-bold text-xs bg-slate-100 text-slate-800 px-2.5 py-1 rounded-md border border-slate-200">
                          {visita.carnet_numero}
                        </span>
                      </td>
                      <td className="py-3.5 px-4">
                        {visita.tipo_ingreso === 'VEHICULAR' ? (
                          <div className="flex items-center gap-1 text-xs font-medium text-amber-700 bg-amber-50 px-2 py-0.5 rounded-md border border-amber-200 w-fit">
                            <Car className="w-3.5 h-3.5" /> Puesto {visita.puesto_codigo}
                          </div>
                        ) : (
                          <div className="flex items-center gap-1 text-xs text-slate-500">
                            <User className="w-3.5 h-3.5" /> Peatonal
                          </div>
                        )}
                      </td>
                      <td className="py-3.5 px-4 text-xs font-mono text-slate-500">
                        <div className="flex items-center gap-1">
                          <Clock className="w-3.5 h-3.5 text-slate-400" />
                          {visita.hora_entrada}
                        </div>
                      </td>
                      <td className="py-3.5 px-4">
                        {visita.estado === 'EN_INSTALACIONES' ? (
                          <Badge variant="success">En Sitio</Badge>
                        ) : (
                          <Badge variant="neutral">Finalizada</Badge>
                        )}
                      </td>
                      <td className="py-3.5 px-4 text-right">
                        {visita.estado === 'EN_INSTALACIONES' && (
                          <Button
                            variant="outline"
                            size="sm"
                            leftIcon={<LogOut className="w-3.5 h-3.5 text-red-600" />}
                            onClick={() => handleCheckOut(visita.id, visita.carnet_numero)}
                            title="Devolver carnet y registrar salida"
                          >
                            Salida
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Modal Guiado de Check-in (Wizard 2 Pasos con Autocompletado) */}
      <Modal
        isOpen={isCheckInOpen}
        onClose={() => setIsCheckInOpen(false)}
        title={step === 1 ? 'Paso 1: Identificación y Validación' : 'Paso 2: Destino y Asignación de Carnet'}
        maxWidth="lg"
      >
        <form onSubmit={handleSaveCheckIn} className="space-y-4">
          {step === 1 ? (
            <div className="space-y-4">
              {/* Acceso Rápido de Citas Pendientes */}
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

              {/* Búsqueda por Cédula / DNI */}
              <div className="grid grid-cols-3 gap-2">
                <Select
                  label="Tipo"
                  value={tipoDoc}
                  onChange={(e) => setTipoDoc(e.target.value as any)}
                  options={[
                    { value: 'V', label: 'V - Venezolano' },
                    { value: 'E', label: 'E - Extranjero' },
                    { value: 'J', label: 'J - Jurídico' },
                    { value: 'G', label: 'G - Gubernamental' },
                    { value: 'P', label: 'P - Pasaporte' },
                  ]}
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

              {/* Banners Informativos de Autocompletado */}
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

              {/* Nombre y Teléfono */}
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

              {/* Captura o Recuperación de Fotografía (Opcional) */}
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

                {/* Input de archivo oculto */}
                <input
                  type="file"
                  ref={fileInputRef}
                  onChange={handleFileUpload}
                  accept="image/*"
                  className="hidden"
                />

                {/* Caso 1: Foto disponible (de archivo o recién tomada/cargada) */}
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
                  /* Caso 2: Foto omitida expresamente (sin cámara) */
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
                  /* Caso 3: Módulo de cámara activo con opciones de omisión o subida */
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
                    if (dni && nombre) setStep(2);
                  }}
                  disabled={!dni || !nombre}
                  rightIcon={<ArrowRight className="w-4 h-4" />}
                >
                  Continuar al Paso 2
                </Button>
              </div>
            </div>
          ) : (
            /* Paso 2: Destino y Asignación de Carnet */
            <div className="space-y-4">
              {/* Resumen del Visitante */}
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

              {/* Departamento y Anfitrión */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <Select
                  label="Departamento Destino"
                  value={departamento}
                  onChange={(e) => setDepartamento(e.target.value)}
                  options={[
                    { value: 'Presidencia', label: 'Presidencia' },
                    { value: 'Ingeniería y Mantenimiento', label: 'Ingeniería y Mantenimiento' },
                    { value: 'Recursos Humanos', label: 'Recursos Humanos' },
                    { value: 'Consultoría Jurídica', label: 'Consultoría Jurídica' },
                    { value: 'Tecnología y Sistemas', label: 'Tecnología y Sistemas' },
                    { value: 'Operaciones', label: 'Operaciones' },
                    { value: 'Administración', label: 'Administración y Finanzas' },
                  ]}
                />
                <Input
                  label="Funcionario Anfitrión"
                  placeholder="Nombre de quien recibe"
                  value={anfitrion}
                  onChange={(e) => setAnfitrion(e.target.value)}
                  required
                />
              </div>

              {/* Asignación de Carnet Físico */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <Select
                  label="Carnet Físico a Asignar"
                  value={carnet}
                  onChange={(e) => setCarnet(e.target.value)}
                  options={[
                    { value: 'CEN-014', label: 'CEN-014 (🟢 Disponible)' },
                    { value: 'CEN-016', label: 'CEN-016 (🟢 Disponible)' },
                    { value: 'CEN-017', label: 'CEN-017 (🟢 Disponible)' },
                    { value: 'CEN-020', label: 'CEN-020 (🟢 Disponible)' },
                    { value: 'CEN-022', label: 'CEN-022 (🟢 Disponible)' },
                  ]}
                />

                <Select
                  label="Modalidad de Ingreso"
                  value={tipoIngreso}
                  onChange={(e) => setTipoIngreso(e.target.value as any)}
                  options={[
                    { value: 'PEATONAL', label: '🚶 Peatonal' },
                    { value: 'VEHICULAR', label: '🚗 Vehicular' },
                  ]}
                />
              </div>

              {/* Divulgación Progresiva si es Vehicular */}
              {tipoIngreso === 'VEHICULAR' && (
                <div className="p-3 bg-amber-50/70 rounded-xl border border-amber-200 grid grid-cols-2 gap-3 animate-in fade-in duration-150">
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
                    onChange={(e) => setPuesto(e.target.value)}
                    options={[
                      { value: 'A-01', label: 'Puesto A-01 (🟢 Libre)' },
                      { value: 'A-02', label: 'Puesto A-02 (🟢 Libre)' },
                      { value: 'A-05', label: 'Puesto A-05 (🟢 Libre)' },
                      { value: 'B-01', label: 'Puesto B-01 (🟢 Libre)' },
                      { value: 'B-03', label: 'Puesto B-03 (🟢 Libre)' },
                    ]}
                  />
                </div>
              )}

              {/* Consentimiento Legal */}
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

              {/* Botones de Acción */}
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
    </div>
  );
};

export default ReceptionPage;
