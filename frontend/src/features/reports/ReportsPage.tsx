import React, { useState, useEffect, useMemo } from 'react';
import { useAuthStore } from '../../stores/authStore';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { listVisitas } from '../../api/visitors';
import { listCarnets } from '../../api/badges';
import {
  BarChart3,
  Download,
  Users,
  Clock,
  Car,
  ShieldCheck,
  TrendingUp,
} from 'lucide-react';

export const ReportsPage: React.FC = () => {
  const { sedeActiva } = useAuthStore();
  const sedeId = sedeActiva?.id || '';
  const [periodo, setPeriodo] = useState<'HOY' | 'SEMANA' | 'MES'>('HOY');
  const [visitas, setVisitas] = useState<any[]>([]);
  const [carnets, setCarnets] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!sedeId) return;
    let cancelled = false;
    setLoading(true);
    Promise.all([
      listVisitas(sedeId, { page_size: 200 }).catch(() => ({ data: [] })),
      listCarnets(sedeId).catch(() => []),
    ]).then(([vRes, cRes]) => {
      if (cancelled) return;
      const vList = Array.isArray(vRes) ? vRes : (vRes as any)?.data || (vRes as any)?.results || [];
      setVisitas(vList);
      setCarnets(Array.isArray(cRes) ? cRes : []);
      setLoading(false);
    });
    return () => { cancelled = true; };
  }, [sedeId]);

  const visitasPeriodo = useMemo(() => {
    const now = new Date();
    const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
    const daysMs = periodo === 'HOY' ? 0 : periodo === 'SEMANA' ? 7 * 86400000 : 30 * 86400000;
    const cutoff = startOfToday - daysMs;
    return visitas.filter((v) => {
      const ref = v.hora_entrada || v.creado_en || v.fecha_cita;
      if (!ref) return true;
      const normalized = /^\d{4}-\d{2}-\d{2}$/.test(String(ref)) ? `${ref}T00:00:00` : ref;
      const ts = new Date(normalized).getTime();
      return Number.isNaN(ts) || ts >= cutoff;
    });
  }, [visitas, periodo]);

  const kpis = useMemo(() => {
    const total = visitasPeriodo.length;
    const vehiculares = visitasPeriodo.filter((v) => v.tipo_ingreso === 'VEHICULAR').length;
    const pctVehicular = total > 0 ? Math.round((vehiculares / total) * 100) : 0;

    const duraciones = visitasPeriodo
      .filter((v) => v.hora_entrada && v.hora_salida)
      .map((v) => Math.max(0, new Date(v.hora_salida).getTime() - new Date(v.hora_entrada).getTime()))
      .filter((ms) => !Number.isNaN(ms) && ms > 0);
    const avgMin = duraciones.length > 0
      ? Math.round(duraciones.reduce((a, b) => a + b, 0) / duraciones.length / 60000)
      : 0;
    const avgStr = avgMin >= 60 ? `${Math.floor(avgMin / 60)}h ${avgMin % 60}m` : `${avgMin}m`;

    const extraviados = carnets.filter((c) => c.estado === 'EXTRAVIADO' || c.estado === 'DAÑADO').length;
    const pctRetorno = carnets.length > 0
      ? (((carnets.length - extraviados) / carnets.length) * 100).toFixed(1)
      : '100.0';

    return { total, pctVehicular, avgStr, pctRetorno, extraviados, enSitio: visitasPeriodo.filter((v) => v.estado === 'EN_INSTALACIONES').length };
  }, [visitasPeriodo, carnets]);

  const hourlyData = useMemo(() => {
    const buckets: Record<number, number> = {};
    for (let h = 7; h <= 17; h++) buckets[h] = 0;
    for (const v of visitasPeriodo) {
      const ref = v.hora_entrada || v.creado_en;
      if (!ref) continue;
      const d = new Date(ref);
      if (Number.isNaN(d.getTime())) continue;
      const h = d.getHours();
      if (h >= 7 && h <= 17) buckets[h] += 1;
    }
    return Object.entries(buckets).map(([h, count]) => ({
      hora: `${String(h).padStart(2, '0')}h`,
      visitas: count,
    }));
  }, [visitasPeriodo]);

  const maxVisitas = Math.max(1, ...hourlyData.map((d) => d.visitas));

  const deptosData = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const v of visitasPeriodo) {
      const name = v.departamento_nombre || 'Sin departamento';
      counts[name] = (counts[name] || 0) + 1;
    }
    const total = visitasPeriodo.length || 1;
    return Object.entries(counts)
      .sort((a, b) => b[1] - a[1])
      .slice(0, 5)
      .map(([nombre, count]) => ({
        nombre,
        total: count,
        pct: `${Math.round((count / total) * 100)}%`,
      }));
  }, [visitasPeriodo]);

  const handleExportCSV = () => {
    const rows = [
      ['Codigo', 'Visitante', 'DNI', 'Departamento', 'Tipo Ingreso', 'Estado', 'Hora Entrada', 'Hora Salida'],
      ...visitasPeriodo.map((v) => [
        v.codigo_visita || '',
        v.visitante_nombre || '',
        v.visitante_dni || '',
        v.departamento_nombre || '',
        v.tipo_ingreso || '',
        v.estado || '',
        v.hora_entrada || '',
        v.hora_salida || '',
      ]),
    ];
    const csvContent = 'data:text/csv;charset=utf-8,' + rows.map((r) => r.map((c) => `"${String(c).replace(/"/g, '""')}"`).join(',')).join('\n');
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement('a');
    link.setAttribute('href', encodedUri);
    link.setAttribute('download', `reporte_visitas_${periodo.toLowerCase()}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  return (
    <div className="space-y-6">
      {/* Cabecera */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
              <BarChart3 className="w-6 h-6 text-primary" /> Reportes y Métricas Operativas
            </h2>
            <Badge variant="info">Analítica SCGV</Badge>
          </div>
          <p className="text-xs text-slate-500">
            Inteligencia operativa en tiempo real sobre flujo peatonal, ocupación vehicular y cumplimiento de seguridad.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {/* Selector de Período */}
          <div className="flex bg-slate-100 p-1 rounded-xl text-xs font-semibold">
            {(['HOY', 'SEMANA', 'MES'] as const).map((p) => (
              <button
                key={p}
                onClick={() => setPeriodo(p)}
                className={`px-3 py-1.5 rounded-lg transition-colors ${
                  periodo === p ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-800'
                }`}
              >
                {p}
              </button>
            ))}
          </div>

          <Button
            variant="outline"
            leftIcon={<Download className="w-4 h-4" />}
            onClick={handleExportCSV}
          >
            Exportar CSV
          </Button>
        </div>
      </div>

      {/* Tarjetas KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="space-y-2">
          <div className="flex justify-between items-center text-xs text-slate-500">
            <span>Visitas Totales</span>
            <Users className="w-4 h-4 text-blue-600" />
          </div>
          <div className="text-2xl font-bold text-slate-900">{loading ? '...' : kpis.total}</div>
          <span className="text-[11px] font-semibold text-emerald-600 flex items-center gap-1">
            <TrendingUp className="w-3 h-3" /> {kpis.enSitio} actualmente en sitio
          </span>
        </Card>

        <Card className="space-y-2">
          <div className="flex justify-between items-center text-xs text-slate-500">
            <span>Tiempo Promedio</span>
            <Clock className="w-4 h-4 text-purple-600" />
          </div>
          <div className="text-2xl font-bold text-slate-900">{loading ? '...' : kpis.avgStr}</div>
          <span className="text-[11px] text-slate-400">Permanencia en instalaciones</span>
        </Card>

        <Card className="space-y-2">
          <div className="flex justify-between items-center text-xs text-slate-500">
            <span>Acceso Vehicular</span>
            <Car className="w-4 h-4 text-amber-600" />
          </div>
          <div className="text-2xl font-bold text-slate-900">{loading ? '...' : `${kpis.pctVehicular}%`}</div>
          <span className="text-[11px] text-slate-400">Del total de ingresos</span>
        </Card>

        <Card className="space-y-2">
          <div className="flex justify-between items-center text-xs text-slate-500">
            <span>Retorno de Carnets</span>
            <ShieldCheck className="w-4 h-4 text-emerald-600" />
          </div>
          <div className="text-2xl font-bold text-slate-900">{loading ? '...' : `${kpis.pctRetorno}%`}</div>
          <span className="text-[11px] text-emerald-600 font-semibold">{kpis.extraviados} incidencia(s) de carnet</span>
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

          {visitasPeriodo.length === 0 ? (
            <div className="h-56 flex flex-col items-center justify-center text-center px-4">
              <BarChart3 className="w-8 h-8 mb-2 opacity-30" style={{ color: 'var(--color-text-tertiary)' }} />
              <p className="text-xs font-medium" style={{ color: 'var(--color-text-secondary)' }}>
                No hay ingresos registrados en el período {periodo.toLowerCase()}.
              </p>
              {periodo === 'HOY' && visitas.length > 0 && (
                <button
                  type="button"
                  onClick={() => setPeriodo('MES')}
                  className="mt-2 text-xs font-semibold underline"
                  style={{ color: 'var(--color-primary)' }}
                >
                  Ver acumulado del mes ({visitas.length} visitas)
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
                    <span className="font-semibold" style={{ color: 'var(--color-text-primary)' }}>
                      {depto.nombre}
                    </span>
                    <span className="font-mono" style={{ color: 'var(--color-text-secondary)' }}>
                      {depto.total} ({depto.pct})
                    </span>
                  </div>
                  <div
                    className="w-full h-2 rounded-full overflow-hidden"
                    style={{ backgroundColor: 'var(--color-surface)' }}
                  >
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
    </div>
  );
};
export default ReportsPage;
