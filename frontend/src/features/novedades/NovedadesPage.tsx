import React, { useState, useEffect, useCallback } from 'react';
import { useAuthStore } from '../../stores/authStore';
import { usePermissions } from '../../hooks/usePermissions';
import { Button, Card, Input, Select, Badge, Modal, DataTable } from '../../design-system';
import { RichTextEditor, sanitizeRichHtml, stripHtmlToText } from '../../components/ui/RichTextEditor';
import {
  BookOpen,
  Plus,
  ShieldAlert,
  ShieldCheck,
  QrCode,
  FileText,
  Clock,
  Printer,
  CheckCircle,
  Hash,
  RefreshCw,
  Eye,
  Phone,
  Calendar,
  Users,
  Trash2,
  MapPin,
} from 'lucide-react';
import {
  listTurnos,
  getTurnoActivo,
  crearTurno,
  cerrarTurno,
  listEntradas,
  crearEntrada,
  validarQR,
  validarQRTurno,
  generarPDF,
  generarEntradaPDF,
  crearFeErratas,
  getEnTurno,
  listCronograma,
  listGuardiasSistema,
  createCronograma,
  deleteCronograma,
  listPuestosVigilancia,
  createPuestoVigilancia,
  deletePuestoVigilancia,
  type CronogramaGuardiaItem,
  type EnTurnoResponse,
  type GuardiaSistema,
  type PuestoVigilancia,
  type TurnoCodigo,
} from '../../api/novedades';
import type { TurnoGuardia, EntradaNovedad } from '../../types';
import { swalConfirm, swalError, swalSuccess, swalToast } from '../../utils/swal';
import { HelpTooltip } from '../../components/help/HelpTooltip';

