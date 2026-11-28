import React, { useState } from 'react';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import {
  BarChart3,
  Download,
  Calendar,
  Users,
  Clock,
  Car,
  ShieldCheck,
  TrendingUp,
  FileSpreadsheet,
} from 'lucide-react';

export const ReportsPage: React.FC = () => {
  const [periodo, setPeriodo] = useState<'HOY' | 'SEMANA' | 'MES'>('HOY');

  // Datos de flujo horario
  const hourlyData = [
    { hora: '07h', visitas: 6 },
    { hora: '08h', visitas: 22 },
    { hora: '09h', visitas: 34 },
    { hora: '10h', visitas: 28 },
    { hora: '11h', visitas: 16 },
    { hora: '12h', visitas: 9 },
    { hora: '13h', visitas: 14 },
    { hora: '14h', visitas: 25 },
    { hora: '15h', visitas: 18 },
    { hora: '16h', visitas: 8 },
  ];

  const maxVisitas = Math.max(...hourlyData.map((d) => d.visitas));

  // Datos de departamentos
  const deptosData = [
    { nombre: 'Ingeniería y Mantenimiento', total: 42, pct: '38%' },
    { nombre: 'Recursos Humanos', total: 28, pct: '25%' },
    { nombre: 'Consultoría Jurídica', total: 18, pct: '16%' },
    { nombre: 'Presidencia', total: 14, pct: '12%' },
    { nombre: 'Otros', total: 10, pct: '9%' },
  ];

  const handleExportCSV = () => {
    const csvContent =
      'data:text/csv;charset=utf-8,' +
      ['Hora,Visitas Registradas', ...hourlyData.map((e) => `${e.hora},${e.visitas}`)].join('\n');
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
          <div className="text-2xl font-bold text-slate-900">189</div>
          <span className="text-[11px] font-semibold text-emerald-600 flex items-center gap-1">
            <TrendingUp className="w-3 h-3" /> +14% vs período anterior
          </span>
        </Card>

        <Card className="space-y-2">
          <div className="flex justify-between items-center text-xs text-slate-500">
            <span>Tiempo Promedio</span>
            <Clock className="w-4 h-4 text-purple-600" />
          </div>
          <div className="text-2xl font-bold text-slate-900">1h 12m</div>
          <span className="text-[11px] text-slate-400">Permanencia en instalaciones</span>
        </Card>

        <Card className="space-y-2">
          <div className="flex justify-between items-center text-xs text-slate-500">
            <span>Acceso Vehicular</span>
            <Car className="w-4 h-4 text-amber-600" />
          </div>
          <div className="text-2xl font-bold text-slate-900">32%</div>
          <span className="text-[11px] text-slate-400">Del total de ingresos</span>
        </Card>

        <Card className="space-y-2">
          <div className="flex justify-between items-center text-xs text-slate-500">
            <span>Retorno de Carnets</span>
            <ShieldCheck className="w-4 h-4 text-emerald-600" />
          </div>
          <div className="text-2xl font-bold text-slate-900">99.4%</div>
          <span className="text-[11px] text-emerald-600 font-semibold">0 extravíos definitivos</span>
        </Card>
      </div>

      {/* Gráficos de Operación */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Gráfico de Barras: Horas Pico */}
        <Card className="lg:col-span-7 space-y-4">
          <div className="border-b border-slate-100 pb-3">
            <h3 className="text-sm font-bold text-slate-900">Flujo de Accesos por Hora</h3>
            <p className="text-xs text-slate-400">Distribución de ingresos para planificación de refuerzo en garitas</p>
          </div>

          <div className="h-60 flex items-end justify-between gap-2 pt-6 px-2">
            {hourlyData.map((d) => {
              const heightPct = Math.round((d.visitas / maxVisitas) * 100);
              return (
                <div key={d.hora} className="flex-1 flex flex-col items-center gap-1.5 group">
                  <span className="text-[10px] font-bold text-slate-400 opacity-0 group-hover:opacity-100 transition-opacity">
                    {d.visitas}
                  </span>
                  <div
                    className="w-full bg-primary/80 group-hover:bg-primary rounded-t-lg transition-all"
                    style={{ height: `${heightPct}%` }}
                  />
                  <span className="text-[10px] font-mono text-slate-500">{d.hora}</span>
                </div>
              );
            })}
          </div>
        </Card>

        {/* Distribución por Departamento */}
        <Card className="lg:col-span-5 space-y-4">
          <div className="border-b border-slate-100 pb-3">
            <h3 className="text-sm font-bold text-slate-900">Destinos Más Concurridos</h3>
            <p className="text-xs text-slate-400">Porcentaje de visitas por departamento</p>
          </div>

          <div className="space-y-3 pt-2">
            {deptosData.map((depto) => (
              <div key={depto.nombre} className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span className="font-semibold text-slate-800">{depto.nombre}</span>
                  <span className="font-mono text-slate-500">
                    {depto.total} ({depto.pct})
                  </span>
                </div>
                <div className="w-full h-2 bg-slate-100 rounded-full overflow-hidden">
                  <div className="h-full bg-primary rounded-full" style={{ width: depto.pct }} />
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
};
export default ReportsPage;
