import React, { useState, useEffect, useCallback } from 'react';
import { useAuthStore } from '../../stores/authStore';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { PaginationBar, useClientPagination } from '../../components/ui/PaginationBar';
import { getReportesMetricas, type ReportesMetricasData } from '../../api/visitors';
import {
  BarChart3,
  Download,
  Users,
  Clock,
  Car,
  ShieldCheck,
  TrendingUp,
  Globe,
  Building2,
  RefreshCw,
} from 'lucide-react';

export const ReportsPage: React.FC = () => {
  const { user, sedeActiva, sedes } = useAuthStore();
  const sedeId = sedeActiva?.id || '';
  const sedesList = sedes || [];
  const isGlobalCapable =
    user?.rol_global === 'super_admin' ||
    user?.rol_global === 'auditor_global' ||
    sedesList.length > 1;

  const [alcance, setAlcance] = useState<'GLOBAL' | 'SEDE'>(isGlobalCapable ? 'GLOBAL' : 'SEDE');
  const [filterSedeId, setFilterSedeId] = useState<string>('');
  const [periodo, setPeriodo] = useState<'HOY' | 'SEMANA' | 'MES'>('HOY');
  const [data, setData] = useState<ReportesMetricasData | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadMetricas = useCallback(async () => {
    if (!sedeId) return;
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await getReportesMetricas(sedeId, {
        alcance,
        periodo,
        filter_sede_id: alcance === 'GLOBAL' && filterSedeId ? filterSedeId : undefined,
      });
      setData(res);
    } catch {
      setErrorMsg('No se pudieron cargar las métricas operativas.');
    } finally {
      setLoading(false);
    }
  }, [sedeId, alcance, periodo, filterSedeId]);

  useEffect(() => {
    loadMetricas();
  }, [loadMetricas]);

  const kpis = data?.kpis || {
    total: 0,
    en_sitio: 0,
    avg_minutos: 0,
    pct_vehicular: 0,
    retorno_carnets_pct: 100,
    incidencias_carnets: 0,
    total_carnets: 0,
  };
  const avgStr =
    kpis.avg_minutos >= 60
      ? `${Math.floor(kpis.avg_minutos / 60)}h ${kpis.avg_minutos % 60}m`
      : `${kpis.avg_minutos}m`;

  const hourlyData = data?.hourly || [];
  const maxVisitas = Math.max(1, ...hourlyData.map((d) => d.visitas));
  const deptosData = data?.por_departamento || [];
  const motivosData = data?.por_motivo || [];
  const sedesRows = data?.por_sede || [];
  const sedesPagination = useClientPagination(sedesRows, 10);

  const handleExportCSV = () => {
    const visitasExport = data?.visitas_export || [];
    const rows = [
      ['Codigo', 'Sede', 'Visitante', 'DNI', 'Departamento', 'Tipo Ingreso', 'Motivo', 'Estado', 'Hora Entrada', 'Hora Salida'],
      ...visitasExport.map((v) => [
        v.codigo_visita || '',
        v.sede_nombre || '',
        v.visitante_nombre || '',
        v.visitante_dni || '',
        v.departamento_nombre || '',
        v.tipo_ingreso || '',
        v.motivo_categoria || '',
        v.estado || '',
        v.hora_entrada || '',
        v.hora_salida || '',
      ]),
    ];
    const csv = rows
      .map((r) => r.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(','))
      .join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `reporte_scgv_${alcance.toLowerCase()}_${periodo.toLowerCase()}_${new Date().toISOString().slice(0, 10)}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-5">
      {/* Cabecera */}
      <div
        className="flex flex-col xl:flex-row xl:items-center justify-between gap-4 p-5 rounded-2xl border shadow-sm"
        style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
      >
        <div>
          <div className="flex flex-wrap items-center gap-2 mb-1">
            <h2 className="text-xl font-bold flex items-center gap-2" style={{ color: 'var(--color-text-primary)' }}>
              <BarChart3 className="w-6 h-6" style={{ color: 'var(--color-primary)' }} />
              Reportes y Métricas Operativas
            </h2>
            <Badge variant="info">
              {data?.alcance === 'GLOBAL'
                ? 'Alcance Global (Todas las Sedes)'
                : sedeActiva
                ? `${sedeActiva.codigo} - ${sedeActiva.nombre}`
                : 'Sede Actual'}
            </Badge>
          </div>
          <p className="text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            Inteligencia operativa en tiempo real sobre flujo peatonal, ocupación vehicular, carnets y comparativa por sede.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {(data?.can_global || isGlobalCapable) && (
            <div
              className="p-1 rounded-xl border flex gap-1"
              style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}
            >
              <button
                type="button"
                onClick={() => {
                  setAlcance('GLOBAL');
                  setFilterSedeId('');
                }}
                className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-semibold transition-colors"
                style={
                  alcance === 'GLOBAL'
                    ? { backgroundColor: 'var(--color-primary)', color: '#ffffff' }
                    : { color: 'var(--color-text-secondary)' }
                }
              >
                <Globe className="w-3.5 h-3.5" /> Global
              </button>
              <button
                type="button"
                onClick={() => {
                  setAlcance('SEDE');
                  setFilterSedeId('');
                }}
                className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-semibold transition-colors"
                style={
                  alcance === 'SEDE'
                    ? { backgroundColor: 'var(--color-primary)', color: '#ffffff' }
                    : { color: 'var(--color-text-secondary)' }
                }
              >
                <Building2 className="w-3.5 h-3.5" /> Sede Actual
              </button>
            </div>
          )}

          {alcance === 'GLOBAL' && sedesList.length > 1 && (
            <select
              value={filterSedeId}
              onChange={(e) => setFilterSedeId(e.target.value)}
              className="rounded-xl border px-3 py-1.5 text-xs font-medium"
              style={{
                backgroundColor: 'var(--color-surface)',
                borderColor: 'var(--color-border)',
                color: 'var(--color-text-primary)',
              }}
            >
              <option value="">Todas las sedes</option>
              {sedesList.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.codigo} - {s.nombre}
                </option>
              ))}
            </select>
          )}

          <div
            className="p-1 rounded-xl border flex gap-1"
            style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}
          >
            {(['HOY', 'SEMANA', 'MES'] as const).map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => setPeriodo(p)}
                className="px-3 py-1 rounded-lg text-xs font-semibold transition-colors"
                style={
                  periodo === p
                    ? { backgroundColor: 'var(--color-primary)', color: '#ffffff' }
                    : { color: 'var(--color-text-secondary)' }
                }
              >
                {p}
              </button>
            ))}
          </div>

          <Button variant="secondary" leftIcon={<RefreshCw className="w-4 h-4" />} onClick={loadMetricas} isLoading={loading}>
            Actualizar
          </Button>
          <Button variant="outline" leftIcon={<Download className="w-4 h-4" />} onClick={handleExportCSV}>
            Exportar CSV
          </Button>
        </div>
      </div>

      {errorMsg && (
        <div className="p-3 rounded-xl border border-red-200 bg-red-50 text-red-700 text-xs">{errorMsg}</div>
      )}

      {/* Tarjetas KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="space-y-2">
          <div className="flex justify-between items-center text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            <span>Visitas ({periodo})</span>
            <Users className="w-4 h-4 text-blue-600" />
          </div>
          <div className="text-2xl font-bold" style={{ color: 'var(--color-text-primary)' }}>
            {loading ? '...' : kpis.total}
          </div>
          <span className="text-[11px] font-semibold text-emerald-600 flex items-center gap-1">
            <TrendingUp className="w-3 h-3" /> {kpis.en_sitio} actualmente en sitio
          </span>
        </Card>

        <Card className="space-y-2">
          <div className="flex justify-between items-center text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            <span>Tiempo Promedio</span>
            <Clock className="w-4 h-4 text-purple-600" />
          </div>
          <div className="text-2xl font-bold" style={{ color: 'var(--color-text-primary)' }}>
            {loading ? '...' : avgStr}
          </div>
          <span className="text-[11px]" style={{ color: 'var(--color-text-tertiary)' }}>
            Permanencia en instalaciones
          </span>
        </Card>

        <Card className="space-y-2">
          <div className="flex justify-between items-center text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            <span>Acceso Vehicular</span>
            <Car className="w-4 h-4 text-amber-600" />
          </div>
          <div className="text-2xl font-bold" style={{ color: 'var(--color-text-primary)' }}>
            {loading ? '...' : `${kpis.pct_vehicular}%`}
          </div>
          <span className="text-[11px]" style={{ color: 'var(--color-text-tertiary)' }}>
            Del total de ingresos
          </span>
        </Card>

        <Card className="space-y-2">
          <div className="flex justify-between items-center text-xs" style={{ color: 'var(--color-text-secondary)' }}>
            <span>Retorno de Carnets</span>
            <ShieldCheck className="w-4 h-4 text-emerald-600" />
          </div>
          <div className="text-2xl font-bold" style={{ color: 'var(--color-text-primary)' }}>
            {loading ? '...' : `${kpis.retorno_carnets_pct}%`}
          </div>
          <span className="text-[11px] text-emerald-600 font-semibold">
            {kpis.incidencias_carnets} incidencia(s) de {kpis.total_carnets} carnets
          </span>
        </Card>
      </div>

      {/* Gráficos de Operación */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Gráfico de Barras: Horas Pico */}
        <Card className="lg:col-span-7 space-y-4">
          <div className="border-b pb-3 flex items-center justify-between gap-2" style={{ borderColor: 'var(--color-border)' }}>
            <div>
              <h3 className="text-sm font-bold" style={{ color: 'var(--color-text-primary)' }}>
                Flujo de Accesos por Hora
              </h3>
              <p className="text-xs" style={{ color: 'var(--color-text-tertiary)' }}>
                Distribución de ingresos para planificación de refuerzo en garitas
              </p>
            </div>
            <Badge variant="info" size="sm">07h – 17h</Badge>
          </div>

          {kpis.total === 0 ? (
            <div className="h-56 flex flex-col items-center justify-center text-center px-4">
              <BarChart3 className="w-8 h-8 mb-2 opacity-30" style={{ color: 'var(--color-text-tertiary)' }} />
              <p className="text-xs font-medium" style={{ color: 'var(--color-text-secondary)' }}>
                No hay ingresos registrados en el período {periodo.toLowerCase()}.
              </p>
              {periodo === 'HOY' && (
                <button
                  type="button"
                  onClick={() => setPeriodo('MES')}
                  className="mt-2 text-xs font-semibold underline"
                  style={{ color: 'var(--color-primary)' }}
                >
                  Consultar acumulado del mes
                </button>
              )}
            </div>
          ) : (
            <div className="h-60 flex items-end justify-between gap-2 pt-6 px-2">
              {hourlyData.map((d) => {
                const heightPct = d.visitas > 0 ? Math.max(8, Math.round((d.visitas / maxVisitas) * 100)) : 4;
                return (
                  <div key={d.hora} className="flex-1 h-full flex flex-col items-center justify-end gap-1.5 group">
                    <span
                      className={`text-[10px] font-bold transition-opacity ${
                        d.visitas > 0 ? 'opacity-80 group-hover:opacity-100' : 'opacity-0 group-hover:opacity-70'
                      }`}
                      style={{ color: 'var(--color-text-secondary)' }}
                    >
                      {d.visitas}
                    </span>
                    <div className="w-full flex-1 flex items-end">
                      <div
                        className="w-full rounded-t-lg transition-all"
                        style={{
                          height: `${heightPct}%`,
                          backgroundColor: d.visitas > 0 ? 'var(--color-primary)' : 'var(--color-border)',
                          opacity: d.visitas > 0 ? 0.9 : 0.45,
                        }}
                      />
                    </div>
                    <span className="text-[10px] font-mono" style={{ color: 'var(--color-text-tertiary)' }}>
                      {d.hora}
                    </span>
                  </div>
                );
              })}
            </div>
          )}
        </Card>

        {/* Distribución por Departamento */}
        <Card className="lg:col-span-5 space-y-4">
          <div className="border-b pb-3" style={{ borderColor: 'var(--color-border)' }}>
            <h3 className="text-sm font-bold" style={{ color: 'var(--color-text-primary)' }}>
              Destinos Más Concurridos
            </h3>
            <p className="text-xs" style={{ color: 'var(--color-text-tertiary)' }}>
              Porcentaje de visitas por departamento
            </p>
          </div>

          {deptosData.length === 0 ? (
            <div className="h-56 flex flex-col items-center justify-center text-center px-4">
              <Users className="w-8 h-8 mb-2 opacity-30" style={{ color: 'var(--color-text-tertiary)' }} />
              <p className="text-xs font-medium" style={{ color: 'var(--color-text-secondary)' }}>
                Sin destinos registrados para este período.
              </p>
            </div>
          ) : (
            <div className="space-y-3 pt-2">
              {deptosData.map((depto) => (
                <div key={depto.nombre} className="space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className="font-semibold truncate pr-2" style={{ color: 'var(--color-text-primary)' }}>
                      {depto.nombre}
                    </span>
                    <span className="font-mono shrink-0" style={{ color: 'var(--color-text-secondary)' }}>
                      {depto.total} ({depto.pct})
                    </span>
                  </div>
                  <div className="w-full h-2 rounded-full overflow-hidden" style={{ backgroundColor: 'var(--color-surface)' }}>
                    <div
                      className="h-full rounded-full"
                      style={{ width: depto.pct, backgroundColor: 'var(--color-primary)' }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      {/* Desglose por Motivo y Comparativa por Sede */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card className="lg:col-span-4 space-y-3">
          <div className="border-b pb-2.5" style={{ borderColor: 'var(--color-border)' }}>
            <h3 className="text-sm font-bold" style={{ color: 'var(--color-text-primary)' }}>
              Motivos de Visita
            </h3>
            <p className="text-xs" style={{ color: 'var(--color-text-tertiary)' }}>
              Clasificación de visitantes (incluye Ex-Trabajadores y Jubilados)
            </p>
          </div>
          <div className="space-y-2">
            {motivosData.map((m) => (
              <div
                key={m.categoria}
                className="flex items-center justify-between px-3 py-2 rounded-xl border text-xs"
                style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}
              >
                <span className="font-medium" style={{ color: 'var(--color-text-primary)' }}>{m.label}</span>
                <Badge variant={m.total > 0 ? 'info' : 'neutral'} size="sm">{m.total}</Badge>
              </div>
            ))}
          </div>
        </Card>

        <Card className="lg:col-span-8 space-y-3">
          <div className="border-b pb-2.5 flex items-center justify-between" style={{ borderColor: 'var(--color-border)' }}>
            <div>
              <h3 className="text-sm font-bold" style={{ color: 'var(--color-text-primary)' }}>
                Resumen Operativo por Sede
              </h3>
              <p className="text-xs" style={{ color: 'var(--color-text-tertiary)' }}>
                Consolidado de visitas, permanencia en sitio y carnets por sede
              </p>
            </div>
            <Badge variant="neutral" size="sm">{sedesRows.length} sede(s)</Badge>
          </div>

          {sedesRows.length === 0 ? (
            <div className="py-10 text-center text-xs" style={{ color: 'var(--color-text-tertiary)' }}>
              No hay actividad por sede en el período seleccionado.
            </div>
          ) : (
            <div className="space-y-3">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs border-collapse">
                  <thead
                    className="border-b text-[11px] font-bold uppercase"
                    style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)', color: 'var(--color-text-tertiary)' }}
                  >
                    <tr>
                      <th className="py-2.5 px-3">Sede</th>
                      <th className="py-2.5 px-3 text-right">Visitas</th>
                      <th className="py-2.5 px-3 text-right">En Sitio</th>
                      <th className="py-2.5 px-3 text-right">Vehicular</th>
                      <th className="py-2.5 px-3 text-right">Carnets</th>
                      <th className="py-2.5 px-3 text-right">Incidencias</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y" style={{ borderColor: 'var(--color-border)' }}>
                    {sedesPagination.paginatedItems.map((s) => (
                      <tr key={s.sede_id}>
                        <td className="py-2.5 px-3">
                          <div className="font-semibold" style={{ color: 'var(--color-text-primary)' }}>{s.nombre}</div>
                          <div className="text-[11px] font-mono" style={{ color: 'var(--color-text-tertiary)' }}>{s.codigo}</div>
                        </td>
                        <td className="py-2.5 px-3 text-right font-bold" style={{ color: 'var(--color-text-primary)' }}>{s.total}</td>
                        <td className="py-2.5 px-3 text-right">
                          <Badge variant={s.en_sitio > 0 ? 'success' : 'neutral'} size="sm">{s.en_sitio}</Badge>
                        </td>
                        <td className="py-2.5 px-3 text-right" style={{ color: 'var(--color-text-secondary)' }}>{s.vehiculares}</td>
                        <td className="py-2.5 px-3 text-right" style={{ color: 'var(--color-text-secondary)' }}>{s.carnets_total}</td>
                        <td className="py-2.5 px-3 text-right">
                          <Badge variant={s.incidencias_carnets > 0 ? 'danger' : 'neutral'} size="sm">
                            {s.incidencias_carnets}
                          </Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <PaginationBar
                page={sedesPagination.page}
                totalPages={sedesPagination.totalPages}
                totalItems={sedesPagination.totalItems}
                pageSize={sedesPagination.pageSize}
                onPageChange={sedesPagination.setPage}
                onPageSizeChange={sedesPagination.setPageSize}
                itemLabel="sedes"
              />
            </div>
          )}
        </Card>
      </div>
    </div>
  );
};
export default ReportsPage;
