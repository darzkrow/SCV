import React, { useState, useEffect, useCallback } from 'react';
import { useAuthStore } from '../../stores/authStore';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Badge } from '../../components/ui/Badge';
import { Modal } from '../../components/ui/Modal';
import {
  Users,
  Search,
  Calendar,
  Phone,
  CheckCircle,
  FileText,
  Clock,
  ChevronLeft,
  ChevronRight,
  MapPin,
  Building2,
  UserCheck,
  CreditCard,
} from 'lucide-react';
import { buscarVisitantes, getHistorialVisitante, buscarVisitas } from '../../api/visitors';
import { VisitanteFotoAvatar } from '../../components/visitors/VisitanteFotoAvatar';
import type { Visitante, Visita } from '../../types';

interface VisitanteItem extends Visitante {
  visitas_totales?: number;
  ultima_visita?: string | null;
  consentimiento: boolean;
  bloqueado: boolean;
}

/**
 * Parsea fechas en formato ISO (YYYY-MM-DD / ISO-8601) o DRF venezolano (DD/MM/YYYY [hh:mm AM/PM])
 * sin invertir día/mes ni lanzar RangeError.
 */
function parseFechaSegura(raw?: string | null): Date | null {
  if (!raw || typeof raw !== 'string') return null;
  const trimmed = raw.trim();
  if (!trimmed || trimmed === '—') return null;

  // Formato DD/MM/YYYY [HH:MM [AM/PM]]
  const veMatch = trimmed.match(
    /^(\d{2})\/(\d{2})\/(\d{4})(?:\s+(\d{1,2}):(\d{2})(?:\s*(AM|PM))?)?$/i
  );
  if (veMatch) {
    const [, ddStr, mmStr, yyyyStr, hhStr, minStr, ampm] = veMatch;
    const day = parseInt(ddStr, 10);
    const month = parseInt(mmStr, 10) - 1;
    const year = parseInt(yyyyStr, 10);
    let hours = hhStr ? parseInt(hhStr, 10) : 0;
    const mins = minStr ? parseInt(minStr, 10) : 0;
    if (ampm) {
      const upper = ampm.toUpperCase();
      if (upper === 'PM' && hours < 12) hours += 12;
      if (upper === 'AM' && hours === 12) hours = 0;
    }
    const parsed = new Date(year, month, day, hours, mins);
    return Number.isNaN(parsed.getTime()) ? null : parsed;
  }

  // Formato YYYY-MM-DD (sin hora) -> construir en hora local para evitar desfase UTC
  const isoDateOnly = trimmed.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (isoDateOnly) {
    const [, y, m, d] = isoDateOnly;
    const parsed = new Date(parseInt(y, 10), parseInt(m, 10) - 1, parseInt(d, 10));
    return Number.isNaN(parsed.getTime()) ? null : parsed;
  }

  const d = new Date(trimmed);
  return Number.isNaN(d.getTime()) ? null : d;
}

function formatFechaSegura(raw?: string | null, withTime = false): string {
  if (!raw) return '—';
  const parsed = parseFechaSegura(raw);
  if (!parsed) return raw;
  return new Intl.DateTimeFormat('es-VE', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    ...(withTime ? { hour: 'numeric', minute: '2-digit', hour12: true } : {}),
  }).format(parsed);
}

function formatHoraSegura(raw?: string | null): string {
  if (!raw) return '—';
  const trimmed = raw.trim();
  if (/^\d{1,2}:\d{2}(\s*[AP]M)?$/i.test(trimmed)) return trimmed;
  const veTime = trimmed.match(/\d{2}\/\d{2}\/\d{4}\s+(\d{1,2}:\d{2}\s*(?:AM|PM)?)/i);
  if (veTime) return veTime[1].trim();
  const parsed = parseFechaSegura(trimmed);
  if (!parsed) return trimmed;
  return new Intl.DateTimeFormat('es-VE', {
    hour: 'numeric',
    minute: '2-digit',
    hour12: true,
  }).format(parsed);
}