export const NovedadesPage: React.FC = () => {
  const { user, sedeActiva } = useAuthStore();
  const { tienePermiso } = usePermissions();
  const canCreateNovedad = tienePermiso('novedades.crear');
  const canCloseTurno = tienePermiso('novedades.cerrar');
  const canGeneratePDF = tienePermiso('novedades.pdf');
  const sedeId = sedeActiva?.id || '';
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [selectedEntrada, setSelectedEntrada] = useState<EntradaNovedad | null>(null);
  const [isCierreModalOpen, setIsCierreModalOpen] = useState(false);
  const [isQRModalOpen, setIsQRModalOpen] = useState(false);

  const [tipo, setTipo] = useState('ronda');
  const [severidad, setSeveridad] = useState<'info' | 'leve' | 'moderado' | 'critico'>('info');
  const [descripcion, setDescripcion] = useState('');
  const [acciones, setAcciones] = useState('');
  const [ubicacion, setUbicacion] = useState('Garita Principal');
  const [reportaModo, setReportaModo] = useState<'activo' | 'vigilante'>('activo');
  const [reportadoPorNombre, setReportadoPorNombre] = useState('');
  const [reportadoPorDni, setReportadoPorDni] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const [turnos, setTurnos] = useState<TurnoGuardia[]>([]);
  const [currentTurno, setCurrentTurno] = useState<TurnoGuardia | null>(null);
  const [entradas, setEntradas] = useState<EntradaNovedad[]>([]);
  const [loading, setLoading] = useState(true);
  const [turnoLoading, setTurnoLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Cronograma de Guardia
  const [activeTab, setActiveTab] = useState<'libro' | 'cronograma'>('libro');
  const [enTurno, setEnTurno] = useState<EnTurnoResponse | null>(null);
  const [cronograma, setCronograma] = useState<CronogramaGuardiaItem[]>([]);
  const [guardiasSistema, setGuardiasSistema] = useState<GuardiaSistema[]>([]);
  const [cronogramaLoading, setCronogramaLoading] = useState(false);
  const [cronoFiltroFecha, setCronoFiltroFecha] = useState('');
  const [isCronogramaModalOpen, setIsCronogramaModalOpen] = useState(false);
  const [cronoFecha, setCronoFecha] = useState(() => new Date().toISOString().slice(0, 10));
  const [cronoTurno, setCronoTurno] = useState<TurnoCodigo>('manana');
  const [cronoModo, setCronoModo] = useState<'sistema' | 'externo'>('externo');
  const [cronoUsuarioId, setCronoUsuarioId] = useState('');
  const [cronoNombre, setCronoNombre] = useState('');
  const [cronoDni, setCronoDni] = useState('');
  const [cronoTelefono, setCronoTelefono] = useState('');
  const [cronoPuestoAreaId, setCronoPuestoAreaId] = useState('');
  const [cronoPuesto, setCronoPuesto] = useState('Garita Principal');
  const [cronoObs, setCronoObs] = useState('');
  const [puestos, setPuestos] = useState<PuestoVigilancia[]>([]);
  const [filtroPuesto, setFiltroPuesto] = useState('');
  const [isPuestosModalOpen, setIsPuestosModalOpen] = useState(false);
  const [nuevoPuestoNombre, setNuevoPuestoNombre] = useState('');
  const [nuevoPuestoDesc, setNuevoPuestoDesc] = useState('');

  const showError = (err: any, fallback: string) => {
    const errData = err?.response?.data?.error;
    let detail = '';
    if (errData?.details && typeof errData.details === 'object') {
      if (Array.isArray(errData.details)) {
        detail = errData.details.map((d: any) => `${d.field}: ${d.issue}`).join(' | ');
      } else {
        detail = Object.entries(errData.details)
          .map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(', ') : String(v)}`)
          .join(' | ');
      }
    }
    const msg = detail || errData?.message || err?.response?.data?.detail || fallback;
    setErrorMsg(msg);
    swalError('Error', msg);
    setTimeout(() => setErrorMsg(null), 6000);
  };

  const showSuccess = (msg: string) => {
    setSuccessMsg(msg);
    swalToast(msg, 'success');
    setTimeout(() => setSuccessMsg(null), 4000);
  };

  const fetchTurnos = useCallback(async () => {
    if (!sedeId) return;
    try {
      const turnos = await listTurnos(sedeId);
      setTurnos(turnos);
      const abierto = turnos.find(t => !t.is_closed);
      if (abierto) {
        setCurrentTurno(abierto);
        await fetchEntradas(abierto.id);
      } else if (turnos.length > 0) {
        setCurrentTurno(turnos[0]);
        await fetchEntradas(turnos[0].id);
      }
    } catch (err) {
      console.error('Error cargando turnos:', err);
    } finally {
      setLoading(false);
    }
  }, [sedeId]);

  const fetchTurnoActivo = useCallback(async () => {
    if (!sedeId) return;
    try {
      const turno = await getTurnoActivo(sedeId);
      if (turno) {
        setCurrentTurno(turno);
        await fetchEntradas(turno.id);
      }
    } catch (err) {
      console.error('Error cargando turno activo:', err);
    }
  }, [sedeId]);

  const fetchEntradas = async (turnoId: string) => {
    try {
      const entradas = await listEntradas(sedeId, { turno_id: turnoId });
      const sorted = entradas.sort((a, b) => a.numero_entrada - b.numero_entrada);
      setEntradas(sorted);
    } catch (err) {
      console.error('Error cargando entradas:', err);
    }
  };

  const fetchCronogramaData = useCallback(async (fechaFilter?: string) => {
    if (!sedeId) return;
    setCronogramaLoading(true);
    try {
      const [enTurnoData, listData, guardiasData, puestosData] = await Promise.all([
        getEnTurno(sedeId),
        listCronograma(sedeId, fechaFilter ? { fecha: fechaFilter } : undefined),
        listGuardiasSistema(sedeId),
        listPuestosVigilancia(sedeId),
      ]);
      setEnTurno(enTurnoData);
      setCronograma(listData);
      setGuardiasSistema(guardiasData);
      setPuestos(puestosData);
      if (puestosData.length > 0 && !cronoPuestoAreaId) {
        setCronoPuestoAreaId(puestosData[0].id);
        setCronoPuesto(puestosData[0].nombre);
      }
    } catch (err) {
      console.error('Error cargando cronograma de guardia:', err);
    } finally {
      setCronogramaLoading(false);
    }
  }, [sedeId]);

  useEffect(() => {
    fetchTurnos();
    fetchTurnoActivo();
    fetchCronogramaData();
  }, [fetchTurnos, fetchTurnoActivo, fetchCronogramaData]);

  const handleCrearCronograma = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!sedeId) return;
    setIsSubmitting(true);
    setErrorMsg(null);
    try {
      const selectedUser = cronoModo === 'sistema'
        ? guardiasSistema.find((g) => g.id === cronoUsuarioId)
        : undefined;
      const nombreFinal = cronoModo === 'sistema'
        ? (selectedUser?.nombre_completo || cronoNombre.trim())
        : cronoNombre.trim();

      if (!nombreFinal) {
        setErrorMsg('Debe indicar o seleccionar el nombre del guardia.');
        setIsSubmitting(false);
        return;
      }
      if (!cronoTelefono.trim()) {
        setErrorMsg('Debe indicar el número de teléfono del guardia.');
        setIsSubmitting(false);
        return;
      }

      await createCronograma(sedeId, {
        fecha: cronoFecha,
        turno: cronoTurno,
        guardia_usuario: cronoModo === 'sistema' && cronoUsuarioId ? cronoUsuarioId : null,
        guardia_nombre: nombreFinal,
        guardia_dni: cronoDni.trim(),
        guardia_telefono: cronoTelefono.trim(),
        puesto_area: cronoPuestoAreaId && cronoPuestoAreaId !== '__CUSTOM__' ? cronoPuestoAreaId : null,
        puesto: cronoPuesto.trim() || 'Garita Principal',
        observaciones: cronoObs.trim(),
      });
      setIsCronogramaModalOpen(false);
      setCronoNombre('');
      setCronoDni('');
      setCronoTelefono('');
      setCronoObs('');
      setCronoUsuarioId('');
      showSuccess('Guardia asignado al cronograma correctamente.');
      await fetchCronogramaData(cronoFiltroFecha || undefined);
    } catch (err) {
      showError(err, 'No se pudo guardar la asignación en el cronograma.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleEliminarCronograma = async (id: string) => {
    if (!sedeId) return;
    const ok = await swalConfirm(
      '¿Eliminar asignación?',
      'Se quitará este guardia del cronograma de turnos.',
      'Sí, eliminar',
      'warning'
    );
    if (!ok) return;
    try {
      await deleteCronograma(sedeId, id);
      showSuccess('Asignación eliminada del cronograma.');
      await fetchCronogramaData(cronoFiltroFecha || undefined);
    } catch (err) {
      showError(err, 'No se pudo eliminar la asignación.');
    }
  };

  const handleCrearPuesto = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!sedeId || !nuevoPuestoNombre.trim()) return;
    setIsSubmitting(true);
    try {
      const created = await createPuestoVigilancia(sedeId, {
        nombre: nuevoPuestoNombre.trim(),
        descripcion: nuevoPuestoDesc.trim(),
      });
      setNuevoPuestoNombre('');
      setNuevoPuestoDesc('');
      setCronoPuestoAreaId(created.id);
      setCronoPuesto(created.nombre);
      showSuccess(`Puesto "${created.nombre}" agregado a la sede.`);
      await fetchCronogramaData(cronoFiltroFecha || undefined);
    } catch (err) {
      showError(err, 'No se pudo crear el puesto de vigilancia.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleEliminarPuesto = async (id: string, nombre: string) => {
    if (!sedeId) return;
    const ok = await swalConfirm(
      '¿Desactivar puesto?',
      `Se quitará "${nombre}" de la lista de puestos activos.`,
      'Sí, desactivar',
      'warning'
    );
    if (!ok) return;
    try {
      await deletePuestoVigilancia(sedeId, id);
      showSuccess(`Puesto "${nombre}" desactivado.`);
      await fetchCronogramaData(cronoFiltroFecha || undefined);
    } catch (err) {
      showError(err, 'No se pudo desactivar el puesto.');
    }
  };

  const handleCreateTurno = async () => {
    if (!sedeId) return;
    setTurnoLoading(true);
    setErrorMsg(null);
    try {
      const nuevoTurno = await crearTurno(sedeId, {
        ...(user?.id ? { guardia_id: user.id } : {}),
        observaciones: '',
      });
      setCurrentTurno(nuevoTurno);
      setTurnos(prev => [nuevoTurno, ...prev]);
      setEntradas([]);
      showSuccess(`Turno ${nuevoTurno.numero_folio} abierto correctamente.`);
    } catch (err) {
      console.error('Error creando turno:', err);
      showError(err, 'No se pudo crear el turno.');
    } finally {
      setTurnoLoading(false);
    }
  };

  const handleCerrarTurno = async () => {
    if (!currentTurno || !sedeId) return;
    const ok = await swalConfirm(
      '¿Cerrar y sellar turno?',
      `Se sellará el folio ${currentTurno.numero_folio} con firma criptográfica y ya no podrán agregarse novedades.`,
      'Cerrar y Sellar',
      'warning'
    );
    if (!ok) return;
    setTurnoLoading(true);
    setErrorMsg(null);
    try {
      const cerrado = await cerrarTurno(sedeId, currentTurno.id, {
        ...(user?.id ? { supervisor_id: user.id } : {}),
        observaciones: '',
      });
      setCurrentTurno(cerrado);
      setTurnos(prev => prev.map(t => t.id === cerrado.id ? cerrado : t));
      setIsCierreModalOpen(true);
      showSuccess(`Turno ${cerrado.numero_folio} cerrado y sellado.`);
    } catch (err) {
      console.error('Error cerrando turno:', err);
      showError(err, 'No se pudo cerrar el turno.');
    } finally {
      setTurnoLoading(false);
    }
  };

  const handleCreateNovedad = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!currentTurno) return;
    if (stripHtmlToText(descripcion).length < 10) {
      showError(null, 'La descripción debe tener al menos 10 caracteres de texto.');
      return;
    }

    setIsSubmitting(true);
    setErrorMsg(null);
    try {
      const formData = new FormData();
      formData.append('tipo', tipo);
      formData.append('severidad', severidad);
      formData.append('descripcion', sanitizeRichHtml(descripcion).trim());
      formData.append('acciones_tomadas', sanitizeRichHtml(acciones).trim());
      formData.append('ubicacion', ubicacion.trim());
      if (reportaModo === 'vigilante' && reportadoPorNombre.trim()) {
        formData.append('reportado_por_nombre', reportadoPorNombre.trim());
        if (reportadoPorDni.trim()) {
          formData.append('reportado_por_dni', reportadoPorDni.trim());
        }
      }

      await crearEntrada(sedeId, formData);
      await fetchEntradas(currentTurno.id);

      setIsModalOpen(false);
      setDescripcion('');
      setAcciones('');
      setReportaModo('activo');
      setReportadoPorNombre('');
      setReportadoPorDni('');
      swalSuccess('Novedad asentada', 'El registro permanente fue sellado correctamente.');
    } catch (err) {
      console.error('Error guardando novedad:', err);
      showError(err, 'No se pudo registrar la novedad (verifique que la descripción tenga al menos 10 caracteres).');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleValidarQR = async () => {
    if (!currentTurno) return;
    try {
      const raw = prompt('Ingrese el token QR (opcional si desea validar solo el folio):');
      if (raw === null) return;
      const res = await validarQRTurno(sedeId, currentTurno.numero_folio, raw.trim() || undefined);
      if (!res?.valid || !res?.match) {
        showError(null, 'El sello QR no coincide o el folio no es válido.');
        return;
      }
      if (res.turno) {
        setCurrentTurno(res.turno);
        await fetchEntradas(res.turno.id);
      }
      setIsQRModalOpen(true);
    } catch (err) {
      showError(err, 'No se pudo validar el sello QR (verifique que el turno esté cerrado y el token sea válido).');
    }
  };

  const handleGenerarPDF = async () => {
    if (!currentTurno) return;
    try {
      const blob = await generarPDF(sedeId, currentTurno.id);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `libro_novedades_${currentTurno.numero_folio}.pdf`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (err) {
      console.error('Error generando PDF:', err);
      showError(err, 'No se pudo generar el PDF del turno.');
    }
  };

  const handleGenerarEntradaPDF = async (entrada: EntradaNovedad) => {
    if (!sedeId) return;
    try {
      const blob = await generarEntradaPDF(sedeId, entrada.id);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `asiento_${currentTurno?.numero_folio || 'novedad'}_n${entrada.numero_entrada}.pdf`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
      swalToast(`PDF del asiento #${entrada.numero_entrada} descargado`, 'success');
    } catch (err) {
      console.error('Error generando PDF del asiento:', err);
      showError(err, 'No se pudo generar el PDF del asiento.');
    }
  };

  const getSeverityVariant = (severidad: string) => {
    switch (severidad) {
      case 'info': return 'info';
      case 'leve': return 'neutral';
      case 'moderado': return 'warning';
      case 'critico': return 'danger';
      default: return 'info';
    }
  };

  const parseSafeDate = (dateStr?: string | null): Date | null => {
    if (!dateStr) return null;
    const ve = dateStr.trim().match(/^(\d{2})\/(\d{2})\/(\d{4})(?:\s+(\d{1,2}):(\d{2})(?:\s*(AM|PM))?)?$/i);
    if (ve) {
      const [, dd, mm, yyyy, hh, min, ampm] = ve;
      let hours = hh ? parseInt(hh, 10) : 0;
      const mins = min ? parseInt(min, 10) : 0;
      if (ampm) {
        const up = ampm.toUpperCase();
        if (up === 'PM' && hours < 12) hours += 12;
        if (up === 'AM' && hours === 12) hours = 0;
      }
      const d = new Date(parseInt(yyyy, 10), parseInt(mm, 10) - 1, parseInt(dd, 10), hours, mins);
      return Number.isNaN(d.getTime()) ? null : d;
    }
    const isoDate = dateStr.trim().match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (isoDate) {
      return new Date(parseInt(isoDate[1], 10), parseInt(isoDate[2], 10) - 1, parseInt(isoDate[3], 10));
    }
    const d = new Date(dateStr);
    return Number.isNaN(d.getTime()) ? null : d;
  };

  const formatDate = (dateStr: string) => {
    const parsed = parseSafeDate(dateStr);
    if (!parsed) return dateStr || '—';
    return parsed.toLocaleDateString('es-VE', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
    });
  };

  const formatTime = (dateStr: string) => {
    const parsed = parseSafeDate(dateStr);
    if (!parsed) return dateStr || '—';
    return parsed.toLocaleTimeString('es-VE', {
      hour: 'numeric',
      minute: 'numeric',
      hour12: true,
    });
  };

  const getTurnoLabel = (turno: string) => {
    switch (turno) {
      case 'manana': return 'Mañana (06:00–14:00)';
      case 'tarde': return 'Tarde (14:00–22:00)';
      case 'noche': return 'Noche (22:00–06:00)';
      case 'personalizado': return 'Personalizado';
      default: return turno;
    }
  };

  const entradaColumns = [
    {
      key: 'numero',
      header: 'Entrada',
      width: '90px',
      accessor: (row: EntradaNovedad) => (
        <span
          className="inline-block whitespace-nowrap font-mono font-bold text-xs px-2.5 py-1 rounded-lg"
          style={{ backgroundColor: 'var(--color-surface)', color: 'var(--color-text-primary)' }}
        >
          #{row.numero_entrada}
        </span>
      ),
    },
    {
      key: 'tipo',
      header: 'Tipo / Severidad',
      width: '150px',
      accessor: (row: EntradaNovedad) => (
        <div className="space-y-1 whitespace-nowrap">
          <div className="text-xs font-bold" style={{ color: 'var(--color-text-primary)' }}>
            {row.tipo.replace('_', ' ').toUpperCase()}
          </div>
          <Badge variant={getSeverityVariant(row.severidad)} size="sm">
            {row.severidad.toUpperCase()}
          </Badge>
        </div>
      ),
    },
    {
      key: 'descripcion',
      header: 'Descripción',
      minWidth: '280px',
      accessor: (row: EntradaNovedad) => (
        <div
          className="text-sm leading-relaxed [&_ul]:list-disc [&_ul]:pl-5 [&_ol]:list-decimal [&_ol]:pl-5 [&_blockquote]:border-l-2 [&_blockquote]:pl-2 [&_blockquote]:italic"
          style={{ color: 'var(--color-text-primary)' }}
          dangerouslySetInnerHTML={{ __html: sanitizeRichHtml(row.descripcion) }}
        />
      ),
    },
    {
      key: 'acciones',
      header: 'Acciones Tomadas',
      minWidth: '200px',
      accessor: (row: EntradaNovedad) =>
        stripHtmlToText(row.acciones_tomadas || '') ? (
          <div
            className="text-xs leading-relaxed [&_ul]:list-disc [&_ul]:pl-4 [&_ol]:list-decimal [&_ol]:pl-4"
            style={{ color: 'var(--color-text-secondary)' }}
            dangerouslySetInnerHTML={{ __html: sanitizeRichHtml(row.acciones_tomadas || '') }}
          />
        ) : (
          <span className="text-xs" style={{ color: 'var(--color-text-tertiary)' }}>—</span>
        ),
    },
    {
      key: 'hash',
      header: 'Integridad',
      width: '170px',
      accessor: (row: EntradaNovedad) => (
        <div className="space-y-0.5 whitespace-nowrap" title={`SHA-256: ${row.entry_hash}`}>
          <span className="inline-flex items-center gap-1 text-xs font-semibold" style={{ color: 'var(--color-success)' }}>
            <ShieldCheck className="w-3.5 h-3.5" /> Sellado
          </span>
          <div className="text-[11px] font-mono flex items-center gap-1" style={{ color: 'var(--color-text-tertiary)' }}>
            <Hash className="w-3 h-3 flex-shrink-0" style={{ color: 'var(--color-primary)' }} />
            <span>{row.entry_hash ? `${row.entry_hash.slice(0, 12)}…` : '—'}</span>
          </div>
        </div>
      ),
    },
    {
      key: 'time',
      header: 'Hora / Vigilante',
      width: '200px',
      accessor: (row: EntradaNovedad) => {
        const vigilante = row.reportado_por_nombre || row.guardia_nombre;
        const registradoPorSupervisor =
          row.reportado_por_nombre && row.reportado_por_nombre !== row.guardia_nombre;
        return (
          <div className="space-y-0.5 text-xs">
            <div className="font-mono flex items-center gap-1" style={{ color: 'var(--color-text-primary)' }}>
              <Clock className="w-3.5 h-3.5" style={{ color: 'var(--color-text-tertiary)' }} />
              {formatTime(row.created_at)}
            </div>
            <div className="font-semibold" style={{ color: 'var(--color-text-primary)' }}>
              {vigilante}
            </div>
            {registradoPorSupervisor && (
              <div className="text-[11px]" style={{ color: 'var(--color-text-tertiary)' }}>
                Reg. Supervisor: {row.guardia_nombre}
              </div>
            )}
            {row.ubicacion_nombre && (
              <div className="text-[11px]" style={{ color: 'var(--color-text-secondary)' }}>
                📍 {row.ubicacion_nombre}
              </div>
            )}
          </div>
        );
      },
    },
    {
      key: 'ops',
      header: 'Acciones',
      width: '120px',
      accessor: (row: EntradaNovedad) => (
        <div className="flex items-center gap-1">
          <Button
            variant="ghost"
            size="sm"
            title="Ver detalles del asiento"
            onClick={() => setSelectedEntrada(row)}
          >
            <Eye className="w-4 h-4" />
          </Button>
          {canGeneratePDF && (
            <Button
              variant="ghost"
              size="sm"
              title="Imprimir PDF del asiento"
              onClick={() => handleGenerarEntradaPDF(row)}
            >
              <Printer className="w-4 h-4" />
            </Button>
          )}
        </div>
      ),
    },
  ];

  const renderLoading = () => (
    <Card className="p-8 text-center" style={{ borderColor: 'var(--color-border)' }}>
      <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary mx-auto"></div>
      <p className="mt-2" style={{ color: 'var(--color-text-tertiary)' }}>Cargando libro de novedades...</p>
    </Card>
  );

  const renderEmpty = () => (
    <Card className="p-8 text-center" style={{ borderColor: 'var(--color-border)' }}>
      <BookOpen className="w-16 h-16 mx-auto mb-4" style={{ color: 'var(--color-text-tertiary)', opacity: 0.5 }} />
      <p className="text-sm" style={{ color: 'var(--color-text-tertiary)' }}>
        No hay novedades asentadas en este turno.
      </p>
      <p className="text-xs mt-1" style={{ color: 'var(--color-text-tertiary)' }}>
        {currentTurno && !currentTurno.is_closed
          ? 'Use "Asentar Novedad" para crear la primera entrada.'
          : 'Cree un nuevo turno o seleccione uno existente.'}
      </p>
    </Card>
  );

  return (
    <div className="space-y-6">
      {errorMsg && (
        <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs font-semibold">
          {errorMsg}
        </div>
      )}
      {successMsg && (
        <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs font-semibold">
          {successMsg}
        </div>
      )}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-6 rounded-2xl border shadow-sm"
        style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}>
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-bold flex items-center gap-2" style={{ color: 'var(--color-text-primary)' }}>
              <BookOpen className="w-6 h-6" style={{ color: 'var(--color-primary)' }} /> Libro Digital de Novedades y Eventos
            </h2>
            <Badge variant="info">Inmutable (LMDFE Art. 16)</Badge>
          </div>
          <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            {currentTurno ? (
              <>
                Folio: <strong>{currentTurno.numero_folio}</strong> · {formatDate(currentTurno.fecha)} · {getTurnoLabel(currentTurno.turno)} · Responsable: {currentTurno.guardia_relevo_nombre}
              </>
            ) : (
              'No hay turno activo. Cree uno nuevo para comenzar.'
            )}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" leftIcon={<RefreshCw className="w-4 h-4" />} onClick={fetchTurnos} isLoading={loading}>
            Actualizar
          </Button>
          <Button variant="secondary" leftIcon={<QrCode className="w-4 h-4" />} onClick={handleValidarQR}>
            Validar QR / Sello
          </Button>
          {canCreateNovedad && currentTurno && !currentTurno.is_closed && (
            <Button variant="primary" leftIcon={<Plus className="w-4 h-4" />} onClick={() => setIsModalOpen(true)}>
              Asentar Novedad
            </Button>
          )}
          {canCloseTurno && currentTurno && !currentTurno.is_closed && (
            <Button variant="secondary" leftIcon={<ShieldCheck className="w-4 h-4" />} onClick={handleCerrarTurno} isLoading={turnoLoading}>
              Sellar Turno
            </Button>
          )}
          {canGeneratePDF && currentTurno && currentTurno.is_closed && (
            <Button variant="secondary" leftIcon={<FileText className="w-4 h-4" />} onClick={handleGenerarPDF}>
              Generar PDF
            </Button>
          )}
          {canCreateNovedad && (!currentTurno || currentTurno.is_closed) && (
            <Button variant="primary" leftIcon={<Plus className="w-4 h-4" />} onClick={handleCreateTurno} isLoading={turnoLoading}>
              Crear Nuevo Turno
            </Button>
          )}
        </div>
      </div>

      {/* Banner: Guardia en Turno Ahora */}
      <Card className="p-4 border-l-4 space-y-3" style={{ borderColor: 'var(--color-border)', borderLeftColor: 'var(--color-primary)' }}>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b" style={{ borderColor: 'var(--color-border)' }}>
          <div className="flex items-center gap-3 min-w-0">
            <div className="p-2 rounded-xl shrink-0" style={{ backgroundColor: 'var(--color-surface)' }}>
              <Users className="w-5 h-5" style={{ color: 'var(--color-primary)' }} />
            </div>
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-xs font-bold uppercase tracking-wider" style={{ color: 'var(--color-text-tertiary)' }}>
                Guardia en Turno Ahora
              </span>
              <HelpTooltip
                title="Cobertura por Puesto"
                text="Muestra cada punto de vigilancia de la sede (Garita, Sótano, Recepción) y el vigilante asignado al turno actual. Puede asentar una novedad o asignar un puesto desde aquí."
                position="bottom"
              />
              {enTurno && (
                <Badge variant="info" size="sm">
                  {enTurno.turno_actual_display} · {formatDate(enTurno.fecha)}
                </Badge>
              )}
              {enTurno?.puestos_cobertura && enTurno.puestos_cobertura.length > 0 && (
                <Badge
                  variant={
                    enTurno.puestos_cobertura.every((p) => p.guardia_actual) ? 'success' : 'warning'
                  }
                  size="sm"
                >
                  {enTurno.puestos_cobertura.filter((p) => p.guardia_actual).length}/
                  {enTurno.puestos_cobertura.length} puestos cubiertos
                </Badge>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0 flex-wrap">
            <Button
              variant={activeTab === 'libro' ? 'primary' : 'secondary'}
              size="sm"
              leftIcon={<BookOpen className="w-4 h-4" />}
              onClick={() => setActiveTab('libro')}
            >
              Libro de Novedades
            </Button>
            <Button
              variant={activeTab === 'cronograma' ? 'primary' : 'secondary'}
              size="sm"
              leftIcon={<Calendar className="w-4 h-4" />}
              onClick={() => setActiveTab('cronograma')}
            >
              Cronograma de Guardia ({cronograma.length})
            </Button>
          </div>
        </div>

        {enTurno?.puestos_cobertura && enTurno.puestos_cobertura.length > 0 ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3">
            {enTurno.puestos_cobertura.map((p) => {
              const g = p.guardia_actual;
              return (
                <div
                  key={p.id}
                  className="p-3.5 rounded-xl border text-xs flex flex-col justify-between gap-2.5 min-w-0 transition-shadow hover:shadow-sm"
                  style={{
                    backgroundColor: 'var(--color-surface)',
                    borderColor: g ? 'var(--color-border)' : '#f59e0b',
                  }}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-start gap-1.5 min-w-0">
                      <MapPin className="w-3.5 h-3.5 shrink-0 mt-0.5" style={{ color: 'var(--color-primary)' }} />
                      <span className="font-bold leading-snug break-words" style={{ color: 'var(--color-text-primary)' }}>
                        {p.nombre}
                      </span>
                    </div>
                    <span className="shrink-0 whitespace-nowrap">
                      <Badge variant={g ? 'success' : 'warning'} size="sm">
                        {g ? 'Cubierto' : 'Sin asignar'}
                      </Badge>
                    </span>
                  </div>

                  {g ? (
                    <div className="space-y-2 pt-1 border-t" style={{ borderColor: 'var(--color-border)' }}>
                      <div className="font-semibold truncate" style={{ color: 'var(--color-text-primary)' }} title={g.guardia_nombre}>
                        {g.guardia_nombre}
                      </div>
                      <div className="flex items-center justify-between gap-2 flex-wrap">
                        <a
                          href={`tel:${g.guardia_telefono}`}
                          className="inline-flex items-center gap-1 font-mono text-[11px] font-semibold hover:underline whitespace-nowrap"
                          style={{ color: 'var(--color-primary)' }}
                        >
                          <Phone className="w-3 h-3 shrink-0" /> {g.guardia_telefono}
                        </a>
                        {canCreateNovedad && currentTurno && !currentTurno.is_closed && (
                          <button
                            type="button"
                            onClick={() => {
                              setUbicacion(p.nombre);
                              setReportaModo('vigilante');
                              setReportadoPorNombre(g.guardia_nombre);
                              setReportadoPorDni(g.guardia_dni || '');
                              setIsModalOpen(true);
                            }}
                            className="px-2.5 py-1 rounded-lg font-semibold text-[11px] border hover:opacity-80 whitespace-nowrap shrink-0"
                            style={{ borderColor: 'var(--color-primary)', color: 'var(--color-primary)' }}
                          >
                            + Novedad
                          </button>
                        )}
                      </div>
                    </div>
                  ) : (
                    <div className="flex items-center justify-between gap-2 pt-1 border-t" style={{ borderColor: 'var(--color-border)' }}>
                      <span className="text-[11px]" style={{ color: 'var(--color-text-tertiary)' }}>
                        Sin guardia en turno
                      </span>
                      {canCreateNovedad && (
                        <button
                          type="button"
                          onClick={() => {
                            setCronoPuestoAreaId(p.id);
                            setCronoPuesto(p.nombre);
                            setIsCronogramaModalOpen(true);
                          }}
                          className="px-2.5 py-1 rounded-lg font-semibold text-[11px] border hover:opacity-80 whitespace-nowrap shrink-0"
                          style={{ borderColor: 'var(--color-primary)', color: 'var(--color-primary)' }}
                        >
                          + Asignar
                        </button>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        ) : enTurno && enTurno.en_turno_ahora.length > 0 ? (
          <div className="flex flex-wrap gap-3">
            {enTurno.en_turno_ahora.map((g) => (
              <div
                key={g.id}
                className="flex items-center gap-2 px-3 py-1.5 rounded-lg border text-xs"
                style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}
              >
                <span className="font-bold" style={{ color: 'var(--color-text-primary)' }}>
                  {g.guardia_nombre}
                </span>
                <span style={{ color: 'var(--color-text-tertiary)' }}>({g.puesto})</span>
                <a
                  href={`tel:${g.guardia_telefono}`}
                  className="inline-flex items-center gap-1 font-mono font-semibold hover:underline"
                  style={{ color: 'var(--color-primary)' }}
                >
                  <Phone className="w-3 h-3" /> {g.guardia_telefono}
                </a>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            No hay guardias asignados en el cronograma para este turno.
          </p>
        )}
      </Card>

      {activeTab === 'cronograma' ? (
        <Card className="p-5 space-y-4" style={{ borderColor: 'var(--color-border)' }}>
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h3 className="text-base font-bold" style={{ color: 'var(--color-text-primary)' }}>
                Cronograma de Guardias y Vigilantes
              </h3>
              <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
                Consulte quién cubre cada turno, su puesto y su número de contacto directo.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <input
                type="date"
                value={cronoFiltroFecha}
                onChange={(e) => {
                  const val = e.target.value;
                  setCronoFiltroFecha(val);
                  fetchCronogramaData(val || undefined);
                }}
                className="px-3 py-1.5 rounded-lg border text-xs"
                style={{
                  backgroundColor: 'var(--color-surface)',
                  borderColor: 'var(--color-border)',
                  color: 'var(--color-text-primary)',
                }}
              />
              {cronoFiltroFecha && (
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    setCronoFiltroFecha('');
                    fetchCronogramaData(undefined);
                  }}
                >
                  Ver Todos
                </Button>
              )}
              {canCreateNovedad && (
                <>
                  <Button
                    variant="secondary"
                    size="sm"
                    leftIcon={<MapPin className="w-4 h-4" />}
                    onClick={() => setIsPuestosModalOpen(true)}
                  >
                    Puestos ({puestos.length})
                  </Button>
                  <Button
                    variant="primary"
                    size="sm"
                    leftIcon={<Plus className="w-4 h-4" />}
                    onClick={() => setIsCronogramaModalOpen(true)}
                  >
                    Asignar Guardia
                  </Button>
                </>
              )}
            </div>
          </div>

          {cronogramaLoading ? (
            renderLoading()
          ) : cronograma.length === 0 ? (
            <div className="py-10 text-center text-xs" style={{ color: 'var(--color-text-tertiary)' }}>
              No hay asignaciones registradas para el filtro seleccionado.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b" style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-tertiary)' }}>
                    <th className="py-2.5 px-3 font-semibold uppercase">Fecha</th>
                    <th className="py-2.5 px-3 font-semibold uppercase">Turno</th>
                    <th className="py-2.5 px-3 font-semibold uppercase">Guardia / Vigilante</th>
                    <th className="py-2.5 px-3 font-semibold uppercase">Teléfono</th>
                    <th className="py-2.5 px-3 font-semibold uppercase">Puesto</th>
                    <th className="py-2.5 px-3 font-semibold uppercase">Observaciones</th>
                    {canCreateNovedad && <th className="py-2.5 px-3 font-semibold uppercase text-right">Acción</th>}
                  </tr>
                </thead>
                <tbody>
                  {cronograma.map((item) => (
                    <tr key={item.id} className="border-b" style={{ borderColor: 'var(--color-border)' }}>
                      <td className="py-2.5 px-3 font-mono whitespace-nowrap" style={{ color: 'var(--color-text-primary)' }}>
                        {formatDate(item.fecha)}
                      </td>
                      <td className="py-2.5 px-3 whitespace-nowrap">
                        <Badge variant="info" size="sm">{item.turno_display || getTurnoLabel(item.turno)}</Badge>
                      </td>
                      <td className="py-2.5 px-3">
                        <div className="font-semibold" style={{ color: 'var(--color-text-primary)' }}>
                          {item.guardia_nombre}
                        </div>
                        <div className="text-[11px] flex items-center gap-1.5" style={{ color: 'var(--color-text-tertiary)' }}>
                          <span>{item.guardia_usuario ? `Usuario: @${item.guardia_usuario_username}` : 'Vigilante Externo'}</span>
                          {item.guardia_dni && <span>· CI: {item.guardia_dni}</span>}
                        </div>
                      </td>
                      <td className="py-2.5 px-3 whitespace-nowrap">
                        <a
                          href={`tel:${item.guardia_telefono}`}
                          className="inline-flex items-center gap-1 font-mono font-semibold hover:underline"
                          style={{ color: 'var(--color-primary)' }}
                        >
                          <Phone className="w-3.5 h-3.5" /> {item.guardia_telefono}
                        </a>
                      </td>
                      <td className="py-2.5 px-3" style={{ color: 'var(--color-text-secondary)' }}>
                        {item.puesto || 'Garita Principal'}
                      </td>
                      <td className="py-2.5 px-3" style={{ color: 'var(--color-text-tertiary)' }}>
                        {item.observaciones || '—'}
                      </td>
                      {canCreateNovedad && (
                        <td className="py-2.5 px-3 text-right">
                          <button
                            type="button"
                            onClick={() => handleEliminarCronograma(item.id)}
                            className="p-1.5 rounded-lg hover:bg-red-50 text-red-600 transition-colors"
                            title="Eliminar asignación"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      ) : (
        <>

      {turnos.length > 1 && (
        <Card className="p-4" style={{ borderColor: 'var(--color-border)' }}>
          <label className="block text-xs font-medium mb-2" style={{ color: 'var(--color-text-secondary)' }}>
            Cambiar turno:
          </label>
          <div className="flex flex-wrap gap-2">
            {turnos.map((t) => (
              <button
                key={t.id}
                onClick={() => { setCurrentTurno(t); fetchEntradas(t.id); }}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                  currentTurno?.id === t.id ? 'shadow-sm' : ''
                }`}
                style={{
                  backgroundColor: currentTurno?.id === t.id ? 'var(--color-primary)' : t.is_closed ? 'var(--color-surface)' : 'var(--color-success)',
                  color: currentTurno?.id === t.id ? 'var(--color-text-on-primary)' : t.is_closed ? 'var(--color-text-tertiary)' : 'var(--color-text-on-success)',
                  borderColor: 'var(--color-border)',
                  borderWidth: '1px',
                  borderStyle: 'solid',
                  opacity: t.is_closed ? 0.6 : 1,
                }}
              >
                {t.numero_folio} {t.is_closed ? '🔒' : '📝'}
              </button>
            ))}
          </div>
        </Card>
      )}

      <div className="space-y-4">
        {puestos.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-xs font-semibold mr-1" style={{ color: 'var(--color-text-secondary)' }}>
              Filtrar por puesto:
            </span>
            <button
              type="button"
              onClick={() => setFiltroPuesto('')}
              className={`px-2.5 py-1 rounded-lg text-xs font-semibold border transition-colors ${
                !filtroPuesto ? 'bg-blue-600 text-white border-blue-600' : ''
              }`}
              style={filtroPuesto ? { borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)' } : undefined}
            >
              Todos ({entradas.length})
            </button>
            {puestos.map((p) => {
              const count = entradas.filter(
                (e) => (e.ubicacion_nombre || '').toLowerCase() === p.nombre.toLowerCase()
              ).length;
              const active = filtroPuesto === p.nombre;
              return (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => setFiltroPuesto(active ? '' : p.nombre)}
                  className={`px-2.5 py-1 rounded-lg text-xs font-semibold border transition-colors ${
                    active ? 'bg-blue-600 text-white border-blue-600' : ''
                  }`}
                  style={!active ? { borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)' } : undefined}
                >
                  {p.nombre} ({count})
                </button>
              );
            })}
          </div>
        )}
        {loading ? renderLoading() : entradas.length === 0 ? renderEmpty() : (
          <DataTable
            columns={entradaColumns}
            data={
              filtroPuesto
                ? entradas.filter((e) => (e.ubicacion_nombre || '').toLowerCase() === filtroPuesto.toLowerCase())
                : entradas
            }
            keyAccessor="id"
            emptyMessage="No hay novedades asentadas para este filtro."
            pagination={{
              enabled: true,
              pageSize: 15,
              showPageSize: true,
              showTotal: true,
            }}
          />
        )}
      </div>
        </>
      )}

      <Modal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        title="Asentar Nueva Novedad de Guardia"
        size="lg"
      >
        <form onSubmit={handleCreateNovedad} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <Select
              label="Tipo de Novedad"
              value={tipo}
              onChange={(value) => setTipo(value)}
              options={[
                { value: 'ronda', label: 'Ronda Perimetral' },
                { value: 'relevo', label: 'Relevo de Guardia' },
                { value: 'incidente', label: 'Incidente / Acceso no autorizado' },
                { value: 'averia', label: 'Avería o Falla Técnica' },
                { value: 'comunicacion', label: 'Reporte / Comunicación' },
                { value: 'visita_imprevista', label: 'Visita Imprevista' },
                { value: 'fe_erratas', label: 'FE Erratas / Corrección' },
                { value: 'otra', label: 'Otra Observación' },
              ]}
            />

            <Select
              label="Nivel de Severidad"
              value={severidad}
              onChange={(value) => setSeveridad(value as any)}
              options={[
                { value: 'info', label: 'Informativo (Verde)' },
                { value: 'leve', label: 'Leve (Gris)' },
                { value: 'moderado', label: 'Moderado (Amarillo)' },
                { value: 'critico', label: 'Crítico (Rojo)' },
              ]}
            />
          </div>

          <div className="p-3 rounded-xl border space-y-2.5" style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}>
            <span className="block text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--color-text-secondary)' }}>
              Personal de Seguridad / Vigilante en Ronda
            </span>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => setReportaModo('activo')}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors ${
                  reportaModo === 'activo' ? 'bg-blue-600 text-white border-blue-600' : ''
                }`}
                style={reportaModo !== 'activo' ? { borderColor: 'var(--color-border)', color: 'var(--color-text-primary)' } : undefined}
              >
                Usuario activo ({user?.nombre_completo || user?.username})
              </button>
              <button
                type="button"
                onClick={() => setReportaModo('vigilante')}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors ${
                  reportaModo === 'vigilante' ? 'bg-blue-600 text-white border-blue-600' : ''
                }`}
                style={reportaModo !== 'vigilante' ? { borderColor: 'var(--color-border)', color: 'var(--color-text-primary)' } : undefined}
              >
                Vigilante reporta al Supervisor
              </button>
            </div>

            {reportaModo === 'vigilante' && (
              <div className="space-y-2 pt-1">
                {(enTurno?.en_turno_ahora?.length || cronograma.length) > 0 && (
                  <Select
                    label="Seleccionar Vigilante del Cronograma (Opcional)"
                    value=""
                    onChange={(val) => {
                      const found = [...(enTurno?.en_turno_ahora || []), ...cronograma].find((g) => g.id === val);
                      if (found) {
                        setReportadoPorNombre(found.guardia_nombre);
                        setReportadoPorDni(found.guardia_dni || '');
                        if (found.puesto) setUbicacion(found.puesto);
                      }
                    }}
                    options={[
                      { value: '', label: '-- Elegir guardia en turno --' },
                      ...[...(enTurno?.en_turno_ahora || []), ...cronograma]
                        .filter((v, i, arr) => arr.findIndex((x) => x.id === v.id) === i)
                        .map((g) => ({
                          value: g.id,
                          label: `${g.guardia_nombre} (${g.puesto})`,
                        })),
                    ]}
                  />
                )}
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                  <div className="sm:col-span-2">
                    <Input
                      label="Nombre del Vigilante que Reporta"
                      placeholder="Ej. Oficial José Gregorio Rivas"
                      value={reportadoPorNombre}
                      onChange={(e) => setReportadoPorNombre(e.target.value)}
                      required
                    />
                  </div>
                  <Input
                    label="Cédula / DNI (Opcional)"
                    placeholder="V-19222333"
                    value={reportadoPorDni}
                    onChange={(e) => setReportadoPorDni(e.target.value)}
                  />
                </div>
              </div>
            )}
          </div>

          <div className="space-y-1.5">
            <Input
              label="Ubicación en Sede"
              value={ubicacion}
              onChange={(e) => setUbicacion(e.target.value)}
              required
            />
            <div className="flex flex-wrap gap-1.5">
              {(puestos.length > 0
                ? puestos.map((p) => p.nombre)
                : ['Garita Principal', 'Portón Vehicular', 'Recepción / Lobby', 'Sótano', 'Estacionamiento']
              ).map((u) => (
                <button
                  key={u}
                  type="button"
                  onClick={() => setUbicacion(u)}
                  className="text-[11px] px-2 py-0.5 rounded-md border hover:opacity-80"
                  style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)' }}
                >
                  {u}
                </button>
              ))}
            </div>
          </div>

          <RichTextEditor
            label="Descripción de los Hechos (Inmutable tras confirmar)"
            placeholder="Describa con precisión qué sucedió... Puede usar negritas, listas o citas."
            value={descripcion}
            onChange={setDescripcion}
            minHeight="135px"
            maxChars={4000}
            required
          />

          <RichTextEditor
            label="Acciones Tomadas (Opcional)"
            placeholder="Ej. Se notificó a la cuadrilla de guardia y se resguardó el área..."
            value={acciones}
            onChange={setAcciones}
            minHeight="90px"
            maxChars={2000}
          />

          <div className="p-3 rounded-xl border text-xs" style={{ backgroundColor: 'var(--color-warning)', borderColor: 'var(--color-warning)', color: 'var(--color-text-on-warning)' }}>
            ⚖️ <strong>Aviso Legal:</strong> Este registro se sella con timestamp del servidor (NTP) y genera un hash criptográfico. No podrá ser editado ni borrado.
          </div>

          <div className="flex justify-end gap-2 pt-2 border-t" style={{ borderColor: 'var(--color-border)' }}>
            <Button variant="secondary" type="button" onClick={() => setIsModalOpen(false)}>Cancelar</Button>
            <Button variant="primary" type="submit" isLoading={isSubmitting}>
              Asentar Registro Permanente ✓
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={isCierreModalOpen}
        onClose={() => setIsCierreModalOpen(false)}
        title="Sello Criptográfico y Validación QR"
        size="md"
      >
        <div className="space-y-4 text-center">
          <div className="p-4 rounded-2xl border space-y-3" style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}>
            <div className="w-32 h-32 bg-white p-2 rounded-xl mx-auto flex items-center justify-center">
              <QrCode className="w-28 h-28" style={{ color: 'var(--color-text-primary)' }} />
            </div>
            <div>
              <span className="text-xs uppercase font-bold font-mono" style={{ color: 'var(--color-primary)' }}>
                Merkle Root Seal Hash
              </span>
              <p className="font-mono text-[11px] break-all mt-1" style={{ color: 'var(--color-text-secondary)' }}>
                {currentTurno?.seal_hash || 'Pendiente de sellado'}
              </p>
            </div>
          </div>

          <div className="text-xs space-y-1 text-left p-3 rounded-xl border" style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)', color: 'var(--color-text-secondary)' }}>
            <div><strong>Folio Oficial:</strong> {currentTurno?.numero_folio || '—'}</div>
            <div><strong>Fecha:</strong> {currentTurno ? formatDate(currentTurno.fecha) : '—'}</div>
            <div><strong>Turno:</strong> {currentTurno ? getTurnoLabel(currentTurno.turno) : '—'}</div>
            <div><strong>Total Entradas Asentadas:</strong> {entradas.length}</div>
            <div><strong>Guardia Responsable:</strong> {currentTurno?.guardia_relevo_nombre || '—'}</div>
            <div><strong>Supervisor:</strong> {currentTurno?.supervisor_cierre_nombre || '—'}</div>
            <div><strong>Validez Jurídica:</strong> Ley de Mensajes de Datos y Firmas Electrónicas (LMDFE Art. 16)</div>
          </div>

          <div className="flex justify-between gap-2 pt-2">
            <Button variant="secondary" onClick={() => setIsCierreModalOpen(false)}>Cerrar</Button>
            <Button variant="primary" leftIcon={<Printer className="w-4 h-4" />} onClick={handleGenerarPDF}>
              Imprimir Certificado Oficial
            </Button>
          </div>
        </div>
      </Modal>

      <Modal
        isOpen={isQRModalOpen}
        onClose={() => setIsQRModalOpen(false)}
        title="Validación QR / Sello de Turno"
        size="lg"
      >
        <div className="space-y-4">
          {currentTurno && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div className="text-center p-4 rounded-xl border" style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}>
                <h4 className="text-xs font-semibold uppercase tracking-wider mb-2" style={{ color: 'var(--color-text-tertiary)' }}>
                  Código QR de Validación
                </h4>
                <div className="w-48 h-48 bg-white p-4 rounded-lg mx-auto flex items-center justify-center">
                  <QrCode className="w-44 h-44" style={{ color: 'var(--color-text-primary)' }} />
                </div>
                <p className="text-xs mt-2 font-mono break-all" style={{ color: 'var(--color-text-secondary)' }}>
                  {currentTurno.numero_folio} | {currentTurno.seal_hash || 'Pendiente de sellado'}
                </p>
              </div>

              <div className="space-y-3 text-left">
                <div className="p-3 rounded-lg border" style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}>
                  <h4 className="text-xs font-semibold uppercase tracking-wider mb-2" style={{ color: 'var(--color-text-tertiary)' }}>
                    Información del Turno
                  </h4>
                  <div className="text-sm space-y-1" style={{ color: 'var(--color-text-primary)' }}>
                    <div><strong>Folio:</strong> {currentTurno.numero_folio}</div>
                    <div><strong>Fecha:</strong> {formatDate(currentTurno.fecha)}</div>
                    <div><strong>Tipo:</strong> {getTurnoLabel(currentTurno.turno)}</div>
                    <div><strong>Guardia:</strong> {currentTurno.guardia_relevo_nombre}</div>
                    <div><strong>Supervisor:</strong> {currentTurno.supervisor_cierre_nombre || '—'}</div>
                    <div><strong>Estado:</strong> {currentTurno.is_closed ? '🔒 Sellado' : '📝 Abierto'}</div>
                    <div><strong>Hash de Cierre:</strong> <span className="font-mono text-[11px] break-all">{currentTurno.seal_hash || 'Pendiente'}</span></div>
                  </div>
                </div>

                <div className="p-3 rounded-lg border" style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}>
                  <h4 className="text-xs font-semibold uppercase tracking-wider mb-2" style={{ color: 'var(--color-text-tertiary)' }}>
                    Entradas Asentadas ({entradas.length})
                  </h4>
                  <div className="max-h-48 overflow-y-auto text-sm font-mono text-[11px] space-y-1" style={{ color: 'var(--color-text-secondary)' }}>
                    {entradas.length === 0 ? (
                      <p style={{ color: 'var(--color-text-tertiary)' }}>Sin entradas</p>
                    ) : (
                      entradas.map((e) => (
                        <div key={e.id} className="flex justify-between border-b pb-1" style={{ borderColor: 'var(--color-border)' }}>
                          <span>#{e.numero_entrada} {e.tipo}</span>
                          <span>{formatTime(e.created_at)}</span>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      </Modal>

      <Modal
        isOpen={isCronogramaModalOpen}
        onClose={() => setIsCronogramaModalOpen(false)}
        title="Asignar Guardia al Cronograma"
        size="md"
      >
        <form onSubmit={handleCrearCronograma} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Input
              label="Fecha"
              type="date"
              value={cronoFecha}
              onChange={(e) => setCronoFecha(e.target.value)}
              required
            />
            <Select
              label="Turno"
              value={cronoTurno}
              onChange={(val) => setCronoTurno(val as TurnoCodigo)}
              options={[
                { value: 'manana', label: 'Mañana (06:00–14:00)' },
                { value: 'tarde', label: 'Tarde (14:00–22:00)' },
                { value: 'noche', label: 'Noche (22:00–06:00)' },
              ]}
            />
          </div>

          <div className="flex gap-2">
            <Button
              type="button"
              size="sm"
              variant={cronoModo === 'externo' ? 'primary' : 'secondary'}
              onClick={() => { setCronoModo('externo'); setCronoUsuarioId(''); }}
            >
              Vigilante Externo
            </Button>
            <Button
              type="button"
              size="sm"
              variant={cronoModo === 'sistema' ? 'primary' : 'secondary'}
              onClick={() => setCronoModo('sistema')}
            >
              Usuario del Sistema ({guardiasSistema.length})
            </Button>
          </div>

          {cronoModo === 'sistema' ? (
            <Select
              label="Seleccionar Guardia del Sistema"
              value={cronoUsuarioId}
              onChange={(uid) => {
                setCronoUsuarioId(uid);
                const found = guardiasSistema.find((g) => g.id === uid);
                if (found) setCronoNombre(found.nombre_completo);
              }}
              options={[
                { value: '', label: '-- Seleccione un usuario --' },
                ...guardiasSistema.map((g) => ({
                  value: g.id,
                  label: `${g.nombre_completo} (@${g.username})`,
                })),
              ]}
            />
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <Input
                label="Nombre Completo del Vigilante"
                placeholder="Ej: Carlos Mendoza"
                value={cronoNombre}
                onChange={(e) => setCronoNombre(e.target.value)}
                required
              />
              <Input
                label="Cédula / DNI (Opcional)"
                placeholder="Ej: V-18456789"
                value={cronoDni}
                onChange={(e) => setCronoDni(e.target.value)}
              />
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Input
              label="Teléfono de Contacto"
              placeholder="Ej: +584141234567"
              value={cronoTelefono}
              onChange={(e) => setCronoTelefono(e.target.value)}
              required
            />
            <Select
              label="Puesto / Punto de Vigilancia"
              value={cronoPuestoAreaId || '__CUSTOM__'}
              onChange={(val) => {
                setCronoPuestoAreaId(val);
                if (val === '__CUSTOM__') {
                  setCronoPuesto('');
                } else {
                  const found = puestos.find((p) => p.id === val);
                  if (found) setCronoPuesto(found.nombre);
                }
              }}
              options={[
                ...puestos.map((p) => ({ value: p.id, label: p.nombre })),
                { value: '__CUSTOM__', label: '+ Otro puesto (escribir manual)' },
              ]}
            />
          </div>

          {(!puestos.length || cronoPuestoAreaId === '__CUSTOM__') && (
            <Input
              label="Nombre del Puesto / Garita"
              placeholder="Ej: Sótano / Garita 1 Estacionamiento"
              value={cronoPuesto}
              onChange={(e) => setCronoPuesto(e.target.value)}
              required
            />
          )}

          <Input
            label="Observaciones (Opcional)"
            placeholder="Notas de relevo o consignas especiales"
            value={cronoObs}
            onChange={(e) => setCronoObs(e.target.value)}
          />

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setIsCronogramaModalOpen(false)}>
              Cancelar
            </Button>
            <Button type="submit" variant="primary" isLoading={isSubmitting}>
              Guardar Asignación
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={isPuestosModalOpen}
        onClose={() => setIsPuestosModalOpen(false)}
        title="Puestos y Puntos de Vigilancia de la Sede"
        size="md"
      >
        <div className="space-y-4">
          <form onSubmit={handleCrearPuesto} className="space-y-3 p-3 rounded-xl border" style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <Input
                label="Nombre del Puesto / Punto"
                placeholder="Ej: Sótano / Garita 1 Estacionamiento"
                value={nuevoPuestoNombre}
                onChange={(e) => setNuevoPuestoNombre(e.target.value)}
                required
              />
              <Input
                label="Referencia / Ubicación (Opcional)"
                placeholder="Ej: Nivel -1, acceso vehicular"
                value={nuevoPuestoDesc}
                onChange={(e) => setNuevoPuestoDesc(e.target.value)}
              />
            </div>
            <div className="flex justify-end">
              <Button type="submit" variant="primary" size="sm" leftIcon={<Plus className="w-4 h-4" />} isLoading={isSubmitting}>
                Agregar Puesto
              </Button>
            </div>
          </form>

          <div className="space-y-2 max-h-64 overflow-y-auto">
            {puestos.length === 0 ? (
              <p className="text-xs text-center py-4" style={{ color: 'var(--color-text-tertiary)' }}>
                No hay puestos registrados en esta sede.
              </p>
            ) : (
              puestos.map((p) => (
                <div
                  key={p.id}
                  className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg border text-xs"
                  style={{ borderColor: 'var(--color-border)' }}
                >
                  <div>
                    <div className="font-semibold flex items-center gap-1.5" style={{ color: 'var(--color-text-primary)' }}>
                      <MapPin className="w-3.5 h-3.5" style={{ color: 'var(--color-primary)' }} />
                      {p.nombre}
                    </div>
                    {p.descripcion && (
                      <div className="text-[11px]" style={{ color: 'var(--color-text-tertiary)' }}>
                        {p.descripcion}
                      </div>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => handleEliminarPuesto(p.id, p.nombre)}
                    className="p-1.5 rounded-lg hover:bg-red-50 text-red-600 transition-colors"
                    title="Desactivar puesto"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      </Modal>

      {/* Modal Detalle del Asiento + Imprimir PDF */}
      <Modal
        isOpen={!!selectedEntrada}
        onClose={() => setSelectedEntrada(null)}
        title={selectedEntrada ? `Detalle del Asiento #${selectedEntrada.numero_entrada}` : 'Detalle del Asiento'}
        size="lg"
      >
        {selectedEntrada && (
          <div className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
              <div className="p-3 rounded-xl border" style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}>
                <span className="block text-[11px] uppercase font-bold" style={{ color: 'var(--color-text-tertiary)' }}>Tipo / Severidad</span>
                <div className="mt-1 flex items-center gap-2">
                  <span className="font-bold" style={{ color: 'var(--color-text-primary)' }}>
                    {selectedEntrada.tipo.replace('_', ' ').toUpperCase()}
                  </span>
                  <Badge variant={getSeverityVariant(selectedEntrada.severidad)} size="sm">
                    {selectedEntrada.severidad.toUpperCase()}
                  </Badge>
                </div>
              </div>
              <div className="p-3 rounded-xl border" style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}>
                <span className="block text-[11px] uppercase font-bold" style={{ color: 'var(--color-text-tertiary)' }}>Fecha / Hora y Ubicación</span>
                <div className="mt-1 font-mono text-xs" style={{ color: 'var(--color-text-primary)' }}>
                  {formatTime(selectedEntrada.created_at)} · {selectedEntrada.ubicacion_nombre || 'Sin ubicación'}
                </div>
              </div>
              <div className="p-3 rounded-xl border" style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}>
                <span className="block text-[11px] uppercase font-bold" style={{ color: 'var(--color-text-tertiary)' }}>Vigilante en Ronda / Reporta</span>
                <div className="mt-1 font-semibold" style={{ color: 'var(--color-text-primary)' }}>
                  {selectedEntrada.reportado_por_nombre || selectedEntrada.guardia_nombre}
                </div>
                {selectedEntrada.reportado_por_dni && (
                  <div className="text-xs font-mono" style={{ color: 'var(--color-text-secondary)' }}>
                    DNI: {selectedEntrada.reportado_por_dni}
                  </div>
                )}
              </div>
              <div className="p-3 rounded-xl border" style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}>
                <span className="block text-[11px] uppercase font-bold" style={{ color: 'var(--color-text-tertiary)' }}>Registrado en Sistema por</span>
                <div className="mt-1 font-semibold" style={{ color: 'var(--color-text-primary)' }}>
                  {selectedEntrada.guardia_nombre}
                </div>
                <div className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
                  Folio: {currentTurno?.numero_folio || '—'}
                </div>
              </div>
            </div>

            <div className="p-3.5 rounded-xl border space-y-2" style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}>
              <div>
                <span className="block text-[11px] uppercase font-bold mb-1" style={{ color: 'var(--color-text-tertiary)' }}>
                  Descripción de los Hechos
                </span>
                <div
                  className="text-sm leading-relaxed [&_ul]:list-disc [&_ul]:pl-5 [&_ol]:list-decimal [&_ol]:pl-5 [&_blockquote]:border-l-4 [&_blockquote]:pl-3 [&_blockquote]:italic"
                  style={{ color: 'var(--color-text-primary)' }}
                  dangerouslySetInnerHTML={{ __html: sanitizeRichHtml(selectedEntrada.descripcion) }}
                />
              </div>
              <div className="pt-2 border-t" style={{ borderColor: 'var(--color-border)' }}>
                <span className="block text-[11px] uppercase font-bold mb-1" style={{ color: 'var(--color-text-tertiary)' }}>
                  Acciones Tomadas
                </span>
                {stripHtmlToText(selectedEntrada.acciones_tomadas || '') ? (
                  <div
                    className="text-sm leading-relaxed [&_ul]:list-disc [&_ul]:pl-5 [&_ol]:list-decimal [&_ol]:pl-5"
                    style={{ color: 'var(--color-text-secondary)' }}
                    dangerouslySetInnerHTML={{ __html: sanitizeRichHtml(selectedEntrada.acciones_tomadas || '') }}
                  />
                ) : (
                  <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
                    Sin acciones adicionales registradas.
                  </p>
                )}
              </div>
            </div>

            <div className="p-3 rounded-xl border text-xs font-mono break-all" style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)', color: 'var(--color-text-tertiary)' }}>
              <strong>SHA-256:</strong> {selectedEntrada.entry_hash}
            </div>

            <div className="flex justify-between items-center gap-2 pt-2 border-t" style={{ borderColor: 'var(--color-border)' }}>
              <div>
                {canCreateNovedad && !currentTurno?.is_closed && selectedEntrada.tipo !== 'fe_erratas' && (
                  <Button
                    variant="secondary"
                    onClick={async () => {
                      const Swal = (await import('sweetalert2')).default;
                      const res = await Swal.fire({
                        title: `Fe de Erratas (Asiento #${selectedEntrada.numero_entrada})`,
                        text: 'El asiento original permanece intacto e inmutable. Se creará un nuevo asiento de corrección.',
                        input: 'textarea',
                        inputLabel: 'Descripción corregida / aclaratoria',
                        inputPlaceholder: 'Indique la corrección formal...',
                        showCancelButton: true,
                        confirmButtonText: 'Asentar Fe de Erratas',
                        cancelButtonText: 'Cancelar',
                        inputValidator: (v) => (!v || v.trim().length < 10 ? 'Mínimo 10 caracteres.' : null),
                      });
                      if (!res.isConfirmed || !res.value) return;
                      try {
                        await crearFeErratas(sedeId, selectedEntrada.id, String(res.value).trim(), 'Corrección formal de asiento');
                        setSelectedEntrada(null);
                        if (currentTurno) await fetchEntradas(currentTurno.id);
                        swalSuccess('Fe de Erratas asentada', 'Se registró el nuevo asiento de corrección sin alterar el original.');
                      } catch (err) {
                        showError(err, 'No se pudo asentar la Fe de Erratas.');
                      }
                    }}
                  >
                    Asentar Fe de Erratas
                  </Button>
                )}
              </div>
              <div className="flex gap-2">
                <Button variant="secondary" onClick={() => setSelectedEntrada(null)}>Cerrar</Button>
                {canGeneratePDF && (
                  <Button
                    variant="primary"
                    leftIcon={<Printer className="w-4 h-4" />}
                    onClick={() => handleGenerarEntradaPDF(selectedEntrada)}
                  >
                    Imprimir PDF del Asiento
                  </Button>
                )}
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
};

export default NovedadesPage;