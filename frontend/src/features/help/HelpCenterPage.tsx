import React, { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Card, Button, Badge, Input } from '../../design-system';
import {
  BookOpen,
  Search,
  Lightbulb,
  CheckCircle2,
  ArrowRight,
  Printer,
  HelpCircle,
  LayoutDashboard,
  Zap,
  UserCheck,
  CalendarPlus,
  History,
  CreditCard,
  Car,
  BarChart3,
  Shield,
  Settings,
  ChevronRight,
} from 'lucide-react';
import {
  MODULE_HELP_GUIDES,
  type HelpCategory,
  type ModuleHelpGuide,
} from '../../config/helpContent';

const CATEGORIES: Array<'Todas' | HelpCategory> = [
  'Todas',
  'Garita y Acceso',
  'Visitas y Citas',
  'Seguridad y Recursos',
  'Reportes y Auditoría',
  'Administración',
];

const MODULE_ICONS: Record<string, React.ReactNode> = {
  dashboard: <LayoutDashboard className="w-4 h-4" />,
  garita: <Zap className="w-4 h-4" />,
  recepcion: <UserCheck className="w-4 h-4" />,
  'pre-registro': <CalendarPlus className="w-4 h-4" />,
  visitantes: <History className="w-4 h-4" />,
  carnets: <CreditCard className="w-4 h-4" />,
  estacionamiento: <Car className="w-4 h-4" />,
  novedades: <BookOpen className="w-4 h-4" />,
  reportes: <BarChart3 className="w-4 h-4" />,
  auditoria: <Shield className="w-4 h-4" />,
  admin: <Settings className="w-4 h-4" />,
};

