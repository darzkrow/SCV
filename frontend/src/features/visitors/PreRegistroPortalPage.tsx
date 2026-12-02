import React, { useState, useEffect, useCallback } from 'react';
import { useAuthStore } from '../../stores/authStore';
import { Button, Card, Badge, Input, Select, Modal } from '../../design-system';
import { CalendarPlus, CheckCircle, Clock, User, Building2, RefreshCw, AlertCircle, Plus, Trash2, Search, QrCode } from 'lucide-react';
import { QrCodeBox } from '../../components/common/QrCodeBox';
import { preRegistrarVisita, listVisitas, listEmpresas, createEmpresa, type EmpresaItem } from '../../api/visitors';
import { listDepartamentos, getTerritorioCascade } from '../../api/config';
import type { Departamento, Visita, TerritorioEstado } from '../../types';
import {
  CEDULA_STATUS_TEXT,
  isCedulaConsultable,
  lookupCedulaNombre,
  type CedulaLookupStatus,
} from '../../utils/cedulaLookup';
import { friendlyBackendErrors, validatePreRegistro } from '../../utils/formErrors';

export const PreRegistroPortalPage: React.FC = () => {
  const { user, sedeActiva } = useAuthStore();
  const sedeId = sedeActiva?.id || '';
  const userDeptoId = user?.rol_global !== 'super_admin' ? user?.departamento_id || user?.departamento || '' : '';

  const [departamentos, setDepartamentos] = useState<Departamento[]>([]);
  const [territorio, setTerritorio] = useState<TerritorioEstado[]>([]);
  const [selectedEstado, setSelectedEstado] = useState<string>('');
  const [selectedSedeId, setSelectedSedeId] = useState<string>('');
  const [empresas, setEmpresas] = useState<EmpresaItem[]>([]);
  const [empresaSearch, setEmpresaSearch] = useState('');
  const [showNewEmpresa, setShowNewEmpresa] = useState(false);
  const [newEmpresaForm, setNewEmpresaForm] = useState({ nombre: '', rif: '' });
  const [citas, setCitas] = useState<Visita[]>([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [createdCode, setCreatedCode] = useState<string | null>(null);
  const [isFormModalOpen, setIsFormModalOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [qrTarget, setQrTarget] = useState<{
    codigo: string;
    nombre: string;
    fecha: string;
    destino: string;
  } | null>(null);
  const [acompanantes, setAcompanantes] = useState<
    Array<{ tipo_documento: 'V' | 'E' | 'J' | 'G' | 'P'; dni: string; nombre_completo: string; telefono_e164: string }>
  >([]);

  const [form, setForm] = useState({
    tipo_documento: 'V',
    dni: '',
    nombre_completo: '',
    telefono_e164: '+58',
    departamento: '',
    sede_unidad: '',
    anfitrion_nombre: user?.nombre_completo || user?.username || '',
    motivo_categoria: 'EMPRESA' as 'EMPRESA' | 'PERSONAL' | 'MEDICA' | 'EX_TRABAJADOR' | 'JUBILADO',
    empresa: '',
    empresa_procedencia: '',
    familiar_de_empleado: '',
    parentesco: '',
    fecha_cita: new Date().toISOString().slice(0, 10),
    hora_cita_estimada: '09:00',
    tipo_ingreso: 'PEATONAL' as 'PEATONAL' | 'VEHICULAR' | 'ACOMPAÑADO',
    numero_acompanantes: 0,
    observaciones_recepcion: '',
    consentimiento_datos: true,
  });

  const targetSedeId = selectedSedeId || sedeId;

  // Autocompletado de nombre por cédula (SQLite local / API Cedula.com.ve)
  const [cedulaStatus, setCedulaStatus] = useState<CedulaLookupStatus | 'loading' | null>(null);
  const autoNombreRef = React.useRef('');

  useEffect(() => {
    if (!sedeId || !isCedulaConsultable(form.tipo_documento, form.dni)) {
      setCedulaStatus(null);
      return;
    }
    let cancelled = false;
    setCedulaStatus('loading');
    const timer = setTimeout(async () => {
      const res = await lookupCedulaNombre(sedeId, form.tipo_documento, form.dni);
      if (cancelled) return;
      setCedulaStatus(res.status);
      if (res.status === 'ok' && res.nombre) {
        setForm((f) =>
          !f.nombre_completo.trim() || f.nombre_completo === autoNombreRef.current
            ? ((autoNombreRef.current = res.nombre!), { ...f, nombre_completo: res.nombre! })
            : f
        );
      }
    }, 600);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [form.tipo_documento, form.dni, sedeId]);

  const sedesDelEstado =
    territorio.find((e) => e.estado === selectedEstado)?.sedes || [];
  const sedeDestinoObj = sedesDelEstado.find((s) => s.id === targetSedeId) || sedesDelEstado[0];
  const unidadesDestino = sedeDestinoObj?.unidades || [];

  const loadData = useCallback(async () => {
    const activeId = selectedSedeId || sedeId;
    if (!activeId) return;
    setLoading(true);
    try {
      const [deptosRes, visitasRes, empresasRes, terrRes] = await Promise.allSettled([
        listDepartamentos(activeId, { page_size: 100 }),
        listVisitas(activeId, { page_size: 100 }),
        listEmpresas(activeId),
        getTerritorioCascade(),
      ]);
      if (terrRes.status === 'fulfilled' && Array.isArray(terrRes.value?.estados)) {
        const estadosList = terrRes.value.estados;
        setTerritorio(estadosList);
        if (!selectedSedeId && estadosList.length > 0) {
          const matchEstado =
            estadosList.find((est) => est.sedes.some((s) => s.id === activeId)) || estadosList[0];
          const matchSede =
            matchEstado.sedes.find((s) => s.id === activeId) || matchEstado.sedes[0];
          setSelectedEstado(matchEstado.estado);
          if (matchSede) {
            setSelectedSedeId(matchSede.id);
            if (matchSede.unidades.length > 0 && !form.sede_unidad) {
              setForm((f) => ({ ...f, sede_unidad: matchSede.unidades[0].id }));
            }
          }
        }
      }
      if (empresasRes.status === 'fulfilled') {
        setEmpresas(Array.isArray(empresasRes.value) ? empresasRes.value : []);
      }
      if (deptosRes.status === 'fulfilled') {
        const rawDeptos = deptosRes.value;
        const deptList = (Array.isArray(rawDeptos) ? rawDeptos : (rawDeptos as any)?.data || []).filter((d: Departamento) => d.activo !== false);
        setDepartamentos(deptList);
        if (userDeptoId) {
          setForm((f) => ({ ...f, departamento: userDeptoId }));
        } else if (deptList.length > 0 && !form.departamento) {
          setForm((f) => ({ ...f, departamento: deptList[0].id }));
        }
      }
      if (visitasRes.status === 'fulfilled') {
        const rawVisitas = visitasRes.value;
        const visitasList = (Array.isArray(rawVisitas) ? rawVisitas : (rawVisitas as any)?.data || []).filter((v: Visita) => v.estado === 'PRE_REGISTRADO');
        setCitas(visitasList);
      }
    } catch (err) {
      console.error('Error cargando portal de pre-registro:', err);
    } finally {
      setLoading(false);
    }
  }, [sedeId, selectedSedeId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    if (form.motivo_categoria === 'EMPRESA' && sedeId && empresas.length === 0) {
      listEmpresas(sedeId).then((list) => {
        if (Array.isArray(list)) setEmpresas(list);
      }).catch(() => {});
    }
  }, [form.motivo_categoria, sedeId, empresas.length]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!targetSedeId) return;
    setErrorMsg(null);
    setCreatedCode(null);
    const prevalidation = validatePreRegistro(form);
    if (prevalidation.length > 0) {
      setErrorMsg(prevalidation.join('\n'));
      return;
    }
    setSubmitting(true);
    try {
      const validAcomp = acompanantes.filter((a) => a.dni.trim() && a.nombre_completo.trim());
      const dniClean = form.dni.trim().toUpperCase();
      const formattedDni = dniClean.includes('-') ? dniClean : `${form.tipo_documento}-${dniClean}`;
      const payloadBase: any = {
        ...form,
        dni: formattedDni,
        telefono_e164: form.telefono_e164.replace(/[\s-]/g, ''),
        empresa: form.empresa || undefined,
        sede_unidad: form.sede_unidad || undefined,
        departamento: form.sede_unidad ? undefined : (form.departamento || undefined),
        numero_acompanantes: validAcomp.length,
      };
      const res: any = await preRegistrarVisita(targetSedeId, payloadBase);
      const codes: string[] = [res?.data?.codigo_visita || res?.codigo_visita || 'OK'];

      // Registrar cada acompañante de forma individual (misma empresa/destino, sin compartir vehículo)
      for (const ac of validAcomp) {
        const acDniClean = ac.dni.trim().toUpperCase();
        const acFormattedDni = acDniClean.includes('-') ? acDniClean : `${ac.tipo_documento}-${acDniClean}`;
        const obsBase = form.observaciones_recepcion ? `${form.observaciones_recepcion} · ` : '';
        const acRes: any = await preRegistrarVisita(targetSedeId, {
          ...payloadBase,
          tipo_documento: ac.tipo_documento,
          dni: acFormattedDni,
          nombre_completo: ac.nombre_completo.trim(),
          telefono_e164: ac.telefono_e164.trim() || '+584120000000',
          tipo_ingreso: 'PEATONAL',
          numero_acompanantes: 0,
          observaciones_recepcion: `${obsBase}[Acompañante de ${form.nombre_completo.trim().toUpperCase()}]`,
        } as any);
        codes.push(acRes?.data?.codigo_visita || acRes?.codigo_visita || 'OK');
      }

      setCreatedCode(codes.join(', '));
      setQrTarget({
        codigo: codes[0],
        nombre: form.nombre_completo.trim(),
        fecha: `${form.fecha_cita} ${form.hora_cita_estimada}`,
        destino: form.anfitrion_nombre,
      });
      setIsFormModalOpen(false);
      setForm((f) => ({
        ...f,
        dni: '',
        nombre_completo: '',
        telefono_e164: '+58',
        empresa_procedencia: '',
        familiar_de_empleado: '',
        parentesco: '',
        observaciones_recepcion: '',
      }));
      setAcompanantes([]);
      await loadData();
    } catch (err: any) {
      const details = err?.response?.data?.error?.details;
      const status = err?.response?.status;
      const fallback =
        !err?.response
          ? 'No hay conexión con el servidor. Verifique su red e intente nuevamente.'
          : status >= 500
          ? 'Ocurrió un problema en el sistema. Intente nuevamente en unos minutos.'
          : status === 403
          ? 'No tiene permiso para registrar citas en esta sede.'
          : 'No se pudo registrar la cita. Revise los datos e intente nuevamente.';
      setErrorMsg(friendlyBackendErrors(details, fallback).join('\n'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Cabecera */}
      <div
        className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-6 rounded-2xl border shadow-sm"
        style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
      >
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-bold flex items-center gap-2" style={{ color: 'var(--color-text-primary)' }}>
              <CalendarPlus className="w-6 h-6" style={{ color: 'var(--color-primary)' }} /> Portal de Pre-Registro de Visitas
            </h2>
            <Badge variant="info">{sedeActiva ? `${sedeActiva.codigo} - ${sedeActiva.nombre}` : 'Sin sede'}</Badge>
          </div>
          <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            Autorización anticipada de visitantes por parte de Gerencias y Responsables para agilizar el ingreso en Recepción.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <Button
            variant="secondary"
            leftIcon={<RefreshCw className="w-4 h-4" />}
            onClick={loadData}
          >
            Actualizar
          </Button>
          <Button
            variant="primary"
            leftIcon={<Plus className="w-4 h-4" />}
            onClick={() => {
              setErrorMsg(null);
              setIsFormModalOpen(true);
            }}
          >
            Nueva Autorización
          </Button>
        </div>
      </div>

      {createdCode && (
        <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <CheckCircle className="w-4 h-4 flex-shrink-0" />
            <span>
              ¡Pre-registro creado exitosamente! Código de visita:{' '}
              <strong className="font-mono text-sm">{createdCode}</strong>
            </span>
          </div>
          <button
            type="button"
            onClick={() => setCreatedCode(null)}
            className="text-emerald-700 hover:underline font-semibold"
          >
            Cerrar
          </button>
        </div>
      )}

      {/* Listado completo de Visitas Pre-Registradas */}
      <Card className="overflow-hidden p-0" style={{ borderColor: 'var(--color-border)' }}>
        <div
          className="p-4 border-b flex flex-col sm:flex-row sm:items-center justify-between gap-3"
          style={{ borderColor: 'var(--color-border)' }}
        >
          <div>
            <h3 className="text-sm font-bold" style={{ color: 'var(--color-text-primary)' }}>
              Citas Pre-Registradas Pendientes ({citas.length})
            </h3>
            <p className="text-xs" style={{ color: 'var(--color-text-tertiary)' }}>
              Autorizaciones vigentes listas para ingreso rápido en Recepción o Garita.
            </p>
          </div>
          <div className="w-full sm:w-80">
            <Input
              placeholder="Buscar por código, visitante, cédula..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              leftIcon={<Search className="w-4 h-4" />}
              uppercase={false}
            />
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm border-collapse">
            <thead
              className="border-b text-xs font-bold uppercase"
              style={{
                backgroundColor: 'var(--color-surface)',
                borderColor: 'var(--color-border)',
                color: 'var(--color-text-tertiary)',
              }}
            >
              <tr>
                <th className="py-3 px-4">Código</th>
                <th className="py-3 px-4">Visitante</th>
                <th className="py-3 px-4">Destino / Anfitrión</th>
                <th className="py-3 px-4">Cita</th>
                <th className="py-3 px-4">Ingreso / Motivo</th>
                <th className="py-3 px-4 text-right">Pase QR</th>
              </tr>
            </thead>
            <tbody className="divide-y" style={{ borderColor: 'var(--color-border)' }}>
              {loading ? (
                <tr>
                  <td colSpan={6} className="py-12 text-center text-xs" style={{ color: 'var(--color-text-tertiary)' }}>
                    Cargando citas...
                  </td>
                </tr>
              ) : (() => {
                const q = searchQuery.trim().toLowerCase();
                const filteredCitas = q
                  ? citas.filter((v) => {
                      const nom = ((v as any).visitante_nombre || v.visitante?.nombre_completo || '').toLowerCase();
                      const dni = ((v as any).visitante_dni || v.visitante?.dni || '').toLowerCase();
                      const cod = (v.codigo_visita || '').toLowerCase();
                      const anf = (v.anfitrion_nombre || '').toLowerCase();
                      return nom.includes(q) || dni.includes(q) || cod.includes(q) || anf.includes(q);
                    })
                  : citas;

                if (filteredCitas.length === 0) {
                  return (
                    <tr>
                      <td colSpan={6} className="py-12 text-center text-xs" style={{ color: 'var(--color-text-tertiary)' }}>
                        {q
                          ? 'No se encontraron citas que coincidan con la búsqueda.'
                          : 'No hay visitas pre-registradas pendientes en esta sede.'}
                      </td>
                    </tr>
                  );
                }

                return filteredCitas.map((v) => (
                  <tr key={v.id} className="hover:bg-slate-50/70 transition-colors">
                    <td className="py-3.5 px-4 font-mono text-xs font-bold whitespace-nowrap" style={{ color: 'var(--color-primary)' }}>
                      {v.codigo_visita}
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="font-semibold text-xs" style={{ color: 'var(--color-text-primary)' }}>
                        {(v as any).visitante_nombre || v.visitante?.nombre_completo || '—'}
                      </div>
                      <div className="text-[11px] font-mono" style={{ color: 'var(--color-text-tertiary)' }}>
                        {(v as any).visitante_dni || v.visitante?.dni || ''}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 text-xs">
                      <div className="font-medium flex items-center gap-1.5 flex-wrap" style={{ color: 'var(--color-text-primary)' }}>
                        <Building2 className="w-3.5 h-3.5 shrink-0" style={{ color: 'var(--color-text-tertiary)' }} />
                        <span>
                          {v.sede_unidad_nombre ||
                            v.departamento_nombre ||
                            (v.departamento && typeof v.departamento === 'object'
                              ? (v.departamento as { nombre?: string }).nombre
                              : '') ||
                            '—'}
                        </span>
                        {v.area_naturaleza && (
                          <Badge variant="info" size="sm">
                            {v.area_naturaleza}
                          </Badge>
                        )}
                      </div>
                      <div className="flex items-center gap-1 mt-0.5" style={{ color: 'var(--color-text-secondary)' }}>
                        <User className="w-3 h-3 shrink-0" /> {v.anfitrion_nombre}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 text-xs font-mono whitespace-nowrap" style={{ color: 'var(--color-text-secondary)' }}>
                      <Clock className="w-3.5 h-3.5 inline mr-1" />
                      {v.fecha_cita} {v.hora_cita_estimada || ''}
                    </td>
                    <td className="py-3.5 px-4">
                      <Badge variant={v.tipo_ingreso === 'VEHICULAR' ? 'warning' : 'info'} size="sm">
                        {v.tipo_ingreso}
                      </Badge>
                      <div className="text-[11px] mt-1" style={{ color: 'var(--color-text-secondary)' }}>
                        {(v as any).motivo_categoria === 'EMPRESA'
                          ? `Empresa: ${(v as any).empresa_procedencia || '—'}`
                          : (v as any).motivo_categoria === 'MEDICA'
                          ? `Médica (Fam: ${(v as any).familiar_de_empleado || '—'})`
                          : (v as any).motivo_categoria === 'EX_TRABAJADOR'
                          ? 'Ex-Trabajador (Talento Humano)'
                          : (v as any).motivo_categoria === 'JUBILADO'
                          ? 'Jubilado / Pensionado'
                          : 'Personal'}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 text-right">
                      <button
                        type="button"
                        onClick={() =>
                          setQrTarget({
                            codigo: v.codigo_visita,
                            nombre: (v as any).visitante_nombre || v.visitante?.nombre_completo || 'Visitante',
                            fecha: `${v.fecha_cita} ${v.hora_cita_estimada || ''}`.trim(),
                            destino: v.sede_unidad_nombre || v.departamento_nombre || v.anfitrion_nombre || '',
                          })
                        }
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold border border-slate-200 hover:bg-slate-100 text-slate-700"
                        title="Ver / Descargar QR para el visitante"
                      >
                        <QrCode className="w-3.5 h-3.5 text-blue-600" /> Pase QR
                      </button>
                    </td>
                  </tr>
                ));
              })()}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Modal: Nueva Autorización de Visita */}
      <Modal
        isOpen={isFormModalOpen}
        onClose={() => setIsFormModalOpen(false)}
        title="Nueva Autorización de Visita"
        size="lg"
      >
        <div className="space-y-4">
          {errorMsg && (
            <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs flex items-start gap-2">
              <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
              <span className="whitespace-pre-line">{errorMsg}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-3">
            <div className="grid grid-cols-3 gap-2">
              <Select
                label="Tipo Doc."
                value={form.tipo_documento}
                onChange={(val) => setForm((f) => ({ ...f, tipo_documento: val }))}
                options={[
                  { value: 'V', label: 'V - Cédula' },
                  { value: 'E', label: 'E - Extranjero' },
                  { value: 'J', label: 'J - Jurídico' },
                  { value: 'G', label: 'G - Gubernamental' },
                  { value: 'P', label: 'P - Pasaporte' },
                ]}
              />
              <div className="col-span-2">
                <Input
                  label="Cédula / DNI"
                  placeholder="Ej. 18452981 o V-18452981"
                  value={form.dni}
                  onChange={(e) => setForm((f) => ({ ...f, dni: e.target.value }))}
                  required
                />
                {cedulaStatus && (
                  <p
                    className={`mt-1 text-xs ${
                      cedulaStatus === 'ok'
                        ? 'text-emerald-600'
                        : cedulaStatus === 'loading'
                        ? 'text-slate-500'
                        : 'text-amber-600'
                    }`}
                  >
                    {CEDULA_STATUS_TEXT[cedulaStatus]}
                  </p>
                )}
              </div>
            </div>

            <Input
              label="Nombre Completo del Visitante"
              placeholder="Ej. María Fernanda Pérez"
              value={form.nombre_completo}
              onChange={(e) => setForm((f) => ({ ...f, nombre_completo: e.target.value }))}
              required
            />

            <Input
              label="Teléfono Móvil (E.164)"
              placeholder="+584121234567"
              value={form.telefono_e164}
              onChange={(e) => setForm((f) => ({ ...f, telefono_e164: e.target.value }))}
              required
            />

            {territorio.length > 0 && (
              <div className="p-3 rounded-xl border space-y-2.5" style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}>
                <span className="text-xs font-semibold block" style={{ color: 'var(--color-text-secondary)' }}>
                  Ubicación Física (Estado → Sede) y Oficina Destino
                </span>
                <div className="grid grid-cols-2 gap-2">
                  <Select
                    label="Estado"
                    value={selectedEstado}
                    onChange={(est) => {
                      setSelectedEstado(est);
                      const estObj = territorio.find((e) => e.estado === est);
                      const firstSede = estObj?.sedes?.[0];
                      if (firstSede) {
                        setSelectedSedeId(firstSede.id);
                        setForm((f) => ({
                          ...f,
                          sede_unidad: firstSede.unidades?.[0]?.id || '',
                        }));
                      }
                    }}
                    options={territorio.map((e) => ({ value: e.estado, label: e.estado }))}
                  />
                  <Select
                    label="Sede Física (Garita)"
                    value={targetSedeId}
                    onChange={(sid) => {
                      setSelectedSedeId(sid);
                      const sObj = sedesDelEstado.find((s) => s.id === sid);
                      setForm((f) => ({
                        ...f,
                        sede_unidad: sObj?.unidades?.[0]?.id || '',
                      }));
                    }}
                    options={
                      sedesDelEstado.length > 0
                        ? sedesDelEstado.map((s) => ({ value: s.id, label: `${s.codigo} - ${s.nombre}` }))
                        : [{ value: '', label: 'Sin sedes' }]
                    }
                  />
                </div>

                {unidadesDestino.length > 0 ? (
                  <Select
                    label="Oficina / Unidad Funcional (SedeUnidad)"
                    value={form.sede_unidad}
                    onChange={(val) => setForm((f) => ({ ...f, sede_unidad: val }))}
                    options={unidadesDestino.map((u) => ({
                      value: u.id,
                      label: `${u.nombre_local} [${u.area_naturaleza}]`,
                    }))}
                    required
                  />
                ) : (
                  <div>
                    <Select
                      label="Gerencia / Departamento Destino"
                      value={userDeptoId || form.departamento}
                      onChange={(val) => {
                        if (!userDeptoId) setForm((f) => ({ ...f, departamento: val }));
                      }}
                      disabled={!!userDeptoId}
                      options={
                        departamentos.length > 0
                          ? (userDeptoId
                              ? departamentos.filter((d) => d.id === userDeptoId)
                              : departamentos
                            ).map((d) => ({ value: d.id, label: `${d.codigo} - ${d.nombre}` }))
                          : [{ value: '', label: 'Sin departamentos activos' }]
                      }
                      required
                    />
                  </div>
                )}
              </div>
            )}

            {territorio.length === 0 && (
              <div>
                <Select
                  label="Gerencia / Departamento Destino"
                  value={userDeptoId || form.departamento}
                  onChange={(val) => {
                    if (!userDeptoId) setForm((f) => ({ ...f, departamento: val }));
                  }}
                  disabled={!!userDeptoId}
                  options={
                    departamentos.length > 0
                      ? (userDeptoId
                          ? departamentos.filter((d) => d.id === userDeptoId)
                          : departamentos
                        ).map((d) => ({ value: d.id, label: `${d.codigo} - ${d.nombre}` }))
                      : [{ value: '', label: 'Sin departamentos activos' }]
                  }
                  required
                />
                {userDeptoId && (
                  <p className="mt-1 text-[11px] text-blue-700 font-medium">
                    Restringido por su perfil de usuario ({user?.departamento_codigo || 'Depto. asignado'}).
                  </p>
                )}
              </div>
            )}

            <Input
              label="Responsable / Anfitrión"
              value={form.anfitrion_nombre}
              onChange={(e) => setForm((f) => ({ ...f, anfitrion_nombre: e.target.value }))}
              required
            />

            <Select
              label="Motivo / Tipo de Visita"
              value={form.motivo_categoria}
              onChange={(val) => setForm((f) => ({ ...f, motivo_categoria: val as any }))}
              options={[
                { value: 'EMPRESA', label: 'Representando a una Empresa' },
                { value: 'PERSONAL', label: 'Motivos Personales' },
                { value: 'MEDICA', label: 'Visita Médica (Familiar de Empleado)' },
                { value: 'EX_TRABAJADOR', label: 'Ex-Trabajador (Talento Humano)' },
                { value: 'JUBILADO', label: 'Jubilado / Pensionado' },
              ]}
            />

            {form.motivo_categoria === 'EMPRESA' && (
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-700">Empresa que Representa *</span>
                  <button
                    type="button"
                    onClick={() => setShowNewEmpresa((s) => !s)}
                    className="text-[11px] font-semibold text-blue-600 hover:underline flex items-center gap-1"
                  >
                    <Plus className="w-3 h-3" /> {showNewEmpresa ? 'Cancelar' : 'Registrar nueva empresa'}
                  </button>
                </div>

                {!showNewEmpresa ? (
                  <>
                    <Input
                      placeholder="Filtrar empresas registradas (nombre o RIF)..."
                      value={empresaSearch}
                      onChange={async (e) => {
                        const q = e.target.value;
                        setEmpresaSearch(q);
                        if (sedeId) {
                          const list = await listEmpresas(sedeId, q);
                          setEmpresas(list);
                        }
                      }}
                    />
                    <Select
                      label="Seleccionar Empresa"
                      value={form.empresa}
                      onChange={(val) => {
                        const emp = empresas.find((x) => x.id === val);
                        setForm((f) => ({
                          ...f,
                          empresa: val,
                          empresa_procedencia: emp ? emp.nombre : '',
                        }));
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
                          : [{ value: '', label: 'No hay empresas coincidentes — registre una nueva' }]
                      }
                    />
                  </>
                ) : (
                  <div className="space-y-2 bg-white p-2.5 rounded-lg border border-slate-200">
                    <Input
                      label="Razón Social / Nombre"
                      placeholder="Ej. Corporación Hidrológica C.A."
                      value={newEmpresaForm.nombre}
                      onChange={(e) => setNewEmpresaForm((n) => ({ ...n, nombre: e.target.value }))}
                    />
                    <Input
                      label="RIF / NIT (Opcional, para diferenciar)"
                      placeholder="Ej. J-12345678-9"
                      value={newEmpresaForm.rif}
                      onChange={(e) => setNewEmpresaForm((n) => ({ ...n, rif: e.target.value.toUpperCase() }))}
                    />
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      className="w-full"
                      onClick={async () => {
                        if (!sedeId || !newEmpresaForm.nombre.trim()) return;
                        setErrorMsg(null);
                        try {
                          const created = await createEmpresa(sedeId, newEmpresaForm);
                          setEmpresas((prev) => [created, ...prev]);
                          setForm((f) => ({ ...f, empresa: created.id, empresa_procedencia: created.nombre }));
                          setNewEmpresaForm({ nombre: '', rif: '' });
                          setShowNewEmpresa(false);
                        } catch (err: any) {
                          const dup = err?.response?.data?.data;
                          if (err?.response?.status === 409 && dup) {
                            setForm((f) => ({ ...f, empresa: dup.id, empresa_procedencia: dup.nombre }));
                            setShowNewEmpresa(false);
                            setErrorMsg(err?.response?.data?.error?.message || 'Empresa ya registrada; seleccionada automáticamente.');
                          } else {
                            setErrorMsg(err?.response?.data?.error?.message || 'Error registrando la empresa.');
                          }
                        }
                      }}
                    >
                      Guardar y Seleccionar Empresa
                    </Button>
                  </div>
                )}
              </div>
            )}

            {form.motivo_categoria === 'MEDICA' && (
              <div className="grid grid-cols-2 gap-2">
                <Input
                  label="Familiar del Empleado"
                  placeholder="Nombre del trabajador"
                  value={form.familiar_de_empleado}
                  onChange={(e) => setForm((f) => ({ ...f, familiar_de_empleado: e.target.value }))}
                  required
                />
                <Input
                  label="Parentesco"
                  placeholder="Ej. Cónyuge, Hijo/a"
                  value={form.parentesco}
                  onChange={(e) => setForm((f) => ({ ...f, parentesco: e.target.value }))}
                />
              </div>
            )}

            <div className="grid grid-cols-2 gap-2">
              <Input
                label="Fecha de Cita"
                type="date"
                value={form.fecha_cita}
                onChange={(e) => setForm((f) => ({ ...f, fecha_cita: e.target.value }))}
                required
              />
              <Input
                label="Hora Estimada"
                type="time"
                value={form.hora_cita_estimada}
                onChange={(e) => setForm((f) => ({ ...f, hora_cita_estimada: e.target.value }))}
              />
            </div>

            <Select
              label="Tipo de Ingreso (Titular)"
              value={form.tipo_ingreso}
              onChange={(val) => setForm((f) => ({ ...f, tipo_ingreso: val as any }))}
              options={[
                { value: 'PEATONAL', label: 'Peatonal' },
                { value: 'VEHICULAR', label: 'Vehicular' },
                { value: 'ACOMPAÑADO', label: 'Acompañado' },
              ]}
            />

            {/* Lista de acompañantes: registro individual, misma empresa/destino, sin compartir vehículo */}
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-2.5">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <span className="text-xs font-semibold text-slate-700 block">
                    Acompañantes ({acompanantes.length})
                  </span>
                  <span className="text-[11px] text-slate-500">
                    Registro individual en una sola lista (misma empresa/destino, carnet individual, sin compartir vehículo).
                  </span>
                </div>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  leftIcon={<Plus className="w-3.5 h-3.5" />}
                  onClick={() =>
                    setAcompanantes((prev) => [
                      ...prev,
                      { tipo_documento: 'V', dni: '', nombre_completo: '', telefono_e164: '+58' },
                    ])
                  }
                >
                  Agregar
                </Button>
              </div>

              {acompanantes.map((ac, idx) => (
                <div key={idx} className="p-2.5 bg-white rounded-lg border border-slate-200 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-bold text-slate-600">
                      Acompañante #{idx + 1} (Peatonal · Carnet individual)
                    </span>
                    <button
                      type="button"
                      onClick={() => setAcompanantes((prev) => prev.filter((_, i) => i !== idx))}
                      className="text-red-500 hover:text-red-700 p-1"
                      title="Quitar acompañante"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                  <div className="grid grid-cols-3 gap-2">
                    <Select
                      label="Tipo"
                      value={ac.tipo_documento}
                      onChange={(val) =>
                        setAcompanantes((prev) =>
                          prev.map((item, i) => (i === idx ? { ...item, tipo_documento: val as any } : item))
                        )
                      }
                      options={[
                        { value: 'V', label: 'V' },
                        { value: 'E', label: 'E' },
                        { value: 'P', label: 'P' },
                      ]}
                    />
                    <div className="col-span-2">
                      <Input
                        label="Cédula"
                        placeholder="Ej. 20111222"
                        value={ac.dni}
                        onChange={(e) =>
                          setAcompanantes((prev) =>
                            prev.map((item, i) => (i === idx ? { ...item, dni: e.target.value } : item))
                          )
                        }
                        onBlur={async () => {
                          if (ac.nombre_completo.trim() || !sedeId || !isCedulaConsultable(ac.tipo_documento, ac.dni)) return;
                          const res = await lookupCedulaNombre(sedeId, ac.tipo_documento, ac.dni);
                          if (res.status === 'ok' && res.nombre) {
                            setAcompanantes((prev) =>
                              prev.map((item, i) =>
                                i === idx && !item.nombre_completo.trim()
                                  ? { ...item, nombre_completo: res.nombre! }
                                  : item
                              )
                            );
                          }
                        }}
                        required
                      />
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <Input
                      label="Nombre Completo"
                      placeholder="Nombre y Apellido"
                      value={ac.nombre_completo}
                      onChange={(e) =>
                        setAcompanantes((prev) =>
                          prev.map((item, i) => (i === idx ? { ...item, nombre_completo: e.target.value } : item))
                        )
                      }
                      required
                    />
                    <Input
                      label="Teléfono"
                      placeholder="+584121234567"
                      value={ac.telefono_e164}
                      onChange={(e) =>
                        setAcompanantes((prev) =>
                          prev.map((item, i) => (i === idx ? { ...item, telefono_e164: e.target.value } : item))
                        )
                      }
                    />
                  </div>
                </div>
              ))}
            </div>

            <Input
              label="Motivo / Observaciones"
              placeholder="Ej. Reunión de coordinación técnica"
              value={form.observaciones_recepcion}
              onChange={(e) => setForm((f) => ({ ...f, observaciones_recepcion: e.target.value }))}
            />

            <label className="flex items-center gap-2 text-xs text-slate-600 cursor-pointer pt-1">
              <input
                type="checkbox"
                checked={form.consentimiento_datos}
                onChange={(e) => setForm((f) => ({ ...f, consentimiento_datos: e.target.checked }))}
                required
              />
              <span>Confirmo autorización de tratamiento de datos (CRBV Art. 60)</span>
            </label>

            <div className="flex justify-end gap-2 pt-2 border-t" style={{ borderColor: 'var(--color-border)' }}>
              <Button type="button" variant="secondary" onClick={() => setIsFormModalOpen(false)}>
                Cancelar
              </Button>
              <Button type="submit" variant="primary" isLoading={submitting}>
                Autorizar y Pre-Registrar Visita
              </Button>
            </div>
          </form>
        </div>
      </Modal>

      {/* Modal: Pase QR de Cita Pre-Registrada */}
      <Modal
        isOpen={Boolean(qrTarget)}
        onClose={() => setQrTarget(null)}
        title="Pase QR de Autorización"
        size="sm"
      >
        {qrTarget && (
          <div className="flex flex-col items-center gap-3 text-center py-2">
            <p className="text-xs text-slate-600">
              Comparta este código QR con el visitante para agilizar su entrada en Recepción o Garita.
            </p>
            <QrCodeBox
              value={qrTarget.codigo}
              title={qrTarget.nombre}
              subtitle={`${qrTarget.fecha}${qrTarget.destino ? ` · ${qrTarget.destino}` : ''}`}
              size={200}
            />
            <Button type="button" variant="secondary" className="w-full" onClick={() => setQrTarget(null)}>
              Cerrar
            </Button>
          </div>
        )}
      </Modal>
    </div>
  );
};

export default PreRegistroPortalPage;