export const VisitorsPage: React.FC = () => {
  const { sedeActiva } = useAuthStore();
  const sedeId = sedeActiva?.id || '';
  const [searchTerm, setSearchTerm] = useState('');
  const [serverSearchTerm, setServerSearchTerm] = useState('');
  const [visitantes, setVisitantes] = useState<VisitanteItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [pagination, setPagination] = useState({ page: 1, page_size: 20, total: 0, total_pages: 1 });
  const [selectedVisitante, setSelectedVisitante] = useState<VisitanteItem | null>(null);
  const [historialVisitas, setHistorialVisitas] = useState<Visita[]>([]);
  const [historialLoading, setHistorialLoading] = useState(false);
  const [historialPagination, setHistorialPagination] = useState({ page: 1, page_size: 10, total: 0, total_pages: 1 });
  const [activeTab, setActiveTab] = useState<'directorio' | 'visitas'>('directorio');
  const [visitaQuery, setVisitaQuery] = useState('');
  const [visitaEstado, setVisitaEstado] = useState('');
  const [visitaFecha, setVisitaFecha] = useState('');
  const [visitasResults, setVisitasResults] = useState<any[]>([]);
  const [visitasLoading, setVisitasLoading] = useState(false);

  const [showHistorialModal, setShowHistorialModal] = useState(false);

  const fetchVisitantes = useCallback(async (page = 1) => {
    if (!sedeId) return;
    setLoading(true);
    try {
      const resp = await buscarVisitantes(sedeId, {
        q: serverSearchTerm || undefined,
        page,
        page_size: pagination.page_size,
      });
      const enriched: VisitanteItem[] = (resp.data || []).map((v: any) => ({
        ...v,
        visitas_totales: v.visitas_totales ?? 0,
        ultima_visita: v.ultima_visita ?? null,
        consentimiento: Boolean(v.consentimiento ?? v.consentimiento_datos),
        consentimiento_datos: Boolean(v.consentimiento_datos ?? v.consentimiento),
        bloqueado: Boolean(v.bloqueado),
      }));
      setVisitantes(enriched);
      setPagination(prev => ({
        ...prev,
        page: resp.pagination?.page || page,
        total: resp.pagination?.total || enriched.length,
        total_pages: resp.pagination?.total_pages || 1,
      }));
    } catch (err) {
      console.error('Error cargando visitantes:', err);
    } finally {
      setLoading(false);
    }
  }, [sedeId, serverSearchTerm, pagination.page_size]);

  const fetchHistorial = useCallback(async (page = 1) => {
    if (!selectedVisitante || !sedeId) return;
    setHistorialLoading(true);
    try {
      const resp = await getHistorialVisitante(sedeId, selectedVisitante.id, {
        page,
        page_size: historialPagination.page_size,
      });
      setHistorialVisitas(resp.data || []);
      setHistorialPagination(prev => ({
        ...prev,
        page: resp.pagination?.page || page,
        total: resp.pagination?.total || (resp.data || []).length,
        total_pages: resp.pagination?.total_pages || 1,
      }));
    } catch (err) {
      console.error('Error cargando historial:', err);
    } finally {
      setHistorialLoading(false);
    }
  }, [selectedVisitante, sedeId, historialPagination.page_size]);

  const handleSearch = (e: React.ChangeEvent<HTMLInputElement>) => {
    const value = e.target.value;
    setSearchTerm(value);
    if (value.length >= 2 || value === '') {
      setServerSearchTerm(value);
    }
  };

  const handleOpenHistorial = (visitante: VisitanteItem) => {
    setHistorialVisitas([]);
    setSelectedVisitante(visitante);
    setShowHistorialModal(true);
  };

  useEffect(() => {
    fetchVisitantes(1);
  }, [fetchVisitantes]);

  useEffect(() => {
    if (showHistorialModal && selectedVisitante) {
      fetchHistorial(1);
    }
  }, [showHistorialModal, selectedVisitante, fetchHistorial]);

  const fetchBuscarVisitas = useCallback(async () => {
    if (!sedeId) return;
    setVisitasLoading(true);
    try {
      const resp: any = await buscarVisitas(sedeId, {
        q: visitaQuery.trim() || undefined,
        estado: visitaEstado || undefined,
        fecha: visitaFecha || undefined,
      });
      const list = Array.isArray(resp) ? resp : resp?.data || resp?.results || [];
      setVisitasResults(list);
    } catch (err) {
      console.error('Error buscando visitas:', err);
    } finally {
      setVisitasLoading(false);
    }
  }, [sedeId, visitaQuery, visitaEstado, visitaFecha]);

  useEffect(() => {
    if (activeTab === 'visitas') {
      fetchBuscarVisitas();
    }
  }, [activeTab, fetchBuscarVisitas]);

  const getEstadoBadge = (estado?: string | null) => {
    switch (estado) {
      case 'EN_INSTALACIONES': return { variant: 'warning' as const, label: 'En instalaciones' };
      case 'FINALIZADA': return { variant: 'success' as const, label: 'Finalizada' };
      case 'PRE_REGISTRADO': return { variant: 'info' as const, label: 'Pre-registrada' };
      case 'CANCELADA': return { variant: 'neutral' as const, label: 'Cancelada' };
      case 'EXPIRADA': return { variant: 'danger' as const, label: 'Expirada' };
      default: return { variant: 'neutral' as const, label: estado || '—' };
    }
  };

  const getSedeLabel = (visita?: Partial<Visita> | null, fallbackVisitante?: VisitanteItem | null) => {
    if (visita?.sede_codigo || visita?.sede_nombre) {
      return [visita.sede_codigo, visita.sede_nombre].filter(Boolean).join(' — ');
    }
    if (fallbackVisitante?.ultima_sede_codigo || fallbackVisitante?.ultima_sede_nombre) {
      return [fallbackVisitante.ultima_sede_codigo, fallbackVisitante.ultima_sede_nombre].filter(Boolean).join(' — ');
    }
    if (sedeActiva) {
      return `${sedeActiva.codigo} — ${sedeActiva.nombre}`;
    }
    return '—';
  };

  const getDepartamentoLabel = (visita?: Partial<Visita> | null, fallbackVisitante?: VisitanteItem | null) => {
    if (visita?.departamento_nombre) return visita.departamento_nombre;
    if (visita?.departamento && typeof visita.departamento === 'object') {
      return visita.departamento.nombre || '—';
    }
    if (fallbackVisitante?.ultimo_departamento_nombre) return fallbackVisitante.ultimo_departamento_nombre;
    return '—';
  };

  const visitaRecienteModal = historialVisitas[0] || null;
  const destinoActualSede = getSedeLabel(visitaRecienteModal, selectedVisitante);
  const destinoActualDepto = getDepartamentoLabel(visitaRecienteModal, selectedVisitante);
  const destinoActualAnfitrion = visitaRecienteModal?.anfitrion_nombre || selectedVisitante?.ultimo_anfitrion || '—';
  const destinoActualEstado = visitaRecienteModal?.estado || selectedVisitante?.ultimo_estado || null;
  const destinoActualCarnet = visitaRecienteModal?.carnet_numero || selectedVisitante?.ultimo_carnet || null;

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
              <Users className="w-6 h-6" style={{ color: 'var(--color-primary)' }} /> Directorio Global de Visitantes
            </h2>
            <Badge variant="info">Ficha Única</Badge>
            {sedeActiva && (
              <Badge variant="neutral">{sedeActiva.codigo} - {sedeActiva.nombre}</Badge>
            )}
          </div>
          <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            Padrón unificado a nivel de Organización con trazabilidad de sede y departamento destino.
          </p>
        </div>

        {activeTab === 'directorio' && (
          <div className="w-full sm:w-80">
            <Input
              placeholder="Buscar por cédula, nombre... (Enter para buscar)"
              value={searchTerm}
              onChange={handleSearch}
              onKeyDown={(e) => e.key === 'Enter' && setServerSearchTerm(e.currentTarget.value)}
              leftIcon={<Search className="w-4 h-4" style={{ color: 'var(--color-text-tertiary)' }} />}
            />
          </div>
        )}
      </div>

      {/* Tabs: Directorio vs Búsqueda de Visitas */}
      <div className="flex gap-2">
        <Button
          variant={activeTab === 'directorio' ? 'primary' : 'outline'}
          size="sm"
          onClick={() => setActiveTab('directorio')}
        >
          Directorio de Visitantes
        </Button>
        <Button
          variant={activeTab === 'visitas' ? 'primary' : 'outline'}
          size="sm"
          onClick={() => setActiveTab('visitas')}
        >
          Búsqueda de Visitas
        </Button>
      </div>

      {activeTab === 'visitas' ? (
        <Card className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
            <Input
              label="Buscar (Nombre, DNI, Código)"
              placeholder="Ej. VIS- o cédula..."
              value={visitaQuery}
              onChange={(e) => setVisitaQuery(e.target.value)}
            />
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Estado</label>
              <select
                value={visitaEstado}
                onChange={(e) => setVisitaEstado(e.target.value)}
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
              >
                <option value="">Todos los estados</option>
                <option value="PRE_REGISTRADO">Pre-registrado</option>
                <option value="EN_INSTALACIONES">En Instalaciones</option>
                <option value="FINALIZADA">Finalizada</option>
                <option value="CANCELADA">Cancelada</option>
              </select>
            </div>
            <Input
              label="Fecha de Cita"
              type="date"
              value={visitaFecha}
              onChange={(e) => setVisitaFecha(e.target.value)}
            />
            <Button variant="primary" onClick={fetchBuscarVisitas} isLoading={visitasLoading}>
              Buscar Visitas
            </Button>
          </div>

          {visitasLoading ? (
            <div className="py-8 text-center text-sm text-slate-400">Buscando visitas...</div>
          ) : visitasResults.length === 0 ? (
            <div className="py-8 text-center text-sm text-slate-400">No se encontraron visitas con esos filtros.</div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
                  <tr>
                    <th className="px-3 py-2">Código</th>
                    <th className="px-3 py-2">Visitante</th>
                    <th className="px-3 py-2">Departamento / Anfitrión</th>
                    <th className="px-3 py-2">Ingreso</th>
                    <th className="px-3 py-2">Carnet</th>
                    <th className="px-3 py-2">Estado</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {visitasResults.map((v: any) => {
                    const badge = getEstadoBadge(v.estado);
                    return (
                      <tr key={v.id} className="hover:bg-slate-50">
                        <td className="px-3 py-2 font-mono font-bold text-blue-700">{v.codigo_visita}</td>
                        <td className="px-3 py-2">
                          <div className="font-semibold text-slate-900">{v.visitante_nombre}</div>
                          <div className="font-mono text-slate-500">{v.visitante_dni}</div>
                        </td>
                        <td className="px-3 py-2">
                          <div>{v.departamento_nombre || '—'}</div>
                          <div className="text-slate-400">{v.anfitrion_nombre || '—'}</div>
                        </td>
                        <td className="px-3 py-2">{v.tipo_ingreso || '—'}</td>
                        <td className="px-3 py-2 font-mono">{v.carnet_numero || '—'}</td>
                        <td className="px-3 py-2">
                          <Badge variant={badge.variant} size="sm">{badge.label}</Badge>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      ) : (
        <>

      {/* Grid de Fichas de Visitantes */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {loading ? (
          Array.from({ length: 6 }).map((_, i) => (
            <Card key={i} className="space-y-4 animate-pulse">
              <div className="flex items-start justify-between gap-3 border-b pb-3" style={{ borderColor: 'var(--color-border)' }}>
                <div>
                  <div className="h-4 w-24 bg-slate-200 rounded" style={{ backgroundColor: 'var(--color-surface)' }} />
                  <div className="h-5 w-48 bg-slate-200 rounded mt-1" style={{ backgroundColor: 'var(--color-surface)' }} />
                </div>
                <div className="h-5 w-20 bg-slate-200 rounded" style={{ backgroundColor: 'var(--color-surface)' }} />
              </div>
              <div className="space-y-1.5">
                <div className="h-3 w-32 bg-slate-200 rounded" style={{ backgroundColor: 'var(--color-surface)' }} />
                <div className="h-3 w-40 bg-slate-200 rounded" style={{ backgroundColor: 'var(--color-surface)' }} />
                <div className="h-3 w-48 bg-slate-200 rounded" style={{ backgroundColor: 'var(--color-surface)' }} />
              </div>
              <div className="pt-2 border-t flex items-center justify-between" style={{ borderColor: 'var(--color-border)' }}>
                <div className="h-3 w-32 bg-slate-200 rounded" style={{ backgroundColor: 'var(--color-surface)' }} />
                <div className="h-3 w-24 bg-slate-200 rounded" style={{ backgroundColor: 'var(--color-surface)' }} />
              </div>
            </Card>
          ))
        ) : visitantes.length === 0 ? (
          <div className="col-span-full text-center py-12" style={{ color: 'var(--color-text-tertiary)' }}>
            <Users className="w-12 h-12 mx-auto mb-4" style={{ opacity: 0.5 }} />
            <p>No se encontraron visitantes</p>
          </div>
        ) : (
          visitantes.map((v) => {
            const activoBadge =
              v.ultimo_estado === 'EN_INSTALACIONES' || v.ultimo_estado === 'PRE_REGISTRADO'
                ? getEstadoBadge(v.ultimo_estado)
                : null;
            const sedeCardLabel = getSedeLabel(null, v);
            const deptoCardLabel = getDepartamentoLabel(null, v);

            return (
              <Card key={v.id} className="space-y-3 hover:shadow-md transition-shadow" style={{ borderColor: 'var(--color-border)' }}>
                <div className="flex items-start justify-between gap-3 border-b pb-3" style={{ borderColor: 'var(--color-border)' }}>
                  <div>
                    <span
                      className="text-xs font-mono font-bold px-2 py-0.5 rounded"
                      style={{ backgroundColor: 'var(--color-primary)', color: 'var(--color-text-on-primary)' }}
                    >
                      {v.tipo_documento}-{v.dni}
                    </span>
                    <h3 className="font-bold text-sm mt-1" style={{ color: 'var(--color-text-primary)' }}>
                      {v.nombre_completo}
                    </h3>
                  </div>
                  <div className="flex flex-col items-end gap-1">
                    <Badge variant={v.bloqueado ? 'danger' : 'success'} size="sm">
                      {v.bloqueado ? 'Observado' : 'Habilitado'}
                    </Badge>
                    {activoBadge && (
                      <Badge variant={activoBadge.variant} size="sm">
                        {activoBadge.label}
                      </Badge>
                    )}
                  </div>
                </div>

                {/* Ubicación / Destino actual o más reciente */}
                <div
                  className="p-2.5 rounded-lg border text-xs space-y-1"
                  style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}
                >
                  <div className="flex items-center gap-1.5" style={{ color: 'var(--color-text-primary)' }}>
                    <MapPin className="w-3.5 h-3.5 flex-shrink-0" style={{ color: 'var(--color-primary)' }} />
                    <span className="truncate">
                      Sede: <strong>{sedeCardLabel}</strong>
                    </span>
                  </div>
                  <div className="flex items-center gap-1.5" style={{ color: 'var(--color-text-primary)' }}>
                    <Building2 className="w-3.5 h-3.5 flex-shrink-0" style={{ color: 'var(--color-primary)' }} />
                    <span className="truncate">
                      Departamento: <strong>{deptoCardLabel}</strong>
                    </span>
                  </div>
                  {v.ultimo_anfitrion && (
                    <div className="flex items-center gap-1.5" style={{ color: 'var(--color-text-secondary)' }}>
                      <UserCheck className="w-3.5 h-3.5 flex-shrink-0" />
                      <span className="truncate">Anfitrión: {v.ultimo_anfitrion}</span>
                    </div>
                  )}
                </div>

                <div className="space-y-1.5 text-xs" style={{ color: 'var(--color-text-secondary)' }}>
                  <div className="flex items-center gap-2">
                    <Phone className="w-3.5 h-3.5" style={{ color: 'var(--color-text-tertiary)' }} />
                    <span>{v.telefono_e164}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Calendar className="w-3.5 h-3.5" style={{ color: 'var(--color-text-tertiary)' }} />
                    <span>Último acceso: <strong>{formatFechaSegura(v.ultima_visita, true)}</strong></span>
                  </div>
                  <div className="flex items-center gap-2">
                    <FileText className="w-3.5 h-3.5" style={{ color: 'var(--color-text-tertiary)' }} />
                    <span>Visitas acumuladas: <strong>{v.visitas_totales ?? 0}</strong></span>
                  </div>
                </div>

                <div className="pt-2 border-t flex items-center justify-between text-[11px]" style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-tertiary)' }}>
                  <span className="flex items-center gap-1 text-emerald-600">
                    <CheckCircle className="w-3 h-3" /> {v.consentimiento ? 'Consentimiento CRBV 60' : 'Sin consentimiento'}
                  </span>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => handleOpenHistorial(v)}
                  >
                    <Clock className="w-3.5 h-3.5 mr-1" />
                    Ver Detalle / Historial
                  </Button>
                </div>
              </Card>
            );
          })
        )}
      </div>

      {pagination.total_pages > 1 && (
        <div className="flex items-center justify-center gap-2">
          <Button
            variant="outline"
            size="sm"
            leftIcon={<ChevronLeft className="w-4 h-4" />}
            onClick={() => fetchVisitantes(pagination.page - 1)}
            disabled={pagination.page <= 1}
          >
            Anterior
          </Button>
          <span className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
            Página {pagination.page} de {pagination.total_pages} ({pagination.total} visitantes)
          </span>
          <Button
            variant="outline"
            size="sm"
            rightIcon={<ChevronRight className="w-4 h-4" />}
            onClick={() => fetchVisitantes(pagination.page + 1)}
            disabled={pagination.page >= pagination.total_pages}
          >
            Siguiente
          </Button>
        </div>
      )}
        </>
      )}

      {/* Modal Detalle e Historial de Visitante */}
      <Modal
        isOpen={showHistorialModal}
        onClose={() => { setShowHistorialModal(false); setSelectedVisitante(null); }}
        title={`Detalle e Historial — ${selectedVisitante?.nombre_completo || ''}`}
        maxWidth="xl"
      >
        <div className="space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center gap-4">
            <VisitanteFotoAvatar
              sedeId={sedeId}
              visitanteId={selectedVisitante?.id}
              nombre={selectedVisitante?.nombre_completo}
              size="lg"
            />
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs flex-1">
              <div>
                <div className="text-slate-400">Documento</div>
                <div className="font-mono font-bold">{selectedVisitante?.tipo_documento}-{selectedVisitante?.dni}</div>
              </div>
              <div>
                <div className="text-slate-400">Teléfono</div>
                <div className="font-mono">{selectedVisitante?.telefono_e164}</div>
              </div>
              <div>
                <div className="text-slate-400">Visitas totales</div>
                <div className="font-bold">{selectedVisitante?.visitas_totales ?? 0}</div>
              </div>
            </div>
          </div>

          {/* Ubicación / Destino Actual */}
          <div
            className="p-3.5 rounded-xl border grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs"
            style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}
          >
            <div>
              <div className="text-[11px] uppercase font-semibold tracking-wider text-slate-400 flex items-center gap-1">
                <MapPin className="w-3 h-3" /> Sede Destino
              </div>
              <div className="font-bold mt-0.5" style={{ color: 'var(--color-text-primary)' }}>
                {destinoActualSede}
              </div>
            </div>
            <div>
              <div className="text-[11px] uppercase font-semibold tracking-wider text-slate-400 flex items-center gap-1">
                <Building2 className="w-3 h-3" /> Departamento
              </div>
              <div className="font-bold mt-0.5" style={{ color: 'var(--color-text-primary)' }}>
                {destinoActualDepto}
              </div>
            </div>
            <div>
              <div className="text-[11px] uppercase font-semibold tracking-wider text-slate-400 flex items-center gap-1">
                <UserCheck className="w-3 h-3" /> Anfitrión
              </div>
              <div className="font-semibold mt-0.5" style={{ color: 'var(--color-text-primary)' }}>
                {destinoActualAnfitrion}
              </div>
            </div>
            <div>
              <div className="text-[11px] uppercase font-semibold tracking-wider text-slate-400 flex items-center gap-1">
                <CreditCard className="w-3 h-3" /> Estado / Carnet
              </div>
              <div className="mt-0.5 flex items-center gap-1.5 flex-wrap">
                {destinoActualEstado ? (
                  <Badge variant={getEstadoBadge(destinoActualEstado).variant} size="sm">
                    {getEstadoBadge(destinoActualEstado).label}
                  </Badge>
                ) : (
                  <span>—</span>
                )}
                {destinoActualCarnet && (
                  <span className="font-mono font-bold px-1.5 py-0.5 rounded bg-slate-200 text-slate-800 text-[11px]">
                    {destinoActualCarnet}
                  </span>
                )}
              </div>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-sm border-collapse">
              <thead style={{ backgroundColor: 'var(--color-surface)', borderBottom: '1px solid var(--color-border)' }}>
                <tr className="text-xs font-bold uppercase tracking-wider" style={{ color: 'var(--color-text-tertiary)' }}>
                  <th className="py-3 px-4 text-left">Fecha / Entrada</th>
                  <th className="py-3 px-4 text-left">Salida</th>
                  <th className="py-3 px-4 text-left">Sede</th>
                  <th className="py-3 px-4 text-left">Departamento</th>
                  <th className="py-3 px-4 text-left">Anfitrión</th>
                  <th className="py-3 px-4 text-left">Estado</th>
                </tr>
              </thead>
              <tbody className="divide-y" style={{ color: 'var(--color-text-primary)' }}>
                {historialLoading ? (
                  <tr><td colSpan={6} className="py-8 text-center" style={{ color: 'var(--color-text-tertiary)' }}>Cargando...</td></tr>
                ) : historialVisitas.length === 0 ? (
                  <tr><td colSpan={6} className="py-8 text-center" style={{ color: 'var(--color-text-tertiary)' }}>No hay historial de visitas</td></tr>
                ) : (
                  historialVisitas.map((visita) => {
                    const estadoBadge = getEstadoBadge(visita.estado);
                    return (
                      <tr key={visita.id} style={{ borderColor: 'var(--color-border)' }}>
                        <td className="py-3 px-4 text-xs font-mono">
                          {formatFechaSegura(visita.fecha_cita)}
                          {visita.hora_entrada && (
                            <span className="block text-slate-400">
                              Entrada: {formatHoraSegura(visita.hora_entrada)}
                            </span>
                          )}
                        </td>
                        <td className="py-3 px-4 text-xs font-mono">
                          {visita.hora_salida
                            ? formatHoraSegura(visita.hora_salida)
                            : <span style={{ color: 'var(--color-warning)' }}>—</span>}
                        </td>
                        <td className="py-3 px-4 text-xs font-semibold">
                          {getSedeLabel(visita)}
                        </td>
                        <td className="py-3 px-4 text-xs font-medium">
                          {getDepartamentoLabel(visita)}
                        </td>
                        <td className="py-3 px-4 text-xs">{visita.anfitrion_nombre || '—'}</td>
                        <td className="py-3 px-4">
                          <Badge variant={estadoBadge.variant} size="sm">
                            {estadoBadge.label}
                          </Badge>
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>

          {historialPagination.total_pages > 1 && (
            <div className="flex items-center justify-between pt-4 border-t" style={{ borderColor: 'var(--color-border)' }}>
              <span className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
                Página {historialPagination.page} de {historialPagination.total_pages} ({historialPagination.total} visitas)
              </span>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  leftIcon={<ChevronLeft className="w-4 h-4" />}
                  onClick={() => fetchHistorial(historialPagination.page - 1)}
                  disabled={historialPagination.page <= 1 || historialLoading}
                >
                  Anterior
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  rightIcon={<ChevronRight className="w-4 h-4" />}
                  onClick={() => fetchHistorial(historialPagination.page + 1)}
                  disabled={historialPagination.page >= historialPagination.total_pages || historialLoading}
                >
                  Siguiente
                </Button>
              </div>
            </div>
          )}
        </div>
      </Modal>
    </div>
  );
};

export default VisitorsPage;