export const HelpCenterPage: React.FC = () => {
  const navigate = useNavigate();
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState<'Todas' | HelpCategory>('Todas');
  const [selectedId, setSelectedId] = useState<string>(MODULE_HELP_GUIDES[0].id);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return MODULE_HELP_GUIDES.filter((g) => {
      if (category !== 'Todas' && g.category !== category) return false;
      if (!q) return true;
      return (
        g.title.toLowerCase().includes(q) ||
        g.subtitle.toLowerCase().includes(q) ||
        g.summary.toLowerCase().includes(q) ||
        g.steps.some((s) => s.title.toLowerCase().includes(q) || s.detail.toLowerCase().includes(q)) ||
        g.tips.some((t) => t.toLowerCase().includes(q))
      );
    });
  }, [query, category]);

  const activeGuide: ModuleHelpGuide = useMemo(
    () => filtered.find((g) => g.id === selectedId) || filtered[0] || MODULE_HELP_GUIDES[0],
    [filtered, selectedId]
  );

  return (
    <div className="space-y-5">
      {/* Cabecera ejecutiva */}
      <Card className="p-5 space-y-4" style={{ borderColor: 'var(--color-border)' }}>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start gap-3">
            <div
              className="w-11 h-11 rounded-2xl flex items-center justify-center shrink-0 shadow-sm"
              style={{
                backgroundColor: 'var(--color-primary)',
                color: 'var(--color-text-on-primary)',
              }}
            >
              <BookOpen className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-xl font-extrabold tracking-tight" style={{ color: 'var(--color-text-primary)' }}>
                Centro de Ayuda y Manuales de Uso
              </h1>
              <p className="text-xs mt-0.5" style={{ color: 'var(--color-text-secondary)' }}>
                Guías interactivas paso a paso, atajos operativos y preguntas frecuentes por módulo.
              </p>
            </div>
          </div>

          <Button
            variant="secondary"
            size="sm"
            leftIcon={<Printer className="w-4 h-4" />}
            onClick={() => window.print()}
            className="whitespace-nowrap shrink-0 border"
          >
            Imprimir Guía
          </Button>
        </div>

        {/* Buscador y filtros integrados */}
        <div className="flex flex-col md:flex-row md:items-center gap-3 pt-2 border-t" style={{ borderColor: 'var(--color-border)' }}>
          <div className="flex-1">
            <Input
              placeholder="Buscar por módulo, cédula, offline, PDF, croquis, puestos..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              leftIcon={<Search className="w-4 h-4" />}
              uppercase={false}
            />
          </div>
          <div className="flex flex-wrap gap-1.5">
            {CATEGORIES.map((cat) => {
              const active = category === cat;
              return (
                <button
                  key={cat}
                  type="button"
                  onClick={() => setCategory(cat)}
                  className="px-3 py-1.5 rounded-xl text-xs font-semibold border transition-all whitespace-nowrap"
                  style={
                    active
                      ? {
                          backgroundColor: 'var(--color-primary)',
                          color: 'var(--color-text-on-primary)',
                          borderColor: 'var(--color-primary)',
                        }
                      : {
                          backgroundColor: 'var(--color-surface)',
                          color: 'var(--color-text-secondary)',
                          borderColor: 'var(--color-border)',
                        }
                  }
                >
                  {cat}
                </button>
              );
            })}
          </div>
        </div>
      </Card>

      {/* Contenido maestro-detalle */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Lista de manuales */}
        <div className="lg:col-span-4 space-y-2">
          {filtered.length === 0 ? (
            <Card className="p-6 text-center text-xs" style={{ borderColor: 'var(--color-border)', color: 'var(--color-text-tertiary)' }}>
              No se encontraron manuales para &quot;{query}&quot;.
            </Card>
          ) : (
            filtered.map((g) => {
              const isSelected = activeGuide.id === g.id;
              return (
                <button
                  key={g.id}
                  type="button"
                  onClick={() => setSelectedId(g.id)}
                  className="w-full p-3.5 rounded-2xl border text-left transition-all flex items-start gap-3 group"
                  style={{
                    backgroundColor: 'var(--color-surface-card)',
                    borderColor: isSelected ? 'var(--color-primary)' : 'var(--color-border)',
                    borderLeftWidth: isSelected ? '4px' : '1px',
                    boxShadow: isSelected ? 'var(--shadow-md)' : undefined,
                  }}
                >
                  <div
                    className="w-8 h-8 rounded-xl flex items-center justify-center shrink-0 mt-0.5"
                    style={{
                      backgroundColor: isSelected ? 'var(--color-primary)' : 'var(--color-surface)',
                      color: isSelected ? 'var(--color-text-on-primary)' : 'var(--color-primary)',
                    }}
                  >
                    {MODULE_ICONS[g.id] || <BookOpen className="w-4 h-4" />}
                  </div>

                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className="text-sm font-bold truncate"
                        style={{ color: isSelected ? 'var(--color-primary)' : 'var(--color-text-primary)' }}
                      >
                        {g.title}
                      </span>
                      <span
                        className="text-[11px] font-semibold px-2 py-0.5 rounded-full shrink-0 whitespace-nowrap"
                        style={{
                          backgroundColor: 'var(--color-surface)',
                          color: 'var(--color-text-secondary)',
                        }}
                      >
                        {g.steps.length} pasos
                      </span>
                    </div>
                    <p className="text-xs mt-1 line-clamp-2" style={{ color: 'var(--color-text-secondary)' }}>
                      {g.subtitle}
                    </p>
                  </div>

                  <ChevronRight
                    className={`w-4 h-4 shrink-0 mt-1 transition-transform ${isSelected ? 'translate-x-0.5' : 'opacity-40 group-hover:opacity-80'}`}
                    style={{ color: isSelected ? 'var(--color-primary)' : 'var(--color-text-tertiary)' }}
                  />
                </button>
              );
            })
          )}
        </div>

        {/* Detalle del manual seleccionado */}
        <div className="lg:col-span-8">
          <Card className="p-6 space-y-6" style={{ borderColor: 'var(--color-border)' }}>
            {/* Cabecera del manual */}
            <div
              className="p-4 rounded-2xl border flex flex-col sm:flex-row sm:items-center justify-between gap-4"
              style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}
            >
              <div className="space-y-1.5 min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <Badge variant="info" size="sm">
                    {activeGuide.category}
                  </Badge>
                  <span
                    className="text-[11px] font-medium px-2 py-0.5 rounded-full border"
                    style={{
                      borderColor: 'var(--color-border)',
                      color: 'var(--color-text-secondary)',
                      backgroundColor: 'var(--color-surface-card)',
                    }}
                  >
                    Roles: {activeGuide.roles.join(', ')}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <span style={{ color: 'var(--color-primary)' }}>
                    {MODULE_ICONS[activeGuide.id] || <BookOpen className="w-5 h-5" />}
                  </span>
                  <h2 className="text-xl font-extrabold tracking-tight" style={{ color: 'var(--color-text-primary)' }}>
                    {activeGuide.title}
                  </h2>
                </div>
                <p className="text-xs leading-relaxed" style={{ color: 'var(--color-text-secondary)' }}>
                  {activeGuide.summary}
                </p>
              </div>

              <Button
                variant="primary"
                size="sm"
                rightIcon={<ArrowRight className="w-4 h-4" />}
                onClick={() => navigate(activeGuide.route)}
                className="whitespace-nowrap shrink-0"
              >
                Ir al módulo
              </Button>
            </div>

            {/* Tutorial paso a paso (timeline vertical) */}
            <div className="space-y-3">
              <h3 className="text-xs font-bold uppercase tracking-wider" style={{ color: 'var(--color-text-tertiary)' }}>
                Tutorial de Uso Paso a Paso
              </h3>
              <div className="relative space-y-3 pl-3">
                <div
                  className="absolute left-[22px] top-4 bottom-4 w-0.5 opacity-30"
                  style={{ backgroundColor: 'var(--color-primary)' }}
                />
                {activeGuide.steps.map((step, i) => (
                  <div
                    key={step.title}
                    className="relative p-4 rounded-2xl border flex items-start gap-3.5 transition-shadow hover:shadow-sm"
                    style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
                  >
                    <span
                      className="relative z-10 w-7 h-7 rounded-full flex items-center justify-center text-xs font-extrabold shrink-0 shadow-sm"
                      style={{
                        backgroundColor: 'var(--color-primary)',
                        color: 'var(--color-text-on-primary)',
                      }}
                    >
                      {i + 1}
                    </span>
                    <div className="space-y-1 min-w-0">
                      <div className="text-sm font-bold" style={{ color: 'var(--color-text-primary)' }}>
                        {step.title}
                      </div>
                      <p className="text-xs leading-relaxed" style={{ color: 'var(--color-text-secondary)' }}>
                        {step.detail}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Consejos */}
            {activeGuide.tips.length > 0 && (
              <div
                className="p-4 rounded-2xl border space-y-2.5"
                style={{ backgroundColor: 'var(--color-surface)', borderColor: 'var(--color-border)' }}
              >
                <div className="text-xs font-bold flex items-center gap-1.5" style={{ color: 'var(--color-primary)' }}>
                  <Lightbulb className="w-4 h-4" /> Consejos y Atajos Operativos
                </div>
                <ul className="space-y-1.5">
                  {activeGuide.tips.map((tip) => (
                    <li key={tip} className="text-xs flex items-start gap-2" style={{ color: 'var(--color-text-secondary)' }}>
                      <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                      <span>{tip}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* FAQs */}
            {activeGuide.faqs.length > 0 && (
              <div className="space-y-2.5">
                <h3 className="text-xs font-bold uppercase tracking-wider flex items-center gap-1.5" style={{ color: 'var(--color-text-tertiary)' }}>
                  <HelpCircle className="w-4 h-4" /> Preguntas Frecuentes
                </h3>
                <div className="grid grid-cols-1 gap-2.5">
                  {activeGuide.faqs.map((faq) => (
                    <div
                      key={faq.q}
                      className="p-4 rounded-2xl border text-xs space-y-1"
                      style={{ backgroundColor: 'var(--color-surface-card)', borderColor: 'var(--color-border)' }}
                    >
                      <div className="font-bold" style={{ color: 'var(--color-text-primary)' }}>
                        {faq.q}
                      </div>
                      <div className="leading-relaxed" style={{ color: 'var(--color-text-secondary)' }}>
                        {faq.a}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
};

export default HelpCenterPage;
